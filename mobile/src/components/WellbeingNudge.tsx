// Gentle, non-blocking wellbeing nudge (take a break / daily limit reached). Dismissable; never stops what you're doing.
import { vsp } from '../theme/tokens';
import React from 'react';
import { View, Text, Pressable } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useWellbeingNudge } from '../lib/wellbeingNudge';
import { quiet, useRoute } from '../lib/guard';
import { C, T } from '../theme/tokens';
export function WellbeingNudge() {
  const text = useWellbeingNudge(s => s.text); const clear = useWellbeingNudge(s => s.clear); const ins = useSafeAreaInsets(); useRoute(s => s.name);   // a new screen asks quiet() again
  if (!text || quiet()) return null;   // never over a call, sign-in or a payment; it waits
  return <View pointerEvents="box-none" style={{ position: 'absolute', left: 12, right: 12, top: ins.top + 8 }}>
    <View accessibilityRole="alert" style={{ backgroundColor: C.surface, borderRadius: 16, padding: vsp(14), flexDirection: 'row', alignItems: 'center', gap: 10, elevation: 6, shadowColor: '#000', shadowOpacity: 0.15, shadowRadius: 8, shadowOffset: { width: 0, height: 2 } }}>
      <Text style={[T.body, { flex: 1 }]}>{text}</Text>
      <Pressable onPress={clear} accessibilityRole="button" accessibilityLabel="Dismiss" style={{ minHeight: 44, minWidth: 44, alignItems: 'center', justifyContent: 'center' }}><Text style={{ color: C.violet, fontWeight: '700' }}>OK</Text></Pressable>
    </View>
  </View>;
}
