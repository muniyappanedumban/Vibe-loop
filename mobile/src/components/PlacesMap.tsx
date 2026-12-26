// RAJI: the few places of one answer as numbered pins on the admin's map background. The numbers match the list under it.
// No background chosen by the admin: nothing is drawn, the list stays. The person's own position is never drawn.
import { inkOn } from '../lib/contrast';
import { vfs, vsp } from '../theme/tokens';
import React, { useState } from 'react';
import { Image, Pressable, Text, View } from 'react-native';
import { C } from '../theme/tokens';
import { At, TILE, fitCircle, pinAt, tilesFor, tileUrl } from '../lib/cityMap';
import type { RajiPlace } from '../lib/raji';

const H = 170, PIN = 28;
export function PlacesMap({ at, km, places, dots, bg, onOpen }: { at: At; km: number; places: RajiPlace[]; /** small quiet marks without a name, such as free drivers: a rough spot, never a tap */ dots?: { lat: number; lng: number; n: number }[]; bg?: { url: string; credit?: string } | null; onOpen: (p: RajiPlace) => void }) {
  const [w, setW] = useState(0);
  if (!bg?.url) return null;
  const z = Math.min(17, fitCircle(at, km, Math.min(w || 260, H)).z); const tiles = w ? tilesFor(at, z, w, H, 24) : [];
  return (
    <View onLayout={e => setW(Math.round(e.nativeEvent.layout.width))} style={{ alignSelf: 'stretch', minWidth: 240, height: H, borderRadius: 16, overflow: 'hidden', backgroundColor: C.line, marginTop: 8 }}>
      {tiles.map(t => <Image key={`${t.z}/${t.x}/${t.y}`} source={{ uri: tileUrl(bg.url, t) }} accessible={false} style={{ position: 'absolute', left: t.left, top: t.top, width: TILE + 0.5, height: TILE + 0.5 }} />)}
      {w ? dots?.map((p, i) => { const a = pinAt(p, at, z, w, H); return <View key={`d${i}`} accessible={false} style={{ position: 'absolute', left: a.left - 10, top: a.top - 10, width: 20, height: 20, borderRadius: 10, alignItems: 'center', justifyContent: 'center', backgroundColor: C.ink, borderWidth: 2, borderColor: '#fff' }}>{p.n > 1 ? <Text maxFontSizeMultiplier={1} style={{ color: C.bg, fontSize: vfs(10), fontWeight: '800' }}>{p.n > 9 ? '9+' : p.n}</Text> : null}</View>; }) : null}
      {w ? places.map((p, i) => { const a = pinAt(p, at, z, w, H);
        return <Pressable key={p.id} onPress={() => onOpen(p)} hitSlop={8} accessibilityRole="button" accessibilityLabel={`${i + 1}. ${p.name}`}
          style={{ position: 'absolute', left: a.left - PIN / 2, top: a.top - PIN / 2, width: PIN, height: PIN, borderRadius: PIN / 2, alignItems: 'center', justifyContent: 'center', backgroundColor: C.violet, borderWidth: 2, borderColor: '#fff' }}>
          <Text style={{ color: inkOn(C.violet), fontWeight: '800', fontSize: vfs(13) }}>{i + 1}</Text></Pressable>; }) : null}
      {bg.credit ? <Text style={{ position: 'absolute', left: 6, bottom: 4, fontSize: vfs(10), color: C.ink, backgroundColor: C.surface + 'CC', paddingHorizontal: vsp(4), borderRadius: 4 }}>{bg.credit}</Text> : null}
    </View>
  );
}
