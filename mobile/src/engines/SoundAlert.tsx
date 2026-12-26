// Sound alerts (features.soundAlert, OFF; owner yes 26 Dec 2026): for people who do not hear well, or who sit with earphones. The phone lies on the table, listens, and shows a door bell, a crying baby, a cooker, a horn or
// a knock so big that one sees it from across the room. Only while the page is open and only when the person starts it; nothing is recorded, kept or sent. It can miss a sound, and it says so.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Animated, Pressable, Text, useWindowDimensions, View } from 'react-native';
import { useComfort } from '../lib/comfort';
import { confirm } from '../lib/dialog';
import { t as $t } from '../lib/config';
import { MoModal, useReduceMotion } from '../lib/motion';
import { stayAwake } from '../lib/stayAwake';
import { Btn, Card, Field, ToggleRow } from '../components/UI';
import { Icon } from '../components/Icon';
import { Head, line, Note, Page, wrap } from '../ideas/kit';
import { DUR, EASE } from '../theme/motionTokens';
import { C, S, T, vfs } from '../theme/tokens';
import { ALERT_INK, AlertArt } from './alertArt';
import { alike, ALERTS, Ear, HOP, SIZE, type Alert, type Print } from './alerts';
import { useChoice } from './choice';
import { loud } from './hear';
import { useKept } from './keep';
import { shakeNow } from './Touch';
import { canHear, cantHear, useEar } from './useEar';

