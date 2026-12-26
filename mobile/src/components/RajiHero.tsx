// RAJI in the approved C look (owner 19 Dec): a gradient header with the breathing orb, and three questions to start with.
// Only a look: a tap sends the question through the chat RAJI already has; nothing is counted or sent by this part.
import { vfs, vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import React from 'react';
import { Pressable, Text, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { t as $t, useFeature } from '../lib/config';
import { C } from '../theme/tokens';
import { Fx, useMotion } from '../lib/motion';

const HERO = ['#241a8a', '#6a4dff', '#ff6a4d'] as const;
const ASK = [['#2f6bff', '#6a4dff'], ['#6a4dff', '#ff6a4d'], ['#ff6a4d', '#ffb21e']] as const;

/** The orb breathes slowly while the admin motion switch and the phone's reduce-motion allow it (both.raji_orb_breath). */
export function RajiOrb({ size = 86 }: { size?: number }) {
  const mo = useMotion('both.raji_orb_breath');
  return <Fx on={mo} kind="float" loop><View style={{ width: size, height: size, borderRadius: size / 2, overflow: 'hidden', borderWidth: size / 10, borderColor: '#ffffff2a' }}>
    <LinearGradient colors={['#ffffff', '#b7a8ff', '#6a4dff', '#2f6bff']} locations={[0, 0.3, 0.65, 1]} start={{ x: 0.2, y: 0.1 }} end={{ x: 0.9, y: 1 }} style={{ flex: 1 }} /></View></Fx>;
}

export function RajiHero({ title, sub, onAsk }: { title: string; sub: string; onAsk: (q: string) => void }) {
  const asks = [$t('app.raji.c.ask1', 'Plan my Saturday'), $t('app.raji.c.ask2', 'Reply to my messages'), $t('app.raji.c.ask3', 'Find coffee near me')];
  if (useFeature('lookCompact')) return <View style={{ marginBottom: vsp(8) }}>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: vsp(12), padding: vsp(12), borderRadius: 20, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line }}>
      <RajiOrb size={48} /><View style={{ flex: 1 }}><Text accessibilityRole="header" style={{ color: C.ink, fontSize: vfs(17), fontWeight: '800' }}>{title}</Text><Text style={{ color: C.inkSoft, fontSize: vfs(13), marginTop: 2 }}>{sub}</Text></View></View>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: vsp(8), marginTop: vsp(8) }}>{asks.map(q => <Pressable hitSlop={{ top: 4, bottom: 4, left: 4, right: 4 }} key={q} accessibilityRole="button" onPress={() => onAsk(q)}
      style={{ height: 36, paddingHorizontal: vsp(14), borderRadius: 18, justifyContent: 'center', backgroundColor: C.surface, borderWidth: 1, borderColor: C.line }}><Text style={{ color: linkInk(), fontSize: vfs(13), fontWeight: '700' }}>{q}</Text></Pressable>)}</View>
  </View>;
  return <View style={{ marginBottom: 10 }}>
    <LinearGradient colors={HERO as any} locations={[0, 0.6, 1]} start={{ x: 0, y: 1 }} end={{ x: 1, y: 0 }} style={{ borderRadius: 30, padding: vsp(14), flexDirection: 'row', alignItems: 'center', gap: 12 }}>
      <RajiOrb /><View style={{ flex: 1 }}><Text accessibilityRole="header" style={{ color: '#fff', fontSize: vfs(18), fontWeight: '800' }}>{title}</Text><Text style={{ color: '#fff', opacity: 0.85, marginTop: 2 }}>{sub}</Text></View>
    </LinearGradient>
    <View style={{ flexDirection: 'row', gap: 10, marginTop: 12 }}>{asks.map((q, i) => <Pressable key={q} style={{ flex: 1 }} accessibilityRole="button" onPress={() => onAsk(q)}>
      <LinearGradient colors={ASK[i] as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={{ height: 80, borderRadius: 22, padding: vsp(12), justifyContent: 'flex-end' }}><Text style={{ color: '#fff', fontWeight: '800' }} numberOfLines={3}>{q}</Text></LinearGradient></Pressable>)}</View>
  </View>;
}
