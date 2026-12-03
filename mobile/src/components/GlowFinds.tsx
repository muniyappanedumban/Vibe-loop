// The row of Glow finds on the Explore page (audit B/59). Nothing is shown while every switch is off.
import React from 'react';
import { ScrollView } from 'react-native';
import { S } from '../theme/tokens';
import { useConfig } from '../lib/config';
import { online } from '../lib/api';
import { findsOn } from '../lib/glowFinds';
import { Chip } from './UI';
export function GlowFinds({ navigation }: { navigation: any }) {
  const list = findsOn(useConfig(s => s.cfg.features));
  return list.length && online() ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }} style={{ marginBottom: S.md, flexGrow: 0 }}>
    {list.map(x => <Chip key={x.key} icon={x.icon} label={x.label} onPress={() => navigation.navigate(x.route, x.params)} />)}</ScrollView> : null;
}
