// Giving one to five, in the LoopVib look (features.loopLook; package of 27 Dec, tool "review"): the ring fills by a fifth with every tap and starts again after five.
// Look off: the five stars the page always drew (children). A screen reader gets one control that goes up and down, not a round of taps.
import React from 'react';
import { Pressable, Text, View, useWindowDimensions } from 'react-native';
import { t as $t, useSwitch } from '../lib/config';
import { nextRate } from '../lib/rateRing';
import { C, vfs, vsp } from '../theme/tokens';
import { StateRing } from './MoneyTop';

export function RateRing({ value, onPick, disabled = false, children }: { value: number; onPick: (n: number) => void; disabled?: boolean; children: React.ReactElement }) {
  const on = useSwitch('loopLook'), { width } = useWindowDimensions(); if (!on) return children;
  const size = Math.min(200, Math.max(140, width - 160)), v = Math.max(0, Math.min(5, Math.round(value) || 0));
  const word = [$t('app.rate.w0', 'Tap the ring'), $t('app.rate.w1', 'Not for me'), $t('app.rate.w2', 'So so'), $t('app.rate.w3', 'Good'), $t('app.rate.w4', 'Very good'), $t('app.rate.w5', 'I tell everybody')][v];
  return <View style={{ alignItems: 'center', gap: vsp(8), marginVertical: vsp(8) }}>
    <Pressable accessibilityRole="adjustable" accessibilityLabel={$t('app.rate.label', 'Your rating, one to five')} accessibilityValue={{ min: 0, max: 5, now: v, text: `${word}. ${v} / 5` }} accessibilityState={{ disabled }}
      accessibilityActions={[{ name: 'increment' }, { name: 'decrement' }, { name: 'activate' }]} onAccessibilityAction={e => { if (disabled) return; const a = e.nativeEvent.actionName; onPick(a === 'decrement' ? Math.max(1, v - 1) : a === 'increment' ? Math.min(5, v + 1) : nextRate(v)); }}
      disabled={disabled} onPress={() => onPick(nextRate(v))} style={{ width: size, height: size, alignItems: 'center', justifyContent: 'center' }}>
      <StateRing full={v / 5} tone="wait" size={size} />
      <View style={{ position: 'absolute', width: size * 0.44, height: size * 0.44, borderRadius: size * 0.22, backgroundColor: '#FFB21E', alignItems: 'center', justifyContent: 'center' }}><Text maxFontSizeMultiplier={1.3} style={{ color: '#1C1200', fontSize: 40, fontWeight: '800' }}>{v}</Text></View>
    </Pressable>
    <Text importantForAccessibility="no" style={{ color: C.ink, fontSize: vfs(18), fontWeight: '600', textAlign: 'center' }}>{word}</Text></View>;
}
