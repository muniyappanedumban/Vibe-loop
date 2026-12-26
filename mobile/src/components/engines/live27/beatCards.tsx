// What a beat relay and a duet line look like in a chat (features.beatRelay, features.duetLine, both OFF). Each is a few letters in the message: no file, nothing on the server, also in an encrypted chat.
import React from 'react';
import { Pressable, Text, View } from 'react-native';
import Svg, { Path } from 'react-native-svg';
import { CC } from '../../../chat/theme';
import { useChat } from '../../../chat/useChat';
import { INKS } from '../../../engines/Beat';
import { LINE_STEPS, lineToken, relayToken, type Beat } from '../../../engines/core';
import { t as $t } from '../../../lib/config';
import { openRoute } from '../../../lib/guard';
import { S, T, vfs } from '../../../theme/tokens';

const K = 'app.components.engines.live27.beatCards.';
const Open = ({ me, title, go }: { me: boolean; title: string; go: () => void }) => <Pressable accessibilityRole="button" onPress={go} style={{ minHeight: 44, justifyContent: 'center' }}><Text style={{ fontSize: vfs(14), fontWeight: '700', color: me ? '#fff' : CC.teal, textDecorationLine: 'underline' }}>{title}</Text></Pressable>;
export function RelayCard({ beat, done, me, convId }: { beat: Beat; done: number; me: boolean; convId?: string }) {
  const ink = me ? '#fff' : CC.ink, soft = me ? 'rgba(255,255,255,.28)' : CC.line, go = () => openRoute('Engines', { kind: 'beatRelay', convId, relay: relayToken(beat, done), mine: me });
  return <View style={{ width: 216, gap: S.xs }}><Text style={{ fontSize: vfs(16), fontWeight: '800', color: ink }}>{$t(K + 'relay', 'Beat relay')}</Text>
    <View importantForAccessibility="no-hide-descendants" accessibilityElementsHidden>{beat.grid.map((r, i) => <View key={i} style={{ flexDirection: 'row' }}>{r.map((x, j) => <View key={j} style={{ width: 27, height: 15, alignItems: 'center', justifyContent: 'center' }}><View style={{ width: x ? 13 : 5, height: x ? 13 : 5, borderRadius: 7, backgroundColor: x ? (me ? '#fff' : INKS[i]) : soft }} /></View>)}</View>)}</View>
    <Text style={[T.small, { color: ink }]}>{done > 3 ? $t(K + 'full', 'All four layers are there.') : $t(K + 'layers', '{n} of 4 layers').replace('{n}', String(done))}</Text>
    <Open me={me} go={go} title={done > 3 || me ? $t(K + 'listen', 'Listen to it') : $t(K + 'add', 'Add your layer')} /></View>;
}
/** The line as a drawing, 48 steps wide. Where nobody sang there is a gap. */
export function LineArt({ line, color, w = 196, h = 60 }: { line: number[]; color: string; w?: number; h?: number }) {
  const has = line.filter(v => v >= 0), lo = Math.min(...has), k = (h - 12) / Math.max(6, Math.max(...has) - lo); let d = '';
  line.forEach((v, i) => { if (v < 0) return; const x = (i + 0.5) * w / LINE_STEPS, y = h - 6 - (v - lo) * k; d += `${i && line[i - 1] >= 0 ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}${line[i + 1] === undefined || line[i + 1] < 0 ? `l.1 0` : ''}`; });
  return <Svg width={w} height={h} accessibilityElementsHidden importantForAccessibility="no-hide-descendants"><Path d={d} stroke={color} strokeWidth={5} strokeLinecap="round" strokeLinejoin="round" fill="none" /></Svg>;
}
export function LineCard({ line, me, convId }: { line: number[]; me: boolean; convId?: string }) {
  const from = useChat(s => { const c = me ? undefined : s.convs.find(x => x.id === convId); return c && !c.group ? c.title : ''; }), ink = me ? '#fff' : CC.ink;
  return <View style={{ width: 216, gap: S.xs }}><Text style={{ fontSize: vfs(16), fontWeight: '800', color: ink }}>{$t(K + 'duet', 'Duet line')}</Text><LineArt line={line} color={me ? '#fff' : '#2F6BFF'} />
    <Text style={[T.small, { color: ink }]}>{$t(K + 'only', 'Only the line of the notes, not the voice.')}</Text><Open me={me} title={me ? $t(K + 'mine', 'Try it yourself') : $t(K + 'sing', 'Sing with it')} go={() => openRoute('Engines', { kind: 'duetLine', convId, line: lineToken(line), from })} /></View>;
}
