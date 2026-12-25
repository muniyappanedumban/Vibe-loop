// The server's gentle question before a hurtful comment (lib/kindNudge). "Change it" is the main button; nothing is blocked.
import { t as $t } from '../lib/config';
import React from 'react';
import { Text, View } from 'react-native';
import { MoModal } from '../lib/motion';
import { C, S, T } from '../theme/tokens';
import { Btn } from './UI';
import { useKind } from '../lib/kindNudge';
export function KindNudge() {
  const { why, answer } = useKind(); if (!why || !answer) return null;
  return <MoModal low transparent visible animationType="fade" onRequestClose={() => answer(false)}><View style={{ flex: 1, backgroundColor: '#0006', justifyContent: 'flex-end' }}>
    <View accessibilityViewIsModal style={{ backgroundColor: C.surface, borderTopLeftRadius: 24, borderTopRightRadius: 24, padding: S.lg }}>
      <Text style={T.h3} accessibilityRole="header">{why}</Text>
      <Btn title={$t("app.components.KindNudge.change_it", "Change it")} style={{ marginTop: S.md }} onPress={() => answer(false)} /><Btn kind="ghost" title={$t("app.components.KindNudge.post_anyway", "Post anyway")} style={{ marginTop: S.sm }} onPress={() => answer(true)} /></View></View></MoModal>;
}
