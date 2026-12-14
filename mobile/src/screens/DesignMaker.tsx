// Design maker (owner 13 Dec 2026; server switch designMaker, OFF): the person's own words become a resume, an invitation, a visiting card
// or a photo card, saved as a picture (PNG) or a PDF. The picture is drawn on this phone; the PDF is that same picture put on a page by
// the server, which keeps nothing. One finished design counts once (free ones a day, then the admin's price: asked before paying).
import { Ev } from '../lib/motionEvent';
import { t as $t } from '../lib/config';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { View, Text, useWindowDimensions } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Field, Chip, useToast } from '../components/UI';
import { call, online } from '../lib/api';
import { pickMedia } from '../lib/media';
import { savePng, saveFile } from '../lib/savePng';
import { RajiDraft } from '../components/RajiDraft';
import { DesignSheet, SheetRef } from '../components/DesignSheet';
import { DesignKind, KINDS, KIND_ORDER, LOOKS, layout, lookOf, pixels, ready, fileName } from '../lib/designKinds';
import { MakerState, leftLine, canMake, PriceAsk, newIdem, askFrom, canPay, askLine } from '../lib/maker';
import { rupeeText } from '../lib/applyFee';

const K = 'app.screens.DesignMaker.';
export function DesignMaker({ route }: any) {
  const start: DesignKind = KIND_ORDER.includes(route?.params?.kind) ? route.params.kind : 'resume';
  const [st, setSt] = useState<MakerState | null | undefined>(undefined); const [kind, setKind] = useState<DesignKind>(start); const [look, setLook] = useState('sky');
  const [v, setV] = useState<Record<string, string>>(route?.params?.values ?? {}); const [photo, setPhoto] = useState<string | null>(null);
  const [busy, setBusy] = useState(false); const [ask, setAsk] = useState<PriceAsk | null>(null); const { toast, show } = useToast(); const { width } = useWindowDimensions();
  const sheet = useRef<SheetRef>(null); const idem = useRef(newIdem()); const counted = useRef(false); const want = useRef<'png' | 'pdf'>('png');
  useEffect(() => { call<MakerState>('GET', '/maker').then(setSt).catch(() => setSt(null)); }, []);
  const k = KINDS[kind]; const ops = useMemo(() => layout(kind, v, lookOf(look)), [kind, v, look]); const mine = st?.design;
  const pickKind = (n: DesignKind) => { if (n === kind) return; setKind(n); counted.current = false; idem.current = newIdem(); setAsk(null); };      // another kind is another design
  const pick = async () => { try { const m = await pickMedia('gallery', 'images'); if (m) setPhoto(m.uri); } catch (e: any) { show(e.message, 'err'); } };
  // The first save of a design counts it. Past the free ones the server answers with the price; nothing is paid until the person taps the price.
  const save = async (as: 'png' | 'pdf', payPaise?: number) => {
    if (busy || !ready(kind, v, !!photo)) return; want.current = as; setBusy(true);
    try {
      if (!counted.current) { const now = await call<any>('POST', '/maker/use', { tool: 'design', idem: idem.current, ...(payPaise ? { payPaise } : {}) }); setSt(s => (s ? { ...s, design: now } : s)); counted.current = true; setAsk(null); }
      const px = pixels(kind); const png = await sheet.current!.png(px.width, px.height); const name = fileName(kind, v);
      if (as === 'png') { if (await savePng(png, name)) show($t(K + 'saved_png', 'Picture saved')); return; }
      const r = await call<{ pdf: string }>('POST', '/maker/design/pdf', { kind, png: png.replace(/\s/g, '') }, 30000);
      if (await saveFile(r.pdf, name, 'pdf', 'application/pdf')) show($t(K + 'saved_pdf', 'PDF saved'));
    } catch (e: any) {
      const price = askFrom(e?.status, e?.body);
      if (price) setAsk(price);
      else if (e?.status === 409) { idem.current = newIdem(); setAsk(null); show($t(K + 'pay_again', "That payment can't be used again. Tap Save to see the price."), 'err'); }
      else show(e?.message ?? 'Not saved. Please try again.', 'err');
    } finally { setBusy(false); }
  };
  if (st === undefined) return <Screen><Header title={$t(K + 'title', 'Design maker')} /></Screen>;
  if (!mine?.on) return <Screen><Header title={$t(K + 'title', 'Design maker')} /><Text style={T.small}>{$t(K + 'off', "The design maker isn't available right now.")}</Text></Screen>;
  const shown = Math.min(width - S.lg * 2, 420); const ok = ready(kind, v, !!photo); const may = counted.current || canMake(mine);
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t(K + 'title', 'Design maker')} sub={$t(K + 'sub', 'Your words, made into a design. Save it as a picture or a PDF.')} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.md }}>{KIND_ORDER.map(n => <Chip key={n} label={$t(`${K}kind_${n}`, KINDS[n].name)} active={kind === n} onPress={() => pickKind(n)} />)}</View>
    {k.fields.map(f => <Field key={`${kind}.${f.key}`} label={$t(`${K}f_${kind}_${f.key}`, f.label)} placeholder={f.hint ? $t(`${K}h_${kind}_${f.key}`, f.hint) : undefined} value={v[f.key] ?? ''} maxLength={f.max}
      multiline={!!f.lines} numberOfLines={f.lines} onChangeText={(t: string) => setV(o => ({ ...o, [f.key]: t }))} />)}
    {kind === 'resume' && st?.raji?.design ? <RajiDraft tool="design" hint={$t(K + 'raji_hint', 'Your work and what you are good at, in a line or two')} useTitle={$t(K + 'raji_use', 'Use as “About you”')} use={t => setV(o => ({ ...o, about: t.slice(0, 300) }))} /> : null}
    {k.photo ? <Btn small kind="ghost" icon="image" style={{ alignSelf: 'flex-start', marginBottom: S.md }} title={photo ? $t(K + 'change_photo', 'Change photo') : $t(K + 'add_photo', 'Add your photo')} onPress={pick} /> : null}
    <Text style={[T.small, { marginBottom: 6 }]}>{$t(K + 'colour', 'Colour')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.md }}>{LOOKS.map(l => <Ev key={l.key} motionKey="glow.r132_studio_graphics_theme" kind="slide" when={look === l.key} trigger={look === l.key}><Chip label={$t(`${K}look_${l.key}`, l.name)} color={l.accent} active={look === l.key} onPress={() => setLook(l.key)} /></Ev>)}</View>
    <Card style={{ padding: 0, overflow: 'hidden', alignSelf: 'center' }}><DesignSheet ref={sheet} ops={ops} w={k.w} h={k.h} shown={shown} photoUri={photo} /></Card>
    <Text style={[T.small, { color: C.inkSoft, marginTop: S.sm }]}>{counted.current ? $t(K + 'counted', 'This design is counted. Change it and save again as often as you like.') : leftLine(mine)}</Text>
    {!ok ? <Text style={[T.small, { color: C.inkSoft, marginTop: 4 }]}>{k.photo && !photo ? $t(K + 'need_photo', 'Add your photo and the big line first.') : $t(K + 'need_words', 'Fill in the first line to save.')}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}>
      <Btn title={busy && want.current === 'png' ? '…' : $t(K + 'save_png', 'Save picture')} icon="image" disabled={busy || !ok || !may || !!ask || (!counted.current && !online())} onPress={() => save('png')} />
      <Btn kind="ink" title={busy && want.current === 'pdf' ? '…' : $t(K + 'save_pdf', 'Save PDF')} icon="download" disabled={busy || !ok || !may || !!ask || !online()} onPress={() => save('pdf')} /></View>
    {ask ? <View style={{ marginTop: S.md }} accessibilityLiveRegion="polite">
      <Text style={T.body}>{askLine(ask)}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
        {canPay(ask) ? <Btn small title={`${$t(K + 'pay_and_save', 'Pay and save')} · ${rupeeText(ask.paise)}`} icon="cash" disabled={busy} onPress={() => save(want.current, ask.paise)} /> : null}
        <Btn small kind="ghost" title={$t(K + 'not_now', 'Not now')} disabled={busy} onPress={() => setAsk(null)} /></View>
      {canPay(ask) ? null : <Text style={[T.small, { color: C.inkSoft, marginTop: S.xs }]}>{$t(K + 'need_credits', 'Add credits first, or come back tomorrow for the free ones.')}</Text>}
    </View> : null}
    <Text style={[T.small, { marginTop: S.md, color: C.inkSoft }]}>{$t(K + 'note', 'The PDF is the same picture on a page, so its words cannot be copied out of it.')}</Text>
  </Screen>{toast}</View>;
}
