// Gentle, non-blocking wellbeing nudge (take a break / daily limit reached). Dismissable; never stops what you're doing.
import { t as $t } from '../lib/config';
import { linkInk } from '../lib/linkInk';
import { vsp } from '../theme/tokens';
import React from 'react';
import { View, Text, Pressable } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useWellbeingNudge } from '../lib/wellbeingNudge';
import { quiet, useRoute } from '../lib/guard';
import { RestEyes } from '../handy/live/Day';
import { C, T } from '../theme/tokens';
export function WellbeingNudge() {
  const text = useWellbeingNudge(s => s.text); const eyes = useWellbeingNudge(s => s.eyes); const clear = useWellbeingNudge(s => s.clear); const ins = useSafeAreaInsets(); useRoute(s => s.name);   // a new screen asks quiet() again
  if (eyes && !text && !quiet()) return <View pointerEvents="box-none" style={{ position: 'absolute', left: 12, right: 12, top: ins.top + 8 }}><RestEyes onDone={clear} /></View>;
  if (!text || quiet()) return null;   // never over a call, sign-in or a payment; it waits
  return <View pointerEvents="box-none" style={{ position: 'absolute', left: 12, right: 12, top: ins.top + 8 }}>
    <View accessibilityRole="alert" style={{ backgroundColor: C.surface, borderRadius: 16, padding: vsp(14), flexDirection: 'row', alignItems: 'center', gap: 10, elevation: 6, shadowColor: '#000', shadowOpacity: 0.15, shadowRadius: 8, shadowOffset: { width: 0, height: 2 } }}>
      <Text style={[T.body, { flex: 1 }]}>{text}</Text>
      <Pressable onPress={clear} accessibilityRole="button" accessibilityLabel={$t("app.components.WellbeingNudge.dismiss", "Dismiss")} style={{ minHeight: 44, minWidth: 44, alignItems: 'center', justifyContent: 'center' }}><Text style={{ color: linkInk(), fontWeight: '700' }}>{$t("app.components.WellbeingNudge.ok", "OK")}</Text></Pressable>
    </View>
  </View>;
}