const K = 'app.engines.SoundAlert.', EVERY: string[] = [...ALERTS], LISTED = ALERTS.filter(a => a !== 'own');
const nameOf = (a: Alert): string => ({ smoke: $t(K + 'smoke', 'Smoke alarm'), baby: $t(K + 'baby', 'A baby cries'), bell: $t(K + 'bell', 'Door bell'), knock: $t(K + 'knock', 'Somebody knocks'), cooker: $t(K + 'cooker', 'Cooker whistle'), horn: $t(K + 'horn', 'A horn'), loud: $t(K + 'loud', 'Something very loud'), own: $t(K + 'own', 'Your own bell') })[a];
type Bell = { name: string; print: Print }; type Kept = { off: string[]; shake: boolean | null; bells: Bell[] };
const isPrint = (p: any): p is Print => Array.isArray(p) && p.length === 320 && p.every((v: any) => typeof v === 'number' && Number.isFinite(v));
const read = (r: any): Kept => ({ off: (Array.isArray(r?.off) ? r.off : []).filter((x: any) => EVERY.includes(x)), shake: typeof r?.shake === 'boolean' ? r.shake : null, bells: (Array.isArray(r?.bells) ? r.bells : []).filter((b: any) => typeof b?.name === 'string' && isPrint(b?.print)).slice(0, 4).map((b: any) => ({ name: b.name.slice(0, 30), print: b.print })) });
const clock = (t: number) => { const d = new Date(t); return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`; };

/** The alert itself: the whole glass in one colour. It breathes slowly; it never flickers, which could harm a person with epilepsy. */
function Big({ k, name, at, onOk }: { k: Alert; name: string; at: number; onOk: () => void }) {
  const { width, height } = useWindowDimensions(), rm = useReduceMotion(), v = useRef(new Animated.Value(1)).current, size = Math.min(width, height) * 0.62;
  useEffect(() => { if (rm) return; const a = Animated.loop(Animated.sequence([Animated.timing(v, { toValue: 0.86, duration: DUR.slow, easing: EASE.wave, useNativeDriver: true }), Animated.timing(v, { toValue: 1, duration: DUR.slow, easing: EASE.wave, useNativeDriver: true })])); a.start(); return () => a.stop(); }, [rm, v]);
  return <MoModal visible animationType="fade" onRequestClose={onOk} statusBarTranslucent><Pressable accessibilityRole="button" accessibilityLabel={`${name}. ${$t(K + 'seen', 'Tap when you have seen it')}`} onPress={onOk} style={{ flex: 1, backgroundColor: ALERT_INK[k], alignItems: 'center', justifyContent: 'center', padding: 24, gap: 12 }}>
    <Animated.View style={{ transform: [{ scale: v }] }}><AlertArt k={k} size={size} /></Animated.View><Text accessibilityRole="alert" adjustsFontSizeToFit numberOfLines={2} style={{ color: '#fff', fontSize: vfs(44), fontWeight: '900', textAlign: 'center' }}>{name}</Text><Text style={{ color: '#fff', fontSize: vfs(20), fontWeight: '700' }}>{clock(at)}</Text><Text style={{ color: '#fff', fontSize: vfs(16), marginTop: 18 }}>{$t(K + 'seen', 'Tap when you have seen it')}</Text></Pressable></MoModal>;
}

export function SoundAlert() { return canHear ? <Listener /> : <Page title={$t(K + 'title', 'Sound alerts')}><Card><Text style={T.body}>{cantHear()}</Text></Card></Page>; }
function Listener() {
  const may = useChoice('alertSounds', EVERY), [k, keep] = useKept<Kept>('soundalert', { off: [], shake: null, bells: [] }, read), mine = useComfort(s => s.buzz), shakes = k.shake ?? mine !== 'off', rm = useReduceMotion();
  const want = useMemo(() => ALERTS.filter(a => may.includes(a) && !k.off.includes(a) && (a !== 'own' || k.bells.length)), [may, k.off, k.bells]); const [big, setBig] = useState<{ k: Alert; name: string; at: number } | null>(null), [past, setPast] = useState<{ k: Alert; name: string; at: number }[]>([]), [teach, setTeach] = useState(false), [got, setGot] = useState<Print | null>(null), [name, setName] = useState('');
  const mind = useRef<Ear>(new Ear(want, [])), level = useRef(new Animated.Value(0)).current, n = useRef(0), now = useRef({ want, bells: k.bells, shakes, teach }); now.current = { want, bells: k.bells, shakes, teach };
  useEffect(() => { mind.current.want = new Set(teach ? [] : want); mind.current.own = k.bells.map(b => b.print); }, [want, k.bells, teach]);
  const ear = useEar(SIZE, HOP, x => {
    const e = mind.current, a = e.hear(x); if (n.current++ % 3 === 0) Animated.timing(level, { toValue: Math.min(1, loud(x) * 5), duration: DUR.flick, useNativeDriver: true }).start();
    if (now.current.teach) { const p = e.sound(); if (p) { setGot(p); setTeach(false); } return; } if (!a) return;
    let word = nameOf(a); if (a === 'own') { const p = e.sound(), b = p && [...now.current.bells].sort((q, r) => alike(r.print, p) - alike(q.print, p))[0]; if (b) word = b.name; } const one = { k: a, name: word, at: Date.now() }; setBig(one); setPast(l => [one, ...l].slice(0, 20)); if (now.current.shakes) shakeNow([0, 500, 200, 500, 200, 800]); });
  useEffect(() => { stayAwake(ear.on, 'alerts'); return () => stayAwake(false, 'alerts'); }, [ear.on]); useEffect(() => { if (!ear.on) { setTeach(false); level.setValue(0); } }, [ear.on, level]);
  const start = async () => { mind.current = new Ear(want, k.bells.map(b => b.print)); await ear.start(); }, learn = async () => { setGot(null); mind.current = new Ear([], []); setTeach(true); if (!ear.on && !(await ear.start())) setTeach(false); };
  const drop = async (i: number) => { if (await confirm({ title: $t(K + 'drop_q', 'Forget this bell?'), message: k.bells[i].name, ok: $t(K + 'drop', 'Forget it') })) keep(o => ({ ...o, bells: o.bells.filter((_, j) => j !== i) })); };
  return <Page title={$t(K + 'title', 'Sound alerts')} sub={$t(K + 'sub', 'See what others hear')}>{big ? <Big {...big} onOk={() => setBig(null)} /> : null}
    <Card style={{ alignItems: 'center', gap: S.sm }}>
      <Pressable accessibilityRole="button" accessibilityState={{ selected: ear.on }} accessibilityLabel={ear.on ? $t(K + 'stop', 'Stop listening') : $t(K + 'start', 'Start listening')} onPress={() => (ear.on ? ear.stop() : start())} style={{ width: 176, height: 176, alignItems: 'center', justifyContent: 'center' }}>
        {ear.on && !rm ? <Animated.View pointerEvents="none" style={{ position: 'absolute', width: 132, height: 132, borderRadius: 66, backgroundColor: C.violet, opacity: 0.22, transform: [{ scale: level.interpolate({ inputRange: [0, 1], outputRange: [1, 1.34] }) }] }} /> : null}
        <View style={{ width: 128, height: 128, borderRadius: 64, alignItems: 'center', justifyContent: 'center', gap: 4, backgroundColor: ear.on ? C.violet : C.violetSoft }}><Icon name={ear.on ? 'wave' : 'mic'} size={38} color={ear.on ? '#fff' : C.violet} /><Text numberOfLines={1} adjustsFontSizeToFit style={{ fontWeight: '800', fontSize: vfs(15), color: ear.on ? '#fff' : C.violet, paddingHorizontal: 8 }}>{ear.on ? $t(K + 'on', 'Listening') : $t(K + 'go', 'Start')}</Text></View></Pressable>
      {ear.said ? <Text accessibilityRole="alert" style={[T.body, { textAlign: 'center' }]}>{ear.said}</Text> : null}
      <Text style={[T.small, { textAlign: 'center' }]}>{$t(K + 'keep', 'Leave this page open and the phone near you, best on its charger. Nothing is recorded and nothing is sent.')}</Text></Card>
    <Card style={{ flexDirection: 'row', gap: S.sm, alignItems: 'flex-start' }}><Icon name="shield" size={22} color={C.ink} /><Text style={[T.body, { flex: 1 }]}>{$t(K + 'miss', 'It can miss a sound or take one for another. It never replaces a smoke alarm with a light, or a person who looks after you.')}</Text></Card>
    {past.length ? <Card style={{ gap: S.sm }}><Head>{$t(K + 'past', 'Seen since you opened this page')}</Head>{past.map(p => <View key={p.at + p.k} style={line}><View style={{ width: 34, height: 34, borderRadius: 11, alignItems: 'center', justifyContent: 'center', backgroundColor: ALERT_INK[p.k] }}><AlertArt k={p.k} size={24} /></View><Text style={[T.body, { flex: 1, color: C.ink }]}>{p.name}</Text><Text style={T.small}>{clock(p.at)}</Text></View>)}</Card> : null}
    <Card style={{ gap: S.sm }}><Head>{$t(K + 'which', 'What shall I watch for?')}</Head>{LISTED.filter(a => may.includes(a)).map(a => <View key={a} style={line}><View style={{ width: 40, height: 40, borderRadius: 13, alignItems: 'center', justifyContent: 'center', backgroundColor: ALERT_INK[a] }}><AlertArt k={a} size={28} /></View><View style={{ flex: 1 }}><ToggleRow label={nameOf(a)} value={!k.off.includes(a)} onChange={v => keep(o => ({ ...o, off: v ? o.off.filter(x => x !== a) : [...o.off, a] }))} /></View></View>)}
      <ToggleRow label={$t(K + 'shake', 'Shake the phone too')} value={shakes} onChange={v => keep(o => ({ ...o, shake: v }))} /></Card>
    {may.includes('own') ? <Card style={{ gap: S.sm }}><Head>{$t(K + 'teach', 'Teach it your own bell')}</Head><Note>{$t(K + 'teach_how', 'It must be quiet around you. Press the button, ring your bell once, and wait. Only a few numbers are kept, on this phone.')}</Note>
      {k.bells.map((b, i) => <View key={i} style={line}><Icon name="bell" size={20} color={C.violet} /><Text style={[T.body, { flex: 1, color: C.ink }]}>{b.name}</Text><Btn small iconOnly kind="ghost" icon="trash" title={$t(K + 'drop', 'Forget it')} onPress={() => drop(i)} /></View>)}
      {got ? <View style={{ gap: S.sm }}><Text accessibilityRole="alert" style={T.body}>{$t(K + 'heard', 'I heard it. What is it called?')}</Text><Field accessibilityLabel={$t(K + 'bell_name', 'Name')} placeholder={$t(K + 'bell_hint', 'For example: front door')} value={name} onChangeText={v => setName(v.slice(0, 30))} /><View style={wrap}><Btn small icon="check" title={$t(K + 'save', 'Remember it')} disabled={!name.trim()} onPress={() => { const b = { name: name.trim(), print: got }; keep(o => ({ ...o, bells: [...o.bells, b].slice(-4) })); setGot(null); setName(''); }} /><Btn small kind="ghost" title={$t(K + 'once_more', 'Ring it again')} onPress={learn} /></View></View>
        : k.bells.length < 4 ? <Btn small icon="bell" style={{ alignSelf: 'flex-start' }} title={teach ? $t(K + 'ring', 'Ring it now…') : $t(K + 'learn', 'Listen to my bell')} disabled={teach} onPress={learn} /> : null}</Card> : null}
  </Page>;
}
