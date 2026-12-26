// "Know it" (features.knowIt, OFF; owner yes 26 Dec 2026): point the camera at a bird, a plant, an insect or a thing and read its name, also the one people use in their own language. The camera page (Eye.tsx) looks,
// knowRules.ts puts a few looks together. No picture leaves the phone; the list of finds (name and day, no picture, no place) stays on this phone.
import React, { useEffect, useRef, useState } from 'react';
import { AppState, Platform, Text, useWindowDimensions, View } from 'react-native';
import { shownLang, t as $t, useConfig } from '../lib/config';
import { confirm } from '../lib/dialog';
import { isLowEnd } from '../lib/deviceClass';
import { dateIn, num } from '../lib/locale';
import { pickMedia } from '../lib/media';
import { useScreenFocused } from '../lib/oneSound';
import { stayAwake } from '../lib/stayAwake';
import { Btn, Card, Chip } from '../components/UI';
import { Icon } from '../components/Icon';
import { Head, Note, Page, wrap } from '../ideas/kit';
import { C, R, S, T, vfs } from '../theme/tokens';
import { useChoice, useMost } from './choice';
import { Eye, filesFor, whyWord, type EyeRef } from './Eye';
import { far, type Seen } from './eyeRules';
import { useKept } from './keep';
import { add, KINDS, ownName, readFinds, together, type Find, type Kind, type Look } from './knowRules';
import { forget, smallCopy } from './smallCopy';

const K = 'app.engines.Know.', EVERY: string[] = [...KINDS], AWAY = 10 * 60_000;
const kindWord = (k: Kind): string => ({ things: $t(K + 'things', 'Things'), birds: $t(K + 'birds', 'Birds'), plants: $t(K + 'plants', 'Plants'), insects: $t(K + 'insects', 'Insects') })[k];
/** A small copy of a photo as text for the camera page; it goes nowhere else. */
async function asText(uri: string, w: number, h: number): Promise<string | null> {
  const c = await smallCopy(uri, w, h, 640); if (!c) return null;
  try {
    if (Platform.OS !== 'web') { const { File } = require('expo-file-system'); return `data:image/jpeg;base64,${await new File(c.uri).base64()}`; }
    const b = await (await fetch(c.uri)).blob(); return await new Promise(ok => { const r = new (globalThis as any).FileReader(); r.onload = () => ok(String(r.result)); r.onerror = () => ok(null); r.readAsDataURL(b); });
  } catch { return null; } finally { forget(c.uri); }
}

