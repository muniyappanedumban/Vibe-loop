// R190 Skyline choice 1: the profile's two buttons in a row, the primary on the brand gradient and the second outlined.
// Only rendered while useSkyline() returns tokens (features.skyline ON); otherwise each screen keeps its own buttons.
import React from 'react';
import { Pressable, Text, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import type { useSkyline } from '../theme/skylineHooks';

type Sky = NonNullable<ReturnType<typeof useSkyline>>;

export function SkylineButtons({ sky, primary, onPrimary, secondary, onSecondary }: { sky: Sky; primary: string; onPrimary: () => void; secondary?: string; onSecondary?: () => void }) {
  const c = sky.c;
  return (
    <View style={{ flexDirection: 'row', gap: 8, flex: 1 }}>
      <Pressable onPress={onPrimary} accessibilityRole="button" accessibilityLabel={primary} style={{ flex: 1, height: 50, borderRadius: 25, overflow: 'hidden' }}>
        <LinearGradient colors={c.gradient as unknown as [string, string]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}>
          <Text style={{ color: c.onAccent, fontSize: 15, fontWeight: '700' }}>{primary}</Text>
        </LinearGradient>
      </Pressable>
      {secondary && onSecondary ? <Pressable onPress={onSecondary} accessibilityRole="button" accessibilityLabel={secondary}
        style={{ flex: 1, height: 50, borderRadius: 25, borderWidth: 1, borderColor: c.line, alignItems: 'center', justifyContent: 'center' }}>
        <Text style={{ color: c.ink, fontSize: 15, fontWeight: '700' }}>{secondary}</Text>
      </Pressable> : null}
    </View>
  );
}
