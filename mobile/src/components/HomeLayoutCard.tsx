// Audit A/W9 Settings → "Home page" (features.homeLayout, OFF): Drops as a feed or a grid, or Loops first. Kept on this phone, like the tab order.
import React from 'react';
import { Pressable, ScrollView, Text, View } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';
import { t as $t, useConfig } from '../lib/config';
import { LAYOUTS, cleanLayout, firstLoops, homeLook, type HomeLayout } from '../lib/homeLayout';
import { useStore } from '../store/useStore';
import { Card, Chip, Thumb } from './UI';
import { C, S, T } from '../theme/tokens';

const usePref = create<{ layout: HomeLayout; set: (layout: HomeLayout) => void }>()(persist(set => ({ layout: 'auto', set: layout => set({ layout }) }),
  { name: 'vl.homeLayout', storage: createJSONStorage(() => AsyncStorage), partialize: s => ({ layout: s.layout }) as any, merge: (saved: any, now) => ({ ...now, layout: cleanLayout(saved?.layout) }) }));
export function useHomeLook(designGrid: boolean) { const mine = usePref(s => s.layout); const features = useConfig(s => s.cfg.features); return homeLook(features, mine, designGrid); }

export function HomeLayoutCard() {
  const on = useConfig(s => (s.cfg.features as any).homeLayout === true); const p = usePref(); if (!on) return null;
  const name: Record<HomeLayout, string> = { auto: $t("app.components.HomeLayoutCard.auto", "As designed"), feed: $t("app.components.HomeLayoutCard.feed", "Feed"), grid: $t("app.components.HomeLayoutCard.grid", "Grid"), loops: $t("app.components.HomeLayoutCard.loops", "Loops first") };
  return <Card style={{ marginBottom: 12 }}>
    <Text style={T.h3}>{$t("app.components.HomeLayoutCard.home_page", "Home page")}</Text>
    <Text style={[T.small, { marginTop: 2, marginBottom: 8 }]}>{$t("app.components.HomeLayoutCard.hint", "Choose how your Glow home page looks. Only you see this.")}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{LAYOUTS.map(l => <Chip key={l} label={name[l]} active={p.layout === l} onPress={() => p.set(l)} />)}</View>
  </Card>;
}

/** Home, "Loops first": the person's own Loops before the Drops. Nothing when there are none. */
export function LoopsFirst({ navigation }: any) {
  const loops = firstLoops(useStore(s => s.loops)); if (!loops.length) return null;
  return <View style={{ marginTop: S.lg }}>
    <Text style={[T.h3, { marginBottom: S.sm }]} accessibilityRole="header">{$t("app.components.HomeLayoutCard.your_loops", "Your Loops")}</Text>
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.md }}>{loops.map(l => <Pressable key={l.id} accessibilityRole="button" accessibilityLabel={l.title} onPress={() => navigation.navigate('LoopDetail', { id: l.id })} style={{ width: 120 }}>
      <Thumb hue={l.drafts[0]?.hue ?? 260} w={120} h={160} radius={16} /><Text style={[T.small, { color: C.ink, fontWeight: '700', marginTop: 6 }]} numberOfLines={2}>{l.title}</Text></Pressable>)}</ScrollView>
  </View>;
}
