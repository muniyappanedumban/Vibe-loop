// R190 Skyline filter pills (Activity, lists): the chosen pill on the brand gradient, the others on the quiet fill. Only while
// useSkyline() returns tokens (features.skyline ON); otherwise each screen keeps its own chips.
// At least 44 x 44 to touch, so a short pill such as "All" is not a 39-wide target (owner phone check, 26 Dec).
import { vfs, vsp } from '../theme/tokens';
import React from 'react';
import { Pressable, ScrollView, Text, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import type { useSkyline } from '../theme/skylineHooks';
import { mainOf } from '../theme/skyline';

type Sky = NonNullable<ReturnType<typeof useSkyline>>;

export function SkylinePills({ sky, options, value, onChange, wrap }: { /** every pill on the page, on more lines if need be (default: one line that scrolls sideways) */ wrap?: boolean; sky: Sky; options: { key: string; label: string }[]; value: string; onChange: (k: string) => void }) {
  const c = sky.c;
  const pills = options.map(o => {
    const on = o.key === value;
    const label = <Text style={{ fontSize: vfs(12), fontWeight: on ? '700' : '600', color: on ? mainOf(c).ink : c.ink }}>{o.label}</Text>;
    return <Pressable key={o.key} onPress={() => onChange(o.key)} accessibilityRole="button" accessibilityState={{ selected: on }} accessibilityLabel={o.label}
      hitSlop={4} style={{ borderRadius: 99, overflow: 'hidden', flexShrink: 0, minHeight: 44, minWidth: 44, backgroundColor: c.surface2 }}>
      <LinearGradient colors={(on ? mainOf(c).grad : [c.surface2, c.surface2]) as unknown as [string, string]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={{ minHeight: 44, justifyContent: 'center', alignItems: 'center', paddingVertical: vsp(7), paddingHorizontal: vsp(13) }}>{label}</LinearGradient>
    </Pressable>;
  });
  if (wrap) return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 7, paddingBottom: vsp(12) }}>{pills}</View>;
  return (
    <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ flexGrow: 0, flexShrink: 0 }} contentContainerStyle={{ gap: 7, paddingBottom: vsp(12), alignItems: 'center' }}>
      {pills}
    </ScrollView>
  );
}
