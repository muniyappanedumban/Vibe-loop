// Hand signs in Videos (features.handSigns, OFF; owner yes 26 Dec 2026): the phone stands on the table, a hand moved up brings the next video, an open palm stops it, a thumb up likes it. The camera page (Eye.tsx) looks,
// gestureRules.ts decides; no picture is kept or sent. The person starts it each time and sees all the while that the camera is on: a small round picture of themselves, a tap on it ends it.
import React, { useEffect, useRef, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import Svg, { Circle } from 'react-native-svg';
import { call } from '../lib/api';
import { buzz } from '../lib/comfort';
import { t as $t, useSwitch } from '../lib/config';
import { isLowEnd } from '../lib/deviceClass';
import { num } from '../lib/locale';
import { MoModal } from '../lib/motion';
import { Btn } from '../components/UI';
import { Icon } from '../components/Icon';
import { C, R, S, T, vfs } from '../theme/tokens';
import { useChoice, useMost } from './choice';
import { Eye } from './Eye';
import { far, type Seen, type Why } from './eyeRules';
import { handStep, HANDS, IN_VIDEOS, noHand, SIGNS, type Sign } from './gestureRules';

const K = 'app.engines.HandSigns.', SIDE = 72, RING = 2 * Math.PI * 33, EVERY: string[] = SIGNS.filter(s => IN_VIDEOS[s]);
export type HandAct = 'next' | 'back' | 'pause' | 'like';
export const useHandSigns = (): boolean => useSwitch('handSigns') && !isLowEnd();
const signWord = (s: Sign): string => ({ swipeUp: $t(K + 'up', 'Hand up: next video'), swipeDown: $t(K + 'down', 'Hand down: the one before'), palm: $t(K + 'palm', 'Open palm: stop or go on'), up: $t(K + 'thumb', 'Thumb up: like'), love: $t(K + 'love', 'Thumb, first and little finger: like') } as Partial<Record<Sign, string>>)[s] ?? '';
const did = (a: HandAct): string => ({ next: $t(K + 'did_next', 'Next video'), back: $t(K + 'did_back', 'The one before'), pause: $t(K + 'did_pause', 'Stop or go on'), like: $t(K + 'did_like', 'Liked') })[a];
const whyWord = (w: Why): string => ({ old: $t(K + 'old', 'This phone’s system is too old for hand signs.'), camera: $t(K + 'no_camera', 'Hand signs need the camera. You can allow it in your phone’s settings.'), busy: $t(K + 'busy', 'Another app or a call is using the camera.'), nocamera: $t(K + 'none', 'No camera was found.'),
  offline: $t(K + 'offline', 'You are offline. The first time needs the internet.'), wait: $t(K + 'soon', 'Not ready yet. Please try again in a minute.') } as Partial<Record<Why, string>>)[w] ?? $t(K + 'broke', 'It did not start. Please try again.');

export function HandSigns({ top, onAct }: { top: number; onAct: (a: HandAct) => void }) {
  const may = useChoice('handKinds', EVERY), hold = useMost('handHold', HANDS.hold), signs = SIGNS.filter(s => IN_VIDEOS[s] && may.includes(s));
  const [ask, setAsk] = useState(false), [on, setOn] = useState(false), [size, setSize] = useState<number | null>(null), [says, setSays] = useState(''), [part, setPart] = useState(0), [ready, setReady] = useState(false); const st = useRef(noHand()), act = useRef(onAct), quiet = useRef<any>(0); act.current = onAct;
  useEffect(() => () => clearTimeout(quiet.current), []);
  const tell = (w: string, ms = 1400) => { setSays(w); clearTimeout(quiet.current); if (ms) quiet.current = setTimeout(() => setSays(''), ms); };
  const open = () => { setAsk(true); setSays(''); setSize(null); call<Record<string, { here: boolean; bytes: number }>>('GET', '/engine-packs').then(p => setSize(p.eye?.here && p.hands?.here ? p.eye.bytes + p.hands.bytes : 0)).catch(() => setSize(-1)); };
  const start = () => { setAsk(false); st.current = noHand(); setReady(false); setPart(0); setOn(true); tell($t(K + 'opens', 'Opening…'), 0); };
  const seen = (m: Seen) => {
    if (m.t === 'load') return tell($t(K + 'loads', 'Loading {n}%').replace('{n}', String(far(m.a, m.b))), 0);
    if (m.t === 'ready') { setReady(true); return tell($t(K + 'show', 'Show me your hand'), 2600); }
    if (m.t === 'no') { setOn(false); return tell(whyWord(m.why), 4200); }
    if (m.t === 'slow') return tell($t(K + 'slow', 'This phone is a little slow for it. Hold a sign longer.'), 3500);
    if (m.t !== 'hand') return;
    const r = handStep(st.current, m, Date.now(), { ...HANDS, hold, signs }); st.current = r.s; setPart(p => (Math.abs(p - r.part) < 0.04 ? p : r.part));
    const a = r.act ? IN_VIDEOS[r.act] : null; if (a) { buzz(); tell(did(a)); act.current(a); }
  };
  if (!signs.length) return null;
  const pill = { minHeight: 44, borderRadius: R.pill, paddingHorizontal: S.md, flexDirection: 'row', alignItems: 'center', gap: 6, backgroundColor: 'rgba(0,0,0,0.55)' } as const, ink = { color: '#fff', fontWeight: '700', fontSize: vfs(13), flexShrink: 1 } as const;
  return <View pointerEvents="box-none" style={{ position: 'absolute', top, left: 16, right: 90, flexDirection: 'row', alignItems: 'center', gap: S.sm }}>
    {on ? <View style={{ width: SIDE, height: SIDE }}><Eye look="hand" onSeen={seen} label={$t(K + 'you', 'You, seen by the camera')} style={{ position: 'absolute', left: 4, top: 4, width: SIDE - 8, height: SIDE - 8, borderRadius: SIDE, overflow: 'hidden' }} />
      <Pressable accessibilityRole="button" accessibilityLabel={$t(K + 'stop', 'Hand signs are on and the camera looks. Tap to stop.')} onPress={() => { setOn(false); setSays(''); }} style={{ position: 'absolute', left: 0, top: 0, width: SIDE, height: SIDE }}>
        <Svg width={SIDE} height={SIDE}><Circle cx={36} cy={36} r={33} stroke={ready ? '#fff' : 'rgba(255,255,255,0.4)'} strokeWidth={3} fill="none" />{part > 0 ? <Circle cx={36} cy={36} r={33} stroke={C.violet} strokeWidth={5} fill="none" strokeLinecap="round" strokeDasharray={`${RING * part} ${RING}`} transform="rotate(-90 36 36)" /> : null}</Svg>
        <View style={{ position: 'absolute', right: -2, bottom: -2, width: 26, height: 26, borderRadius: 13, backgroundColor: 'rgba(0,0,0,0.75)', alignItems: 'center', justifyContent: 'center' }}><Icon name="close" size={14} color="#fff" /></View></Pressable></View>
      : <Pressable accessibilityRole="button" accessibilityLabel={$t(K + 'begin', 'Hand signs: move the videos without touching')} onPress={open} style={pill}><Icon name="wave" size={16} color="#fff" /><Text style={ink}>{$t(K + 'name', 'Hand signs')}</Text></Pressable>}
    {says ? <View pointerEvents="none" style={[pill, { flexShrink: 1 }]}><Text accessibilityLiveRegion="polite" style={ink}>{says}</Text></View> : null}
    <MoModal visible={ask} transparent low animationType="fade" onRequestClose={() => setAsk(false)}><Pressable accessibilityLabel={$t(K + 'close', 'Close')} onPress={() => setAsk(false)} style={{ flex: 1, backgroundColor: 'rgba(0,0,0,0.4)' }} />
      <View style={{ backgroundColor: C.surface, borderTopLeftRadius: 22, borderTopRightRadius: 22, padding: S.lg, gap: S.md }}><Text style={T.h2}>{$t(K + 'title', 'Move videos with your hand')}</Text>
        {signs.map(s => <View key={s} style={{ flexDirection: 'row', gap: S.sm, alignItems: 'center' }}><Icon name={IN_VIDEOS[s] === 'like' ? 'heart' : IN_VIDEOS[s] === 'pause' ? 'pause' : 'motion'} size={18} color={C.violet} /><Text style={[T.body, { flex: 1 }]}>{signWord(s)}</Text></View>)}
        <Text style={T.small}>{$t(K + 'private', 'Put the phone down and sit in front of it. The camera looks for your hand only while the round picture of you is there. The picture stays on this phone.')}</Text>
        {size === 0 ? <Text style={T.body}>{$t(K + 'not_here', 'This is not ready yet. Please look again later.')}</Text> : size === -1 ? <Text style={T.body}>{whyWord('offline')}</Text> : <Text style={T.small}>{size === null ? $t(K + 'looks', 'One moment…') : $t(K + 'once', 'The first time it loads {n} MB. After that it is on your phone.').replace('{n}', num(size / 1_000_000))}</Text>}
        <Btn title={$t(K + 'start', 'Start the camera')} disabled={!size || size < 0} onPress={start} /></View></MoModal></View>;
}
