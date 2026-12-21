// Motion library of Studio effects (R132 screen 23, features.motionLibrary OFF): choose a group, then a movement. The tiles move as the video will;
// with Reduce Motion they stand still.
import { vfs, vsp } from '../theme/tokens';
import React, { useEffect, useRef, useState } from 'react';
import { Animated, Easing, Pressable, ScrollView, Text, View } from 'react-native';
import { C, T } from '../theme/tokens';
import { DUR } from '../theme/motionTokens';
import { Btn, Chip } from './UI';
import { call } from '../lib/api';
import { t as $t } from '../lib/config';
import { useStillFor } from '../lib/motion';
import { tracks, type MotionGroup, type MotionItem } from '../lib/motionTiles';

const SIDE = 92;
function Tile({ item, clock, on, onPress }: { item: MotionItem; clock: Animated.Value | null; on: boolean; onPress: () => void }) {
  const k = tracks(item.frames, SIDE); const v = (r: any) => clock!.interpolate(r);
  const moves = clock ? { opacity: v(k.opacity), transform: [{ translateX: v(k.x) }, { translateY: v(k.y) }, { scaleX: v(k.scaleX) }, { scaleY: v(k.scaleY) }, { rotate: v(k.turn) }] } : null;
  return <Pressable onPress={onPress} accessibilityRole="radio" accessibilityState={{ checked: on }} accessibilityLabel={item.name}
    style={{ width: SIDE, height: SIDE + 22, borderRadius: 14, overflow: 'hidden', backgroundColor: '#1B1924', borderWidth: 2, borderColor: on ? C.violet : 'transparent', alignItems: 'center' }}>
    <View style={{ width: SIDE, height: SIDE - 6, alignItems: 'center', justifyContent: 'center' }}><Animated.View style={[{ width: 28, height: 28, borderRadius: 6, backgroundColor: '#FF6B3D' }, moves as any]} /></View>
    <Text numberOfLines={1} style={{ color: '#fff', fontSize: vfs(11), paddingHorizontal: vsp(4) }}>{item.name}</Text></Pressable>;
}

export function MotionLibrary({ value, onPick }: { value: string; onPick: (id: string) => void }) {
  const still = useStillFor('both.motion_library_preview'); const clock = useRef(new Animated.Value(0)).current;
  const [groups, setGroups] = useState<MotionGroup[] | null>(null); const [g, setG] = useState(''); const [bad, setBad] = useState(''); const [again, setAgain] = useState(0);
  useEffect(() => { let live = true; setBad(''); call<{ groups: MotionGroup[] }>('GET', '/studio/motions').then(r => { if (live) { setGroups(r.groups); setG(x => x || r.groups[0]?.id || ''); } }, e => { if (live) setBad(e?.message || ' '); }); return () => { live = false; }; }, [again]);
  useEffect(() => { if (still || !groups) return; clock.setValue(0); const a = Animated.loop(Animated.timing(clock, { toValue: 1, duration: DUR.ambient, easing: Easing.linear, useNativeDriver: true })); a.start(); return () => a.stop(); }, [still, groups, clock]);
  if (bad) return <View style={{ marginTop: 8 }}><Text accessibilityRole="alert" style={T.small}>{bad.trim() || $t("app.components.MotionLibrary.no_load", "The movements couldn't be loaded.")}</Text><Btn small kind="ghost" title={$t("app.components.MotionLibrary.again", "Try again")} onPress={() => setAgain(n => n + 1)} style={{ marginTop: 6, alignSelf: 'flex-start' }} /></View>;
  if (!groups) return <Text style={[T.small, { marginTop: 8 }]}>{$t("app.components.MotionLibrary.loading", "Loading")}</Text>;
  const chosen = groups.flatMap(x => x.items).find(i => i.id === value);
  return <View style={{ marginTop: 8, gap: 10 }}>
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8 }}>{groups.map(x => <Chip key={x.id} label={x.name} active={x.id === g} onPress={() => setG(x.id)} />)}</ScrollView>
    <View accessibilityRole="radiogroup" style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{groups.find(x => x.id === g)?.items.map(i => <Tile key={i.id} item={i} clock={still ? null : clock} on={i.id === value} onPress={() => onPick(i.id)} />)}</View>
    {chosen ? <Text accessibilityLiveRegion="polite" style={T.small}>{$t("app.components.MotionLibrary.chosen", "Chosen:")} {chosen.name}</Text> : null}
  </View>;
}
