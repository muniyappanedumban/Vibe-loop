// The row of friend rings over the chat list (features.friendRings, OFF). Rules: ringRules.ts.
import React from 'react';
import { Pressable, ScrollView, Text, View } from 'react-native';
import Svg, { Circle, Path } from 'react-native-svg';
import { t as $t, useSwitch } from '../lib/config';
import { S, vfs } from '../theme/tokens';
import { rings, type Halves } from './ringRules';
import { CC } from './theme';
import { CAvatar, ct } from './ui';
import { useChat, type Conv } from './useChat';

const K = 'app.chat.FriendRings.', SIZE = 72;
const words = (h: Halves) => (h.me && h.them ? $t(K + 'closed', 'Ring closed') : h.them ? $t(K + 'yours', 'Your turn') : h.me ? $t(K + 'theirs', 'Their turn') : $t(K + 'close', 'Close the ring'));
function Ring({ h }: { h: Halves }) {
  const m = SIZE / 2, r = m - 3, all = h.me && h.them, half = (right: boolean) => `M${m} ${m - r}A${r} ${r} 0 0 ${right ? 1 : 0} ${m} ${m + r}`;
  return <Svg width={SIZE} height={SIZE} style={{ position: 'absolute' }} pointerEvents="none"><Circle cx={m} cy={m} r={r} fill="none" stroke={CC.line} strokeWidth={4} />
    {all ? <Circle cx={m} cy={m} r={r} fill="none" stroke="#2F6BFF" strokeWidth={4} /> : <>{h.me ? <Path d={half(false)} fill="none" stroke="#2F6BFF" strokeWidth={4} /> : null}{h.them ? <Path d={half(true)} fill="none" stroke="#FFB21E" strokeWidth={4} /> : null}</>}</Svg>;
}
/** `list`: the chats that are on the screen anyway. */
export function FriendRings({ list, onOpen }: { list: Conv[]; onOpen: (c: Conv) => void }) {
  const on = useSwitch('friendRings'), friends = useChat(s => s.friends); const rows = on ? rings(list, friends, Date.now()) : []; if (!rows.length) return null;
  return <View style={{ marginBottom: S.md }}><ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.md, paddingTop: S.xs }}>
    {rows.map(({ c, h }) => { const p = c.members[0]!, n = c.unread; return <Pressable key={c.id} onPress={() => onOpen(c)} accessibilityRole="button" accessibilityLabel={`${c.title}. ${words(h)}${n ? `. ${$t('app.components.OwnLook.n_new', '{n} new').replace('{n}', String(n))}` : ''}`} style={{ width: 84, alignItems: 'center' }}>
      <View style={{ width: SIZE, height: SIZE, alignItems: 'center', justifyContent: 'center' }}><Ring h={h} /><CAvatar name={c.title} h={p.hue} size={58} uri={p.avatar} />
        {n ? <View style={{ position: 'absolute', top: 0, right: 0, minWidth: 22, height: 22, borderRadius: 11, paddingHorizontal: 5, alignItems: 'center', justifyContent: 'center', backgroundColor: '#FFB21E' }}><Text maxFontSizeMultiplier={1.2} style={{ color: '#0B1022', fontSize: vfs(12), fontWeight: '800' }}>{n > 99 ? '99+' : n}</Text></View> : null}</View>
      <Text style={[ct.small, { color: CC.ink, fontWeight: '700', marginTop: S.xs }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{c.title.split(' ')[0]}</Text>
      <Text style={[ct.small, { fontSize: vfs(11), textAlign: 'center' }]} numberOfLines={2}>{words(h)}</Text></Pressable>; })}</ScrollView>
    <Text style={[ct.small, { fontSize: vfs(11), marginTop: S.xs }]}>{$t(K + 'about', 'A ring closes when you both write on the same day. A new one starts every morning.')}</Text></View>;
}
