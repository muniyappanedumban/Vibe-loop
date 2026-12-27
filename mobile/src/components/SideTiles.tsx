// Round D home (owner approved 19 Dec, features.homeSides, OFF): under the greeting, a rail of big picture tiles, one per side
// (Hush, Shop, Lift, Ads Manager), each on its own colour with the Sun ring. A tile shows only while its side is switched on.
import { vfs, vsp } from '../theme/tokens';
import React from 'react';
import { ScrollView, Pressable, Text, View, StyleSheet } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { BrandRing } from './BrandMark';
import { SIDES, sidesOpen } from './ModuleSheet';
import { switchModule } from './ModuleSwitch';
import { useConfig, useSwitch, t as $t } from '../lib/config';
import { liveSheet } from '../theme/liveSheet';
import { S } from '../theme/tokens';

export function SideTiles({ navigation }: { navigation: any }) {
  const on = useSwitch('homeSides'); const feats = useConfig(x => (x.cfg.features ?? {}) as Record<string, unknown>);
  if (!on) return null;
  const list = sidesOpen(feats).filter(s => s.key !== 'social');
  return <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={st.row}>
    {list.map(s => <Pressable key={s.key} accessibilityRole="button" accessibilityLabel={['', '_line'].map(x => $t(`app.splash.${s.key === 'chat' ? 'hush' : s.key}${x}`, x ? s.line : s.name)).join('. ')} onPress={() => (s.key === 'chat' ? switchModule(navigation, 'chat') : s.route ? navigation.navigate(s.route) : null)}>
      <LinearGradient colors={s.c} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={st.tile}>
        <View style={st.blob} /><BrandRing size={28} />
        <Text style={st.name}>{$t(`app.splash.${s.key === 'chat' ? 'hush' : s.key}`, s.name)}</Text>
        <Text style={st.line} numberOfLines={2}>{$t(`app.splash.${s.key === 'chat' ? 'hush' : s.key}_line`, s.line)}</Text>
      </LinearGradient></Pressable>)}
  </ScrollView>;
}
const st = liveSheet(() => StyleSheet.create({
  row: { gap: S.md, paddingVertical: S.sm, paddingRight: S.lg },
  tile: { width: 150, height: 176, borderRadius: 22, padding: vsp(14), justifyContent: 'flex-end', overflow: 'hidden' },
  blob: { position: 'absolute', width: 90, height: 90, borderRadius: 45, right: -18, top: -18, backgroundColor: 'rgba(255,255,255,0.18)' },
  name: { color: '#fff', fontSize: vfs(20), fontWeight: '900', marginTop: 8, letterSpacing: -0.3 },
  line: { color: '#fff', opacity: 0.88, fontSize: vfs(12), marginTop: 2 },
}));