export function KnowIt() {
  const may = useChoice('knowKinds', EVERY), most = useMost('knowFinds', 100), list = KINDS.filter(k => may.includes(k)), lang = useConfig(c => shownLang(c.cfg)) || 'en', { width } = useWindowDimensions(), here = useScreenFocused();
  const [finds, keep] = useKept<Find[]>('finds', [], readFinds), [pick, setPick] = useState<Kind>('things'), kind = list.includes(pick) ? pick : list[0], [on, setOn] = useState(false), [size, setSize] = useState<number | null>(null), [load, setLoad] = useState<number | null>(null), [ready, setReady] = useState(false);
  const [now, setNow] = useState(() => together([])), [still, setStill] = useState(false), [no, setNo] = useState(''); const eye = useRef<EyeRef>(null), looks = useRef<Look[]>([]), kindNow = useRef(kind), hold = useRef(false), away = useRef(false); kindNow.current = kind; hold.current = still;
  useEffect(() => { if (!kind || on) return; let live = true; setSize(null); void filesFor(kind).then(x => { if (live) setSize(x); }); return () => { live = false; }; }, [kind, on]);
  useEffect(() => { if (!on) return; stayAwake(true, 'know'); const t = setTimeout(() => setOn(false), AWAY), s = AppState.addEventListener('change', x => { if (x === 'background' && !away.current) setOn(false); }); return () => { stayAwake(false, 'know'); clearTimeout(t); s.remove(); }; }, [on]);
  useEffect(() => { if (!here) setOn(false); }, [here]);
  const fresh = () => { looks.current = []; setNow(together([])); setStill(false); };
  const start = () => { fresh(); setNo(''); setReady(false); setLoad(null); setOn(true); };
  const turn = (k: Kind) => { if (k === kind) return; setPick(k); fresh(); if (on) { setReady(false); setLoad(null); void filesFor(k).then(x => { if (x > 0) eye.current?.tell({ t: 'want', k }); else { setOn(false); setNo(x < 0 ? whyWord('offline') : $t(K + 'not_here', 'This is not ready yet. Please look again later.')); } }); } };
  const seen = (m: Seen) => {
    if (m.t === 'load') return setLoad(far(m.a, m.b)); if (m.t === 'ready') return setReady(true); if (m.t === 'no') { if (m.why === 'photo') { fresh(); return setNo($t(K + 'bad_photo', 'This photo could not be opened.')); } setOn(false); return setNo(whyWord(m.why)); }
    if (m.t !== 'name' || m.k !== kindNow.current) return; if (m.photo) { looks.current = []; hold.current = true; setStill(true); return setNow(together([m.l], 1)); } if (hold.current) return;
    looks.current = [...looks.current.slice(-3), m.l]; setNow(together(looks.current));
  };
  const photo = async () => { const p = await (away.current = true, pickMedia('gallery', 'images')).catch(() => null).finally(() => { away.current = false; }); if (!p) return; const d = await asText(p.uri, p.width ?? 0, p.height ?? 0); if (d) { setNo(''); eye.current?.tell({ t: 'photo', d }); } else setNo($t(K + 'bad_photo', 'This photo could not be opened.')); };
  const title = $t(K + 'title', 'Know it'); if (isLowEnd()) return <Page title={title}><Card><Text style={T.body}>{$t(K + 'weak', 'This phone is not strong enough for it.')}</Text></Card></Page>;
  if (!kind) return <Page title={title}><Card><Text style={T.body}>{$t(K + 'nothing', 'There is nothing to choose at the moment.')}</Text></Card></Page>;
  const w = Math.min(width - S.lg * 2, 520), top = now.list[0], own = top ? ownName(top.latin, lang) : null, got = !!top && finds.some(f => f.k === kind && f.name === top.name);
  const line = !ready ? load === null ? $t(K + 'opens', 'Opening…') : $t(K + 'loads', 'Loading {n}%').replace('{n}', String(load)) : now.state === 'looking' ? $t(K + 'look', 'Point at one thing and hold still') : now.state === 'none' ? $t(K + 'unknown', 'I do not know this one. Go closer, or choose another kind.') : '';
  return <Page title={title} sub={$t(K + 'sub', 'The name of what your camera sees')}>
    <View accessibilityRole="radiogroup" style={wrap}>{list.map(k => <Chip key={k} label={kindWord(k)} active={k === kind} onPress={() => turn(k)} />)}</View>
    {on ? <><View style={{ width: w, height: w * 1.1, borderRadius: R.lg, overflow: 'hidden', backgroundColor: '#000', alignSelf: 'center' }}><Eye ref={eye} look="name" kind={kind} back onSeen={seen} label={$t(K + 'sees', 'What the camera sees')} style={{ flex: 1 }} />
        <View pointerEvents="none" style={{ position: 'absolute', left: '14%', top: '14%', right: '14%', bottom: '14%', borderRadius: 26, borderWidth: 3, borderColor: now.state === 'sure' ? '#7CF5B0' : 'rgba(255,255,255,0.7)' }} /></View>
      <Card style={{ gap: S.sm }}><View accessibilityLiveRegion="polite" style={{ gap: 4 }}>{line ? <Text style={T.body}>{line}</Text> : null}
          {top && !line ? <><Text style={T.small}>{now.state === 'sure' ? $t(K + 'is', 'This is') : $t(K + 'maybe', 'Perhaps')}</Text><Text style={{ color: C.ink, fontWeight: '900', fontSize: vfs(24) }}>{own ?? top.name}</Text>{own || top.latin && top.latin !== top.name ? <Text style={T.small}>{[own ? top.name : '', top.latin !== top.name ? top.latin : ''].filter(Boolean).join(' · ')}</Text> : null}
            {now.state === 'maybe' && now.list.length > 1 ? <Text style={T.small}>{$t(K + 'or', 'Or: {n}').replace('{n}', now.list.slice(1).map(x => ownName(x.latin, lang) ?? x.name).join(', '))}</Text> : null}</> : null}</View>
        <View style={wrap}>{top && !line ? <Btn small icon={got ? 'check' : 'bookmark'} disabled={got} title={got ? $t(K + 'kept', 'In my finds') : $t(K + 'keep', 'Keep it')} onPress={() => keep(l => add(l, { k: kind, name: top.name, latin: top.latin, at: Date.now() }, most))} /> : null}
          {still ? <Btn small kind="ghost" icon="camera" title={$t(K + 'again', 'Back to the camera')} onPress={fresh} /> : <Btn small kind="ghost" icon="image" title={$t(K + 'photo', 'From a photo')} disabled={!ready} onPress={() => void photo()} />}<Btn small kind="ghost" icon="close" title={$t(K + 'stop', 'Stop')} onPress={() => setOn(false)} /></View></Card></>
      : <Card style={{ gap: S.sm }}><View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><Icon name="search" size={22} color={C.violet} /><Text style={[T.body, { flex: 1 }]}>{$t(K + 'how', 'Choose what it is, start the camera and point at it. The name comes after a few looks.')}</Text></View>
        {size === 0 ? <Text style={T.body}>{$t(K + 'not_here', 'This is not ready yet. Please look again later.')}</Text> : size === -1 ? <Text style={T.body}>{whyWord('offline')}</Text> : null}<Btn icon="camera" title={$t(K + 'start', 'Start the camera')} disabled={!size || size < 0} onPress={start} />
        {size && size > 0 ? <Note>{$t(K + 'once', 'The first time it loads {n} MB. After that it is on your phone.').replace('{n}', num(size))}</Note> : null}</Card>}
    {no ? <Card><Text accessibilityRole="alert" style={T.body}>{no}</Text></Card> : null}
    {finds.length ? <Card style={{ gap: S.sm }}><Head>{$t(K + 'mine', 'My finds: {n}').replace('{n}', String(finds.length))}</Head>{finds.slice(0, 30).map(f => <View key={f.k + f.name} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><Text style={[T.body, { flex: 1 }]}>{ownName(f.latin, lang) ?? f.name}</Text><Text style={T.small}>{`${kindWord(f.k)}, ${dateIn(lang, f.at, { day: 'numeric', month: 'short' })}`}</Text></View>)}
      <Btn small kind="ghost" icon="trash" title={$t(K + 'clear', 'Forget my finds')} onPress={() => void confirm({ title: $t(K + 'clear_ask', 'Forget all your finds?'), ok: $t(K + 'clear_yes', 'Forget them'), cancel: $t(K + 'clear_no', 'Keep them') }).then(y => { if (y) keep([]); })} /></Card> : null}
    <Note>{$t(K + 'care', 'It can be wrong, and many plants of India are missing. Never eat or touch something because of this name. The picture stays on this phone and is not kept.')}</Note></Page>;
}
