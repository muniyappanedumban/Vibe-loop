// CAT10K M086.A07 mindful pause: when the person turned it on, opening the app starts with a 5-second breathing moment
// they can skip. Shown once per app launch, never during a session.
import React, { useEffect, useRef, useState } from 'react';
import { Modal, View, Text, Pressable, Animated } from 'react-native';
import { C } from '../theme/tokens';
import { call } from '../lib/api';
import { catalogOn, itemId } from '../lib/catalog10k';

let shown = false;
export function MindfulPause() {
  const [open, setOpen] = useState(false); const [left, setLeft] = useState(5); const scale = useRef(new Animated.Value(0.7)).current;
  useEffect(() => {
    if (shown || !catalogOn(itemId(86, 7, 2), 'glow') || require('../lib/safeMode').inSafeMode()) return;
    call<any>('GET', '/me/wellbeing').then(p => { if (p?.mindfulPause && !shown) { shown = true; setOpen(true); } }).catch(() => {});
  }, []);
  useEffect(() => {
    if (!open) return;
    Animated.loop(Animated.sequence([Animated.timing(scale, { toValue: 1, duration: 2000, useNativeDriver: true }), Animated.timing(scale, { toValue: 0.7, duration: 2000, useNativeDriver: true })])).start();
    const t = setInterval(() => setLeft(x => { if (x <= 1) { clearInterval(t); setOpen(false); return 0; } return x - 1; }), 1000);
    return () => clearInterval(t);
  }, [open]);
  if (!open) return null;
  return <Modal visible transparent animationType="fade" onRequestClose={() => setOpen(false)}>
    <View style={{ flex: 1, backgroundColor: 'rgba(14,24,56,0.92)', alignItems: 'center', justifyContent: 'center' }} accessibilityViewIsModal>
      <Animated.View style={{ width: 160, height: 160, borderRadius: 80, backgroundColor: C.violetSoft, transform: [{ scale }] }} />
      <Text style={{ color: '#fff', fontSize: 22, fontWeight: '700', marginTop: 28 }} accessibilityRole="header">Breathe in… and out</Text>
      <Text style={{ color: '#cfd6ea', marginTop: 6 }}>{left}s · a moment before you scroll</Text>
      <Pressable onPress={() => setOpen(false)} accessibilityRole="button" style={{ marginTop: 24, padding: 12 }}><Text style={{ color: '#C8F45A', fontWeight: '700' }}>Skip</Text></Pressable>
    </View>
  </Modal>;
}
