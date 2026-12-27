// R190 Skyline choice 1: the profile's buttons. A primary on the brand gradient and an outlined one; a row of two for the profile.
// Only rendered while useSkyline() returns tokens (features.skyline ON); otherwise each screen keeps its own buttons.
import { vfs } from '../theme/tokens';
import React from 'react';
import { Pressable, Text, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import type { useSkyline } from '../theme/skylineHooks';
import { mainOf } from '../theme/skyline';

type Sky = NonNullable<ReturnType<typeof useSkyline>>;

export function SkylineButton({ sky, title, onPress, outline, disabled, flex = 1 }: { sky: Sky; title: string; onPress: () => void; outline?: boolean; disabled?: boolean; flex?: number }) {
  const c = sky.c;
  const box = { flex, minWidth: 96, minHeight: 50, height: 50, borderRadius: 25, overflow: 'hidden' as const, opacity: disabled ? 0.5 : 1 };      // a pill, never a squeezed circle (vibeloop9, 360 px)
  return outline
    ? <Pressable onPress={onPress} disabled={disabled} accessibilityRole="button" accessibilityLabel={title} accessibilityState={{ disabled: !!disabled }}
        style={[box, { borderWidth: 1, borderColor: c.line, alignItems: 'center', justifyContent: 'center' }]}>
        <Text style={{ color: c.ink, fontSize: vfs(15), fontWeight: '700' }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{title}</Text>
      </Pressable>
    : <Pressable onPress={onPress} disabled={disabled} accessibilityRole="button" accessibilityLabel={title} accessibilityState={{ disabled: !!disabled }} style={box}>
        <LinearGradient colors={mainOf(c).grad as unknown as [string, string]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}>
          <Text style={{ color: mainOf(c).ink, fontSize: vfs(15), fontWeight: '700' }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{title}</Text>
        </LinearGradient>
      </Pressable>;
}

export function SkylineButtons({ sky, primary, onPrimary, secondary, onSecondary }: { sky: Sky; primary: string; onPrimary: () => void; secondary?: string; onSecondary?: () => void }) {
  return (
    <View style={{ flexDirection: 'row', gap: 8, flexGrow: 1, flexBasis: 200 }}>
      <SkylineButton sky={sky} title={primary} onPress={onPrimary} />
      {secondary && onSecondary ? <SkylineButton sky={sky} title={secondary} onPress={onSecondary} outline /> : null}
    </View>
  );
}
