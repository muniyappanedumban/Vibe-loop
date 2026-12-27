// Moods in Glow: only Moods for everyone, by people who chose to show theirs here. Asked for only while staff have it on (features.moodGlow, OFF).
import { vfs } from '../theme/tokens';
import React, { useState } from 'react';
import { Pressable, ScrollView, Text, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { t as $t, useConfig } from '../lib/config';
import { askAgain } from '../lib/askOnce';
import { call, online } from '../lib/api';
import { C } from '../theme/tokens';
import { Avatar } from './UI';

export function GlowMoods({ navigation }: { navigation: any }) {
  const on = useConfig(s => (s.cfg.features as any)?.moodGlow === true && s.cfg.features?.statuses !== false); const [list, setList] = useState<any[]>([]);
  useFocusEffect(React.useCallback(() => { let here = true; if (on && online() && askAgain('glowMoods', 30_000)) call<any[]>('GET', '/status?place=glow&limit=50').then(r => { if (here) setList(r); }).catch(() => {}); return () => { here = false; }; }, [on]));
  const first = [...list].reverse().filter((x, i, a) => a.findIndex(y => y.user.id === x.user.id) === i);      // one circle for each person, starting at their oldest
  if (!on || !first.length) return null;
  return <View style={{ marginTop: 14 }}><Text style={{ color: C.ink, fontWeight: '700', fontSize: vfs(15), marginBottom: 8 }} accessibilityRole="header">{$t("app.components.GlowMoods.moods", "Moods")}</Text>
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 14 }}>{first.map(x => <Pressable key={x.id} accessibilityRole="button" accessibilityLabel={`${x.user.name}, ${$t("app.components.GlowMoods.mood", "Mood")}`} onPress={() => navigation.navigate('StatusView', { id: x.id })} style={{ width: 62, alignItems: 'center', gap: 4 }}>
      <Avatar name={x.user.name} hue={x.user.hue ?? 260} size={52} ring /><Text style={{ color: C.ink, fontSize: vfs(12) }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{x.user.name.split(' ')[0]}</Text></Pressable>)}</ScrollView></View>;
}
