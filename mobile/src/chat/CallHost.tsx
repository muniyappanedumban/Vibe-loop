// Where a 1:1 call lives when it can be made small or a second person can be answered (callMini, callWaiting; both OFF): above all pages, so going to a chat,
// changing tabs or pressing Back never ends it. With both switches off nothing is here and calls are the ordinary page they were.
import { topEdge } from '../lib/topEdge';
import { vfs, vsp } from '../theme/tokens';
import { liveSheet } from '../theme/liveSheet';
import React, { useEffect } from 'react';
import { BackHandler, StyleSheet, Text, View, Pressable } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { t as $t } from '../lib/config';
import { rtSend } from '../lib/realtime';
import { onLeave } from '../lib/accountScope';
import { partOn, usePart } from '../lib/callParts';
import { closed, enders, NONE, secondIn, secondOver, setLines, swapped, useLines } from '../lib/callLines';
import { HostedCall } from './screens/Parity';
import { GroupRoom } from './screens/GroupCall';
import { QuickWords } from './CallParts';
import { CAvatar } from './ui';

onLeave(() => setLines(() => NONE));      // another account: a call never follows
const small = () => setLines(s => ({ ...s, mini: true })), full = () => setLines(s => ({ ...s, mini: false }));

export function CallHost({ nav }: { nav: any }) {
  const { lines, mini: asked, second } = useLines(); const miniOn = usePart('callMini'); const mini = asked && miniOn; const front = lines[lines.length - 1]?.key;
  const cover = !!front && !mini;
  useEffect(() => { if (!cover) return; const b = BackHandler.addEventListener('hardwareBackPress', () => { if (partOn('callMini')) small(); return true; }); return () => b.remove(); }, [cover]);
  const page = (key: string) => ({ canGoBack: () => true, goBack: () => setLines(s => closed(s, key)), replace: (r: string, p: any) => setLines(s => swapped(s, key, r === 'GroupCall' ? { ...p, group: true } : p)),
    navigate: (r: string, p?: any) => { if (partOn('callMini')) small(); if (nav.isReady()) nav.navigate(r, p); } });
  const room = (l: (typeof lines)[number], up: boolean): any => ({ navigation: page(l.key), route: { params: l.params }, line: l.key, mini: up && mini, front: up, onMini: miniOn ? small : undefined, onFull: full });
  if (!lines.length && !second) return null;
  return <View pointerEvents="box-none" style={StyleSheet.absoluteFill}>
    {cover ? <StatusBar style="light" /> : null}
    {lines.map(l => { const up = l.key === front; return (
      <View key={l.key} pointerEvents={up ? (mini ? 'box-none' : 'auto') : 'none'} accessibilityViewIsModal={up && !mini} style={[StyleSheet.absoluteFill, !up && { display: 'none' }]}>
        {l.params.group ? <GroupRoom {...room(l, up)} /> : <HostedCall {...room(l, up)} />}</View>); })}
    {second ? <Second key={second.callId} ev={second} running={front} more={lines.length > 1} group={!!lines[lines.length - 1]?.params.group} /> : null}
  </View>;
}

/** Screen 28. Two calls at most: with one on hold already the next caller can be declined or written to. A group call can't be put on hold. */
function Second({ ev, running, more, group }: { ev: any; running?: string; more: boolean; group: boolean }) {
  const [say, setSay] = React.useState(false); const no = () => { rtSend({ type: 'call.reject', callId: ev.callId }); setLines(s => secondOver(s, ev.callId)); };
  useEffect(() => { const t = setTimeout(() => setLines(s => secondOver(s, ev.callId)), 62_000); return () => clearTimeout(t); }, []);
  const swap = () => { const end = running && enders.get(running); setLines(secondIn); if (end) end(); };
  const name = ev.from?.name ?? $t('app.chat.CallHost.someone', 'Someone');
  const b = (title: string, onPress: () => void, kind: 'main' | 'soft' | 'red' = 'soft') => <Pressable accessibilityRole="button" onPress={onPress} style={[st.b, { backgroundColor: kind === 'main' ? '#fff' : kind === 'red' ? '#D91F3A' : 'rgba(255,255,255,.2)' }]}><Text style={{ color: kind === 'main' ? '#122A83' : '#fff', fontWeight: '800', textAlign: 'center' }}>{title}</Text></Pressable>;
  return <View accessibilityLiveRegion="assertive" style={st.card}>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}><CAvatar name={name} h={ev.from?.hue ?? 190} size={42} />
      <View style={{ flex: 1 }}><Text style={{ color: '#fff', fontWeight: '800', fontSize: vfs(16) }}>{`${name} ${$t('app.chat.CallHost.is_calling', 'is calling')}`}</Text><Text style={{ color: 'rgba(255,255,255,.85)' }}>{ev.media === 'video' ? $t('app.chat.CallHost.video', 'Video call') : $t('app.chat.CallHost.voice', 'Voice call')}</Text></View></View>
    {say ? <QuickWords who={ev.from} words={[$t('app.chat.CallHost.q_back', 'I am on a call, I will call you back'), $t('app.chat.CallHost.q_text', 'I am on a call, please send a message')]} onDone={no} />
      : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
        {running && !more ? <>{group ? null : b($t('app.chat.CallHost.hold', 'Hold and answer'), () => setLines(secondIn), 'main')}{b($t('app.chat.CallHost.end', 'End and answer'), swap)}</> : null}
        {b($t('app.chat.CallHost.decline', 'Decline'), no, 'red')}{b($t('app.chat.CallHost.message', 'Message'), () => setSay(true))}</View>}
  </View>;
}
const st = liveSheet(() => StyleSheet.create({
  card: { position: 'absolute', top: topEdge(56), left: 12, right: 12, zIndex: 9, gap: 12, padding: vsp(14), borderRadius: 24, backgroundColor: '#14276E', borderWidth: 1, borderColor: 'rgba(255,255,255,.25)', shadowColor: '#000', shadowOpacity: 0.35, shadowRadius: 18, elevation: 14 },
  b: { flexGrow: 1, flexBasis: '46%', minHeight: 48, borderRadius: 16, alignItems: 'center', justifyContent: 'center', paddingHorizontal: vsp(10) },
}));
