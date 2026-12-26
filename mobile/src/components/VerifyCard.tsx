// One card for every registration / verification / opening amount (owner 19 Dec): the amount, what it is for, what is included,
// and after paying what was paid (amount, date, receipt). The words are the admin's, per kind (GET /verify-text). Hidden by the caller while payments are off.
import { FirstLine } from './Glyph';
import React, { useEffect, useRef, useState } from 'react';
import { Animated, Pressable, Text, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { C, S, T, vfs, vsp } from '../theme/tokens';
import { Icon } from './Icon';
import { useMotion } from '../lib/motion';
import { call } from '../lib/api';
import { t as $t } from '../lib/config';
import { inr, date } from '../lib/locale';

export type VerifyKind = 'join' | 'second' | 'store' | 'driver' | 'lift' | 'service' | 'employer' | 'advertiser';
type Words = { name: string; for: string; included: string[] };
const K = 'app.components.VerifyCard.';

export function VerifyCard({ kind, amount, paid, onReceipt }: { kind: VerifyKind; amount: number | null; paid?: { amount: number; at: number } | null; onReceipt?: () => void }) {
  const [w, setW] = useState<Words | null>(null); const move = useMotion('both.payment_confirmed'); const v = useRef(new Animated.Value(move ? 0 : 1)).current;
  useEffect(() => { call<Words>('GET', `/verify-text?kind=${kind}`).then(setW).catch(() => setW(null)); }, [kind]);
  useEffect(() => { if (move) Animated.spring(v, { toValue: 1, useNativeDriver: true, friction: 7 }).start(); else v.setValue(1); }, [move, !!paid]);  // eslint-disable-line react-hooks/exhaustive-deps
  const white = { color: C.white };
  if (amount === null && !paid && !w?.for) return null;      // no amount and no words from the admin: nothing to show
  return <Animated.View style={{ opacity: v, transform: [{ scale: v.interpolate({ inputRange: [0, 1], outputRange: [0.96, 1] }) }] }}>
    <LinearGradient colors={paid ? [C.money, C.violet] : [C.violet, C.pink]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={{ borderRadius: 22, padding: S.md, gap: S.xs }}>
      <Text style={[T.small, white, { fontWeight: '700' }]}>{paid ? $t(K + 'paid', 'What you paid') : w?.name ?? ''}</Text>
      <Text accessibilityRole="header" style={[white, { fontSize: vfs(30), fontWeight: '800' }]}>{paid ? inr(paid.amount) : amount !== null ? inr(amount) : $t(K + 'no_amount', 'No amount now')}</Text>
      {paid ? <Text style={[T.small, white]}>{date(new Date(paid.at), { day: 'numeric', month: 'long', year: 'numeric' })}</Text> : null}
      {w?.for ? <Text style={[T.body, white, { marginTop: vsp(4) }]}>{w.for}</Text> : null}
      {w?.included.length ? <View style={{ marginTop: vsp(4), gap: 4 }}><Text style={[T.small, white, { fontWeight: '700' }]}>{$t(K + 'included', 'What is included')}</Text>
        {w.included.map(x => <View key={x} style={{ flexDirection: 'row', gap: 8, alignItems: 'flex-start' }}><FirstLine of={T.body.fontSize}><Icon name="check" size={16} color={C.white} /></FirstLine><Text style={[T.body, white, { flex: 1 }]}>{x}</Text></View>)}</View> : null}
      {paid && onReceipt ? <Pressable accessibilityRole="button" onPress={onReceipt} style={{ alignSelf: 'flex-start', marginTop: vsp(6), paddingVertical: vsp(6), paddingHorizontal: S.md, borderRadius: 999, backgroundColor: 'rgba(255,255,255,0.22)' }}>
        <Text style={[white, { fontWeight: '700' }]}>{$t(K + 'receipt', 'See the receipt')}</Text></Pressable> : null}
    </LinearGradient>
  </Animated.View>;
}
