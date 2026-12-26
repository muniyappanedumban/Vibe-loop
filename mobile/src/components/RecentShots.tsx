// New post: the newest photos and videos on this phone in a row; tap to pick many, then Add (owner OK 19 Dec: expo-media-library, switch newPostRecents OFF).
// Phone only: web keeps the browser picker. Asks for photo reading the first time; if refused, the row stays hidden and the gallery button still works.
import { inkOn } from '../lib/contrast';
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { View, Pressable, Image, ScrollView, Platform, Text } from 'react-native';
import { C, S, vfs } from '../theme/tokens';
import { Icon } from './Icon';
import { Btn } from './UI';
import { useConfig } from '../lib/config';
import type { PickedMedia } from '../lib/media';
import { pickedFromAsset, toggleOrder } from '../lib/recentShots';

export function RecentShots({ max, onAdd }: { max: number; onAdd: (f: PickedMedia[]) => void }) {
  const on = useConfig(c => (c.cfg.features as any)?.newPostRecents === true) && Platform.OS !== 'web';
  const [items, setItems] = useState<any[]>([]); const [sel, setSel] = useState<string[]>([]); const [ask, setAsk] = useState(false);
  // Phone test 19 Dec: asking on mount popped the photo AND music prompts at app start (the Create tab is mounted early). Now: only look; ask on a tap, photos and videos only.
  const load = async (request: boolean) => {
    try { // @ts-ignore: owner-approved package
      const M: any = await import('expo-media-library/legacy');
      let p = await M.getPermissionsAsync(false, ['photo', 'video']);
      if (p.status !== 'granted' && request && p.canAskAgain !== false) p = await M.requestPermissionsAsync(false, ['photo', 'video']);
      if (p.status !== 'granted') { setAsk(p.canAskAgain !== false); return; }
      setAsk(false); const r = await M.getAssetsAsync({ first: 30, mediaType: ['photo', 'video'], sortBy: [['creationTime', false]] }); setItems(r.assets ?? []);
    } catch { /* row stays hidden */ } };
  useEffect(() => { if (on) void load(false); }, [on]);
  if (!on) return null;
  if (!items.length) return ask ? <Btn small kind="ghost" icon="image" title={$t("app.components.RecentShots.show_my_recent_photos", "Show my recent photos")} style={{ alignSelf: 'flex-start', marginBottom: S.sm }} onPress={() => load(true)} /> : null;
  return <View style={{ marginBottom: S.sm }}>
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6 }}>
      {items.map(a => { const n = sel.indexOf(a.id); return <Pressable key={a.id} onPress={() => setSel(x => toggleOrder(x, a.id, max))} accessibilityRole="checkbox" accessibilityState={{ checked: n >= 0 }} accessibilityLabel={a.mediaType === 'video' ? 'Video' : 'Photo'}>
        <Image source={{ uri: a.uri }} style={{ width: 76, height: 96, borderRadius: 10, opacity: n >= 0 ? 0.75 : 1 }} />
        {a.mediaType === 'video' ? <View style={{ position: 'absolute', left: 6, bottom: 6 }}><Icon name="play" size={14} color="#fff" /></View> : null}
        <View style={{ position: 'absolute', top: 6, right: 6, width: 20, height: 20, borderRadius: 10, borderWidth: 1.5, borderColor: '#fff', backgroundColor: n >= 0 ? C.violet : 'rgba(0,0,0,.25)', alignItems: 'center', justifyContent: 'center' }}>
          {n >= 0 ? <Text style={{ color: inkOn(C.violet), fontSize: vfs(11), fontWeight: '800' }}>{n + 1}</Text> : null}</View></Pressable>; })}
    </ScrollView>
    {sel.length ? <Btn small title={`Add ${sel.length}`} icon="plus" style={{ marginTop: S.xs, alignSelf: 'flex-start' }} onPress={() => { onAdd(sel.map(id => pickedFromAsset(items.find(a => a.id === id)))); setSel([]); }} /> : null}
  </View>;
}
