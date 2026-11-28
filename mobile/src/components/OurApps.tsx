// "Our apps" section on Glow Home + the store-aware update note. Both read admin-approved config from the server:
//   GET /apps/family?platform=…  → cards (Dendo, NXA Ride, …) that open Google Play / App Store / a web link
//   GET /apps/update?platform=&version= → latest/minimum VibeLoop version and the store link for this phone
// The update note itself is vibeloop2's UpdateNote (SystemStates.tsx, #330); it should read /apps/update for the store link.
// The section is not rendered at all when the server says it's off, empty, or not meant for this person's region.
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, Image, Linking, Platform, ScrollView } from 'react-native';
import { T, C, R } from '../theme/tokens';
import { call } from '../lib/api';

const PLATFORM = Platform.OS === 'ios' ? 'ios' : Platform.OS === 'android' ? 'android' : 'web';
const CTA: Record<string, string> = { play_store: 'Get it on Google Play', app_store: 'Download on the App Store', link: 'Open link' };
type Item = { id: string; name: string; tagline: string; iconUrl: string | null; link: { platform: string; url: string; kind: string } };

export function OurApps() {
  const [data, setData] = useState<{ enabled: boolean; title?: string; subtitle?: string; items: Item[] } | null>(null);
  useEffect(() => { call<any>('GET', `/apps/family?platform=${PLATFORM}`).then(setData).catch(() => setData(null)); }, []);
  if (!data?.enabled || !data.items.length) return null;
  const open = (it: Item) => { call('POST', `/apps/family/${it.id}/open`, { platform: PLATFORM }).catch(() => {}); Linking.openURL(it.link.url).catch(() => {}); };
  return (
    <View style={{ marginTop: 12 }} accessibilityRole="summary">
      <Text style={T.h3}>{data.title}</Text>
      {data.subtitle ? <Text style={T.small}>{data.subtitle}</Text> : null}
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 10, paddingVertical: 8 }}>
        {data.items.map(it => (
          <Pressable key={it.id} onPress={() => open(it)} accessibilityRole="link" accessibilityLabel={`${it.name}: ${CTA[it.link.kind] ?? 'Open'}`}
            style={{ width: 200, padding: 12, borderRadius: R.md, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line }}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
              {it.iconUrl ? <Image source={{ uri: it.iconUrl }} style={{ width: 40, height: 40, borderRadius: 10 }} /> :
                <View style={{ width: 40, height: 40, borderRadius: 10, backgroundColor: C.violetSoft, alignItems: 'center', justifyContent: 'center' }}><Text style={{ fontWeight: '800', color: C.violet }}>{it.name[0]}</Text></View>}
              <View style={{ flex: 1 }}><Text style={T.h3} numberOfLines={1}>{it.name}</Text>{it.tagline ? <Text style={T.small} numberOfLines={2}>{it.tagline}</Text> : null}</View>
            </View>
            <Text style={{ marginTop: 8, color: C.violet, fontWeight: '700' }}>{CTA[it.link.kind] ?? 'Open'}</Text>
          </Pressable>))}
      </ScrollView>
    </View>
  );
}
