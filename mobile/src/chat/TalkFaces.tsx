// LoopVib names and places (features.ownNames, OFF): the big faces on top of Talks. Pinned people first, then the newest; a tap opens the talk, holding shows its menu.
import { vfs, vsp } from '../theme/tokens';
import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { t as $t } from '../lib/config';
import { picture } from '../lib/picture';
import { showUrl } from '../lib/showUrl';
import { useSkyline } from '../theme/skylineHooks';
import { Image } from 'react-native';
import { CC } from './theme';
import { ct } from './ui';
import type { Conv } from './useChat'; import { loopWorn, mainOf } from '../theme/skyline'; import { ON_SUN, SUN } from './loopRoom'; import { LoopPrint } from '../engines/LoopPrint';

export function TalkFaces({ rows, marked, onOpen, onHold, onAdd }: {  rows: Conv[]; marked: string[]; onOpen: (c: Conv) => void; onHold?: (c: Conv) => void; onAdd?: () => void }) {
  const sky = useSkyline('hush'); const loop = loopWorn() && !!sky, r = loop ? 43 : sky?.radius.tile ?? 18; const ink = sky?.c.ink ?? CC.ink;
  const cell = (key: string, name: string, label: string, body: React.ReactNode, go: () => void, hold?: () => void, n = 0) => <Pressable key={key} onPress={go} onLongPress={hold} accessibilityRole="button" accessibilityLabel={label} style={{ width: '31%', alignItems: 'center', gap: 5 }}>
    <View style={loop ? { width: 86, height: 86 } : { width: '100%', height: 74 }}><View style={{ flex: 1, borderRadius: r, overflow: 'hidden', alignItems: 'center', justifyContent: 'center', borderWidth: loop && n ? 3 : 0, borderColor: loop ? mainOf(sky!.c).fill : undefined }}>{body}</View>
      {n ? <View style={{ position: 'absolute', top: loop ? -2 : -5, right: loop ? -2 : -3, minWidth: loop ? 28 : 22, height: loop ? 28 : 22, borderRadius: loop ? 14 : 11, paddingHorizontal: vsp(6), alignItems: 'center', justifyContent: 'center', backgroundColor: loop ? SUN : sky?.c.accent ?? CC.teal }}><Text style={{ color: loop ? ON_SUN : sky?.c.onAccent ?? '#fff', fontSize: vfs(loop ? 14 : 12), fontWeight: '800' }}>{n > 99 ? '99+' : n}</Text></View> : null}</View>
    <Text numberOfLines={1} maxFontSizeMultiplier={1.3} style={[ct.small, { color: ink, fontWeight: n ? '800' : '600' }]}>{name}</Text></Pressable>;
  const fill = (hue: number, letter: string) => <LinearGradient colors={[`hsl(${hue},48%,46%)`, `hsl(${(hue + 34) % 360},46%,32%)`]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={[StyleSheet.absoluteFill, { alignItems: 'center', justifyContent: 'center' }]}><Text aria-hidden maxFontSizeMultiplier={1.2} style={{ color: '#fff', fontSize: vfs(26), fontWeight: '800' }}>{letter}</Text></LinearGradient>;
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 12, columnGap: '3.5%' as any, marginTop: 6, marginBottom: 16 }}>
    {rows.map(c => { const p = c.group ? null : c.members[0]; const n = c.unread || (marked.includes(c.id) ? 1 : 0); const uri = p?.avatar ? picture(showUrl(p.avatar) as any, 120) : null; const name = c.group ? c.title : c.title.split(' ')[0];
      return cell(c.id, name, n ? `${c.title}, ${$t('app.components.OwnLook.n_new', '{n} new').replace('{n}', String(n))}` : c.title, uri ? <Image source={{ uri }} resizeMode="cover" style={StyleSheet.absoluteFill} /> : loop && c.group ? <LoopPrint who={c.id} cols={3} rows={3} /> : fill(p?.hue ?? 265, (c.title || '?').slice(0, 1).toUpperCase()), () => onOpen(c), onHold ? () => onHold(c) : undefined, n); })}
    {onAdd ? cell('add', $t('app.components.OwnLook.add', 'Add'), $t('app.components.OwnLook.add_label', 'Write to someone new'), fill(262, '+'), onAdd) : null}
  </View>;
}
