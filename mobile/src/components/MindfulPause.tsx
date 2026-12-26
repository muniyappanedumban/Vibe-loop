// CAT10K M086.A07 mindful pause: when the person turned it on, opening the app starts with a 5-second breathing moment
// they can skip. Shown once per app launch, never during a session.
import { t as $t } from '../lib/config';
import { vfs, vsp } from '../theme/tokens';
import React, { useEffect, useRef, useState } from 'react';
import { View, Text, Pressable, Animated } from 'react-native';
import { MoModal, useStillFor } from '../lib/motion';
import { DUR } from '../theme/motionTokens';
import { C } from '../theme/tokens';
import { call } from '../lib/api';
import { catalogOn, itemId } from '../lib/catalog10k';

let shown = false;
export function MindfulPause() {
  const still = useStillFor('both.mindful_breath');   // the phone, the admin and the person: the circle stands still, the words and the 5 seconds stay
  const [open, setOpen] = useState(false); const [left, setLeft] = useState(5); const scale = useRef(new Animated.Value(0.7)).current;
  useEffect(() => {
    if (shown || !catalogOn(itemId(86, 7, 2), 'glow')) return;
    call<any>('GET', '/me/wellbeing').then(p => { if (p?.mindfulPause && !shown) { shown = true; setOpen(true); } }).catch(() => {});
  }, []);
  useEffect(() => {
    if (!open) return;
    const t = setInterval(() => setLeft(x => { if (x <= 1) { clearInterval(t); setOpen(false); return 0; } return x - 1; }), 1000);
    return () => clearInterval(t);
  }, [open]);
  useEffect(() => {
    if (!open) return;
    if (still) { scale.setValue(1); return; }
    const step = (toValue: number) => Animated.timing(scale, { toValue, duration: DUR.breath, useNativeDriver: true });
    const breath = Animated.loop(Animated.sequence([step(1), step(0.7)])); breath.start(); return () => breath.stop();
  }, [open, still]);
  if (!open) return null;
  return <MoModal visible transparent animationType="fade" onRequestClose={() => setOpen(false)}>
    <View style={{ flex: 1, backgroundColor: 'rgba(14,24,56,0.92)', alignItems: 'center', justifyContent: 'center' }} accessibilityViewIsModal>
      <Animated.View style={{ width: 160, height: 160, borderRadius: 80, backgroundColor: C.violetSoft, transform: [{ scale }] }} />
      <Text style={{ color: '#fff', fontSize: vfs(22), fontWeight: '700', marginTop: 28 }} accessibilityRole="header">{$t("app.components.MindfulPause.breathe_in_and_out", "Breathe in… and out")}</Text>
      <Text style={{ color: '#cfd6ea', marginTop: 6 }}>{left}{$t("app.components.MindfulPause.s_a_moment_before_you_scroll", "s · a moment before you scroll")}</Text>
      <Pressable onPress={() => setOpen(false)} accessibilityRole="button" style={{ marginTop: 24, padding: vsp(12) }}><Text style={{ color: '#6FA8FF', fontWeight: '700' }}>{$t("app.components.MindfulPause.skip", "Skip")}</Text></Pressable>
    </View>
  </MoModal>;
}
