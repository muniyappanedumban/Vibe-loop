// Banner shown on Glow Home while safe mode is on (CAT10K M092.A05).
import React from 'react';
import { View, Text, Pressable } from 'react-native';
import { useSafeMode, leaveSafeMode } from '../lib/safeMode';

export function SafeModeBanner() {
  const on = useSafeMode(s => s.on);
  if (!on) return null;
  return <View accessibilityRole="alert" style={{ backgroundColor: '#3B2F12', borderRadius: 14, padding: 12, marginBottom: 10, flexDirection: 'row', alignItems: 'center', gap: 10 }}>
    <Text style={{ color: '#fff', flex: 1 }}>Safe mode: the app closed unexpectedly twice, so custom themes and extras are paused.</Text>
    <Pressable onPress={leaveSafeMode} accessibilityRole="button"><Text style={{ color: '#C8F45A', fontWeight: '800' }}>Turn off</Text></Pressable>
  </View>;
}
