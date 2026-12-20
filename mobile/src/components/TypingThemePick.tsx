// Settings → Appearance: a colour for the Hush typing area (R150).
import { vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import React from 'react';
import { Pressable, Text, View } from 'react-native';
import { C, T } from '../theme/tokens';
import { useTypingOn, useTypingPick } from '../lib/typingTheme';
import { TYPING, type TypingKey } from '../lib/typingThemeRules';
export function TypingThemePick() {
  const on = useTypingOn(); const { key, set } = useTypingPick(); if (!on) return null;
  const name: Record<TypingKey, string> = { plum: $t("app.components.TypingThemePick.plum", "Plum"), sea: $t("app.components.TypingThemePick.sea", "Sea"), rose: $t("app.components.TypingThemePick.rose", "Rose"), leaf: $t("app.components.TypingThemePick.leaf", "Leaf"), sun: $t("app.components.TypingThemePick.sun", "Sun"), sand: $t("app.components.TypingThemePick.sand", "Sand") };
  const box = (sel: boolean, bg: string) => ({ minWidth: 72, minHeight: 44, paddingHorizontal: vsp(12), borderRadius: 14, borderWidth: 3, borderColor: sel ? C.violet : C.line, backgroundColor: bg, alignItems: 'center' as const, justifyContent: 'center' as const });
  return <View style={{ marginTop: 12 }}>
    <Text style={[T.small, { marginBottom: 6 }]}>{$t("app.components.TypingThemePick.title", "Hush typing area")}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
      <Pressable accessibilityRole="radio" accessibilityState={{ selected: !key }} onPress={() => set(null)} style={box(!key, C.surface)}><Text style={{ color: C.ink, fontWeight: '700' }}>{$t("app.components.TypingThemePick.standard", "Standard")}</Text></Pressable>
      {(Object.keys(TYPING) as TypingKey[]).map(k => <Pressable key={k} accessibilityRole="radio" accessibilityState={{ selected: key === k }} onPress={() => set(k)} style={box(key === k, TYPING[k][0])}><Text style={{ color: TYPING[k][1], fontWeight: '700' }}>{name[k]}</Text></Pressable>)}
    </View>
  </View>;
}
