// Long press on a message: one tidy list beside it (owner 27 Dec 2026; features.chatMenuList, OFF). It has no actions of its own: it takes the chips of the room's menu
// (their key, icon, words and press) and draws them as rows in the owner's order, so every rule about what a message may do stays in one place (screens/Chats.tsx).
import React, { useEffect, useState } from 'react';
import { BackHandler, Platform, Pressable, ScrollView, StyleSheet, Text, useWindowDimensions, View } from 'react-native';
import { t as $t } from '../lib/config';
import { menuParts, menuPlace } from '../lib/msgMenu';
import { isRtl } from '../lib/rtl';
import { S, vfs } from '../theme/tokens';
import { ChatIcon, type ChatIconName } from './ChatIcon';
import { CC } from './theme';

type Item = { key: string; icon: ChatIconName; label: string; onPress: () => void };
/** The chips in the room's own fragments, one after the other. */
const itemsOf = (kids: React.ReactNode): Item[] => { const out: Item[] = [];
  React.Children.forEach(kids, (k: any) => { if (!React.isValidElement(k)) return; const p = k.props as any; if (k.type === React.Fragment) out.push(...itemsOf(p.children)); else if (p.label && p.onPress) out.push({ key: String(k.key ?? p.label), icon: p.icon ?? 'more', label: p.label, onPress: p.onPress }); });
  return out; };
const NAMES = (): Record<string, string> => ({ info: $t('app.chat.MsgMenu.info', 'Message info') });

export function MsgMenu({ children, emoji, note, onReact, onClose, mine, at, inset }: { children: React.ReactNode; emoji: React.ReactNode; note?: React.ReactNode; onReact?: () => void; onClose: () => void; mine: boolean;
  /** where the message is in this view */ at: { top: number; h: number } | null; inset: { top: number; bottom: number } }) {
  const [page, setPage] = useState<'main' | 'rest' | 'remove'>('main'); const [box, setBox] = useState(0); const [bodyH, setBodyH] = useState(0); const [headH, setHeadH] = useState(0); const [footH, setFootH] = useState(0); const wide = Math.min(300, useWindowDimensions().width - 24);
  useEffect(() => { const b = BackHandler.addEventListener('hardwareBackPress', () => { onClose(); return true; }); const d: any = Platform.OS === 'web' ? (globalThis as any).document : null;
    const esc = (e: any) => { if (e.key === 'Escape') { e.stopPropagation(); onClose(); } }; d?.addEventListener('keydown', esc, true); return () => { b.remove(); d?.removeEventListener('keydown', esc, true); }; });
  const items = itemsOf(children); if (onReact) items.push({ key: 'react', icon: 'heart', label: $t('app.chat.MsgMenu.react', 'React'), onPress: onReact });
  const by = Object.fromEntries(items.map(i => [i.key, i])), { main, remove, rest } = menuParts(items.map(i => i.key)), names = NAMES();
  const more = by.more;      // the simple version keeps the rarer ones back until More is pressed
  const row = (k: string, o: { label?: string; icon?: ChatIconName; on?: () => void; red?: boolean } = {}) => { const label = o.label ?? names[k] ?? by[k].label, ink = o.red ? CC.coral : CC.ink;
    return <Pressable key={k} onPress={o.on ?? by[k].onPress} accessibilityRole="button" accessibilityLabel={label} style={({ pressed }) => ({ minHeight: 46, flexDirection: 'row', alignItems: 'center', gap: 14, paddingHorizontal: 16, paddingVertical: 6, backgroundColor: pressed ? CC.tealSoft : 'transparent' })}>
      <ChatIcon name={o.icon ?? (k === 'copy' ? 'copy' : by[k].icon)} size={20} color={ink} /><Text numberOfLines={1} maxFontSizeMultiplier={1.6} adjustsFontSizeToFit minimumFontScale={0.75} style={{ flex: 1, color: ink, fontSize: vfs(15), fontWeight: '600' }}>{label}</Text></Pressable>; };
  const line = <View style={{ height: 1, backgroundColor: CC.line, marginVertical: 4 }} />;
  const back = row('back', { label: $t('app.chat.MsgMenu.back', 'Back'), icon: 'back', on: () => setPage('main') });
  const del = remove.length > 1 ? row('remove', { label: $t('app.chat.MsgMenu.delete', 'Delete'), icon: 'trash', red: true, on: () => setPage('remove') }) : remove.length ? row(remove[0], { icon: 'trash', red: true, label: remove[0] === 'delete' ? $t('app.chat.MsgMenu.delete', 'Delete') : undefined }) : null;
  const want = headH + bodyH + footH + 2, place = menuPlace(at, { top: inset.top, bottom: box - inset.bottom }, want), ready = box > 0 && bodyH > 0 && headH > 0;
  const end = mine !== (Platform.OS === 'web' && isRtl());      // a phone swaps right and left by itself
  return (
    <View style={[StyleSheet.absoluteFill, { zIndex: 60, elevation: 12 }]} accessibilityViewIsModal onLayout={e => setBox(e.nativeEvent.layout.height)}>
      <Pressable style={[StyleSheet.absoluteFill, { backgroundColor: 'rgba(0,0,0,.18)' }]} onPress={onClose} accessibilityRole="button" accessibilityLabel={$t('app.chat.screens.Chats.close', 'Close')} />
      <View style={[{ position: 'absolute', width: wide, top: ready ? place.top : 0, maxHeight: ready ? place.max : undefined, opacity: ready ? 1 : 0, backgroundColor: CC.surface, borderRadius: 20, borderWidth: 1, borderColor: CC.line, overflow: 'hidden' }, end ? { right: 12 } : { left: 12 }]}>
        <View onLayout={e => setHeadH(e.nativeEvent.layout.height)} style={{ paddingHorizontal: S.md, paddingTop: 10, borderBottomWidth: 1, borderBottomColor: CC.line }}>{note}{emoji}</View>
        <ScrollView style={{ flexShrink: 1 }} keyboardShouldPersistTaps="handled"><View style={{ paddingVertical: 4 }} onLayout={e => setBodyH(e.nativeEvent.layout.height)}>
          {page === 'main' ? <>{main.map(k => row(k))}{rest.length || more ? row('rest', { label: $t('app.chat.screens.Chats.more', 'More'), icon: 'more', on: () => { more?.onPress(); setPage('rest'); } }) : null}</>
            : page === 'rest' ? <>{back}{line}{rest.map(k => row(k))}</> : <>{back}{line}{remove.map(k => row(k, { icon: 'trash', red: true }))}</>}
        </View></ScrollView>
        {/* always in sight, also when the rows above scroll */}
        <View onLayout={e => setFootH(e.nativeEvent.layout.height)}>{page === 'main' && del ? <View style={{ borderTopWidth: 1, borderTopColor: CC.line, paddingVertical: 4 }}>{del}</View> : null}</View>
      </View>
    </View>
  );
}
