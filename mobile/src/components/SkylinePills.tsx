// R190 Skyline filter pills (Activity, lists): the chosen pill on the brand gradient, the others on the quiet fill. Only while
// useSkyline() returns tokens (features.skyline ON); otherwise each screen keeps its own chips.
import React from 'react';
import { Pressable, ScrollView, Text } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import type { useSkyline } from '../theme/skylineHooks';

type Sky = NonNullable<ReturnType<typeof useSkyline>>;

export function SkylinePills({ sky, options, value, onChange }: { sky: Sky; options: { key: string; label: string }[]; value: string; onChange: (k: string) => void }) {
  const c = sky.c;
  return (
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 7, paddingBottom: 12 }}>
      {options.map(o => {
        const on = o.key === value;
        const label = <Text style={{ fontSize: 12, fontWeight: on ? '700' : '600', color: on ? c.onAccent : c.ink }}>{o.label}</Text>;
        return <Pressable key={o.key} onPress={() => onChange(o.key)} accessibilityRole="button" accessibilityState={{ selected: on }} accessibilityLabel={o.label}
          style={{ borderRadius: 99, overflow: 'hidden' }}>
          {on ? <LinearGradient colors={c.gradient as unknown as [string, string]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={{ paddingVertical: 7, paddingHorizontal: 13 }}>{label}</LinearGradient>
            : <Text style={{ paddingVertical: 7, paddingHorizontal: 13, backgroundColor: c.surface2, borderRadius: 99, overflow: 'hidden' }}>{label}</Text>}
        </Pressable>;
      })}
    </ScrollView>
  );
}
