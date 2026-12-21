// Hold a post and drop it on a friend (CALLS_15DEC #25, features.dragShare, OFF). The list of chats under it stays: every chat can also be tapped.
import { vfs, vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import React, { useContext, useRef, useState } from 'react';
import { PanResponder, Pressable, Text, View } from 'react-native';
import { ScrollHostCtx } from '../components/ScrollHost';
import { dropRow, overSpot, type Spot } from '../lib/dragShare';
import { buzz } from '../lib/comfort';
import { CC } from './theme';
import { CAvatar, ct } from './ui';
import type { Conv } from './useChat';

export function DragShare({ convs, title, busy, onDrop }: { convs: Conv[]; title: string; busy: boolean; onDrop: (c: Conv) => void }) {
  const row = dropRow(convs); const host = useContext(ScrollHostCtx); const refs = useRef<Record<string, React.ComponentRef<typeof View> | null>>({}); const spots = useRef<Spot[]>([]);
  const held = useRef(false); const overNow = useRef<string | null>(null); const [at, setAt] = useState<{ x: number; y: number } | null>(null); const [over, setOver] = useState<string | null>(null);
  const live = useRef({ row, busy, onDrop }); live.current = { row, busy, onDrop };
  const grab = () => { if (live.current.busy) return; held.current = true; overNow.current = null; host?.hold?.(true); buzz(); setAt({ x: 0, y: 0 }); spots.current = [];
    live.current.row.forEach(c => refs.current[c.id]?.measureInWindow((x, y, w, h) => { spots.current.push({ id: c.id, x, y, w, h }); })); };
  const drop = () => { held.current = false; overNow.current = null; host?.hold?.(false); setAt(null); setOver(null); };
  const pan = useRef(PanResponder.create({
    onStartShouldSetPanResponder: () => false, onMoveShouldSetPanResponder: () => held.current, onMoveShouldSetPanResponderCapture: () => held.current, onPanResponderTerminationRequest: () => false,
    onPanResponderMove: (_e, g) => { setAt({ x: g.dx, y: g.dy }); const o = overSpot(spots.current, g.moveX, g.moveY); if (o !== overNow.current) { overNow.current = o; setOver(o); if (o) buzz(); } },
    onPanResponderRelease: () => { const c = live.current.row.find(x => x.id === overNow.current); drop(); if (c) live.current.onDrop(c); },
    onPanResponderTerminate: drop,
  })).current;
  if (!row.length) return null;
  const name = row.find(c => c.id === over)?.title;
  return <View style={{ marginVertical: 12, zIndex: 5 }}>
    <View style={{ flexDirection: 'row', gap: 6 }}>{row.map(c => <View key={c.id} ref={r => { refs.current[c.id] = r; }} collapsable={false}
      style={{ flex: 1, maxWidth: 110, alignItems: 'center', paddingVertical: vsp(8), borderRadius: 16, borderWidth: 2, borderColor: over === c.id ? CC.teal : 'transparent', backgroundColor: over === c.id ? CC.tealSoft : 'transparent' }}>
      <CAvatar name={c.title} h={c.members[0]?.hue ?? 190} uri={c.group ? undefined : (c.members[0] as any)?.avatar} size={46} /><Text numberOfLines={1} style={{ color: CC.ink, fontSize: vfs(12), fontWeight: '700', marginTop: 4 }}>{c.title}</Text></View>)}</View>
    <Text accessibilityLiveRegion="polite" style={[ct.small, { textAlign: 'center', marginVertical: 8 }]}>{name ? $t('app.chat.DragShare.let_go', 'Let go to send to {name}').replace('{name}', name) : $t('app.chat.DragShare.hint', 'Hold the post, then drop it on a friend')}</Text>
    <View {...pan.panHandlers} style={{ alignSelf: 'center', width: '62%', transform: at ? [{ translateX: at.x }, { translateY: at.y }, { scale: 0.92 }] : [], opacity: busy ? 0.5 : 1 }}>
      <Pressable accessibilityRole="button" onLongPress={grab} delayLongPress={220} onPressOut={() => { if (held.current && !at?.x && !at?.y) drop(); }} accessibilityLabel={title} accessibilityHint={$t('app.chat.DragShare.list_hint', 'Or pick a chat from the list below')}
        style={{ minHeight: 96, borderRadius: 20, padding: vsp(16), justifyContent: 'center', backgroundColor: CC.surface, borderWidth: 1, borderColor: at ? CC.teal : CC.line }}>
        <Text numberOfLines={4} style={{ color: CC.ink, fontSize: vfs(15), fontWeight: '700', textAlign: 'center' }}>{title}</Text></Pressable></View>
  </View>;
}
