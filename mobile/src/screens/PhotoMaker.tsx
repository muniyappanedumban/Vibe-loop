// Photo Maker (owner yes 14 Dec 2026; server switch photoMaker, OFF): one's own photo as a comic, a sketch, a film still, a quote or a card.
// Everything is drawn on this phone (lib/photoLooks, lib/glBake): the photo is not sent anywhere. One finished photo counts once, like a design.
import { t as $t } from '../lib/config';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Platform, Text, View, useWindowDimensions } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Screen, useToast } from '../components/UI';
import { call, online } from '../lib/api';
import { pickMedia } from '../lib/media';
import { savePng, saveFile } from '../lib/savePng';
import { DesignSheet, SheetRef } from '../components/DesignSheet';
import { MakerStatus, PriceAsk, askFrom, askLine, canMake, canPay, leftLine, newIdem } from '../lib/maker';
import { BAKE_MOST, FRAG, ONE_MAX, SHEET, SHEET_PX, TWO_MAX, Theme, ThemeRow, openThemes, photoFile, photoOps, strokes } from '../lib/photoLooks';
import { bakeFrag } from '../lib/glBake';
import { rupeeText } from '../lib/applyFee';

const K = 'app.screens.PhotoMaker.';
type Pic = { uri: string; w: number; h: number }; type Info = { status: MakerStatus; themes: ThemeRow[]; quotes: string[] };
const STRONG = [['soft', 0.15, 'Soft'], ['medium', 0.5, 'Medium'], ['strong', 0.9, 'Strong']] as const;
export function PhotoMaker({ navigation, route }: any) {
  const [d, setD] = useState<Info | null>(null); const [err, setErr] = useState<string | null>(null); const [off, setOff] = useState(false); const [k, setK] = useState<Theme>('comic'); const [pic, setPic] = useState<Pic | null>(null); const [made, setMade] = useState<{ of: string; uri: string } | null>(null);
  const [one, setOne] = useState<string>(String(route?.params?.words ?? '').slice(0, ONE_MAX)); const [two, setTwo] = useState(''); const [power, setPower] = useState(0.5); const [busy, setBusy] = useState(''); const [ask, setAsk] = useState<PriceAsk | null>(null);
  const { toast, show } = useToast(); const { width } = useWindowDimensions(); const sheet = useRef<SheetRef>(null); const idem = useRef(newIdem()); const counted = useRef(false); const want = useRef<'png' | 'pdf' | 'post'>('png'); const job = useRef(0); const done = useRef(new Map<string, string>());
  const load = () => { setErr(null); call<Info>('GET', '/maker/photo').then(r => { setD(r); const o = openThemes(r.themes); const w = o.find(t => t.key === route?.params?.theme) ?? o.find(t => t.key === 'comic') ?? o[0]; if (w) setK(w.key); }).catch(e => { if (e?.status === 403) setOff(true); else setErr(e?.message ?? 'Could not load'); }); };
  useEffect(load, []);
  const frag = FRAG[k]; const id = pic ? `${pic.uri}|${frag ? k : 'plain'}|${frag ? power : 0}` : '';
  useEffect(() => { if (!pic) return; const me = ++job.current; if (!frag) { setMade({ of: id, uri: pic.uri }); return; }
    const had = done.current.get(id); if (had) { setMade({ of: id, uri: had }); return; }
    const x = Math.min(1, BAKE_MOST / Math.max(pic.w, pic.h, 1)); bakeFrag(pic.uri, pic.w, pic.h, frag, { k: power, u: strokes(pic.w * x) }, BAKE_MOST)
      .then(r => { done.current.set(id, r.uri); if (done.current.size > 8) done.current.delete(done.current.keys().next().value!); if (me === job.current) setMade({ of: id, uri: r.uri }); })
      .catch(e => { if (me === job.current) show(e?.message ?? 'Not made. Please try another photo.', 'err'); }); }, [id]);
  const themes = openThemes(d?.themes); const th = themes.find(t => t.key === k); const ready = !!pic && made?.of === id;
  const ops = useMemo(() => photoOps(k, one, two, $t(K + 'happy_birthday', 'Happy birthday')), [k, one, two]);
  const pick = async (from: 'gallery' | 'camera') => { try { const m = await pickMedia(from, 'images'); if (m) { setPic({ uri: m.uri, w: m.width || 1200, h: m.height || 1500 }); counted.current = false; idem.current = newIdem(); setAsk(null); done.current.clear(); } } catch (e: any) { show(e.message, 'err'); } };
  const save = async (as: 'png' | 'pdf' | 'post', payPaise?: number) => { if (busy || !ready) return; want.current = as; setBusy(as);
    try {
      if (!counted.current) { const s = await call<MakerStatus>('POST', '/maker/use', { tool: 'photo', idem: idem.current, ...(payPaise ? { payPaise } : {}) }); setD(x => (x ? { ...x, status: s } : x)); counted.current = true; setAsk(null); }
      const png = (await sheet.current!.png(SHEET_PX.width, SHEET_PX.height)).replace(/\s/g, '').replace(/^data:image\/png;base64,/, '');
      if (as === 'png') { if (await savePng(png, photoFile(k))) show($t(K + 'saved', 'Picture saved')); return; }
      if (as === 'pdf') { const r = await call<{ pdf: string }>('POST', '/maker/design/pdf', { kind: 'look', png }, 30000); if (await saveFile(r.pdf, photoFile(k), 'pdf', 'application/pdf')) show($t(K + 'saved_pdf', 'PDF saved')); return; }
      let uri = `data:image/png;base64,${png}`; if (Platform.OS !== 'web') { const { File, Paths } = require('expo-file-system'); const f = new File(Paths.cache, `${photoFile(k)}-${Date.now()}.png`); await f.write(png, { encoding: 'base64' }); uri = f.uri; }
      navigation.navigate('Main', { screen: 'Create', params: { captured: [{ uri, mime: 'image/png', kind: 'image', name: `${photoFile(k)}.png`, ...SHEET_PX }] } });
    } catch (e: any) { const price = askFrom(e?.status, e?.body); if (price) setAsk(price); else if (e?.status === 409) { idem.current = newIdem(); setAsk(null); show($t(K + 'pay_again', "That payment can't be used again. Tap Save to see the price."), 'err'); } else show(e?.message ?? 'Not saved. Please try again.', 'err'); }
    finally { setBusy(''); } };
  const title = $t(K + 'title', 'Photo Maker');
  if (off || (d && !d.status.on)) return <Screen><Header title={title} /><Text style={T.small}>{$t(K + 'off', "Photo Maker isn't available right now.")}</Text></Screen>;
  const shown = Math.min(width - S.lg * 2, 420); const may = !!d && (counted.current || canMake(d.status)); const go = ready && may && !busy && !ask && (counted.current || online()); const row = { flexDirection: 'row' as const, flexWrap: 'wrap' as const, gap: 8 };
  return <View style={{ flex: 1 }}><Screen>
    <Header title={title} sub={$t(K + 'sub', 'Your photo stays on this phone while you make it.')} />
    <LoadState loading={!d && !err} err={err} onRetry={load} />
    {d ? <>
      <View style={[row, { marginBottom: S.md }]}><Btn small kind={pic ? 'ghost' : undefined} icon="image" title={pic ? $t(K + 'change', 'Change photo') : $t(K + 'choose', 'Choose a photo')} onPress={() => pick('gallery')} />{Platform.OS !== 'web' ? <Btn small kind="ghost" icon="camera" title={$t(K + 'take', 'Take a photo')} onPress={() => pick('camera')} /> : null}</View>
      {pic ? <View accessibilityLabel={`${th?.name ?? ''} ${$t(K + 'preview', 'preview')}`} style={{ alignSelf: 'center', borderRadius: 12, overflow: 'hidden', opacity: ready ? 1 : 0.5, marginBottom: S.md }}><DesignSheet ref={sheet} ops={ops} w={SHEET.w} h={SHEET.h} shown={shown} photoUri={made?.uri ?? pic.uri} photo2Uri={pic.uri} /></View>
        : <Card style={{ marginBottom: S.md }}><Text style={T.body}>{$t(K + 'start', 'Choose a photo of yours, then pick a look.')}</Text></Card>}
      {pic && !ready ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginBottom: S.sm }]}>{$t(K + 'making', 'Making your picture…')}</Text> : null}
      <View style={[row, { marginBottom: S.md }]}>{themes.map(t => <Chip key={t.key} label={d.themes.find(x => x.key === t.key)?.name === t.name ? $t(`${K}t_${t.key}`, t.name) : t.name} active={k === t.key} onPress={() => setK(t.key)} />)}</View>
      {th ? <><Field label={$t(`${K}one_${k}`, th.one)} value={one} maxLength={ONE_MAX} onChangeText={setOne} /><Field label={$t(`${K}two_${k}`, th.two)} value={two} maxLength={TWO_MAX} onChangeText={setTwo} /></> : null}
      {k === 'quote' && d.quotes.length ? <><Text style={[T.small, { marginBottom: 6 }]}>{$t(K + 'ready', 'Or use one of ours')}</Text><View style={[row, { marginBottom: S.md }]}>{d.quotes.slice(0, 12).map(q => <Chip key={q} label={q} active={one === q} onPress={() => { setOne(q); setTwo(''); }} />)}</View></> : null}
      {frag ? <><Text style={[T.small, { marginBottom: 6 }]}>{$t(K + 'strength', 'Strength')}</Text><View style={[row, { marginBottom: S.md }]}>{STRONG.map(([n, v, l]) => <Chip key={n} label={$t(`${K}s_${n}`, l)} active={power === v} onPress={() => setPower(v)} />)}</View></> : null}
      <View style={row}><Btn title={busy === 'png' ? '…' : $t(K + 'save', 'Save picture')} icon="download" disabled={!go} onPress={() => save('png')} /><Btn kind="ink" title={busy === 'post' ? '…' : $t(K + 'post', 'Use in a post')} icon="plus" disabled={!go} onPress={() => save('post')} /><Btn kind="ghost" title={busy === 'pdf' ? '…' : $t(K + 'pdf', 'Save PDF')} disabled={!go || !online()} onPress={() => save('pdf')} /></View>
      <Text style={[T.small, { color: C.inkSoft, marginTop: S.sm }]}>{counted.current ? $t(K + 'counted', 'This photo is counted. Change the look and save again as often as you like.') : leftLine(d.status)}</Text>
      {ask ? <View style={{ marginTop: S.md }} accessibilityLiveRegion="polite"><Text style={T.body}>{askLine(ask)}</Text><View style={[row, { marginTop: S.sm }]}>{canPay(ask) ? <Btn small title={`${$t(K + 'pay', 'Pay and save')} · ${rupeeText(ask.paise)}`} icon="cash" disabled={!!busy} onPress={() => save(want.current, ask.paise)} /> : null}<Btn small kind="ghost" title={$t(K + 'not_now', 'Not now')} onPress={() => setAsk(null)} /></View></View> : null}
      <Text style={[T.small, { marginTop: S.md, color: C.inkSoft }]}>{$t(K + 'note', 'Use your own photo, or one you may use. Saving as a PDF sends the finished picture to make the page; it is not kept.')}</Text>
    </> : null}
  </Screen>{toast}</View>;
}
