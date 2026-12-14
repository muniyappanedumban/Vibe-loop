// Ads: the chosen place and its circle on the admin's map background (the same one the Ads website and VibeMap use).
// No background chosen by the admin: nothing is drawn, the place and km stay as words. Nothing here asks for the person's location.
import React, { useState } from 'react';
import { View, Text, Image } from 'react-native';
import { C } from '../theme/tokens';
import { TILE, tilesFor, tileUrl, fitCircle } from '../lib/cityMap';

const H = 180;
export function RadiusMap({ at, km, bg }: { at: { lat: number; lng: number }; km: number; bg?: { url: string; credit?: string } | null }) {
  const [w, setW] = useState(0);
  if (!bg?.url) return null;
  const f = fitCircle(at, km, Math.min(w || 320, H)); const tiles = w ? tilesFor(at, f.z, w, H, 24) : [];
  return (
    <View onLayout={e => setW(Math.round(e.nativeEvent.layout.width))} accessible accessibilityLabel={`Map: ${km} km around the chosen place`} style={{ height: H, borderRadius: 16, overflow: 'hidden', backgroundColor: C.line, marginTop: 8 }}>
      {tiles.map(t => <Image key={`${t.z}/${t.x}/${t.y}`} source={{ uri: tileUrl(bg.url, t) }} accessible={false} style={{ position: 'absolute', left: t.left, top: t.top, width: TILE + 0.5, height: TILE + 0.5 }} />)}
      {w ? <View pointerEvents="none" style={{ position: 'absolute', left: w / 2 - f.r, top: H / 2 - f.r, width: f.r * 2, height: f.r * 2, borderRadius: f.r, borderWidth: 2, borderColor: C.violet, backgroundColor: C.violet + '26' }} /> : null}
      {w ? <View pointerEvents="none" style={{ position: 'absolute', left: w / 2 - 5, top: H / 2 - 5, width: 10, height: 10, borderRadius: 5, backgroundColor: C.violet, borderWidth: 2, borderColor: C.surface }} /> : null}
      {bg.credit ? <Text style={{ position: 'absolute', left: 6, bottom: 4, fontSize: 10, color: C.ink, backgroundColor: C.surface + 'CC', paddingHorizontal: 4, borderRadius: 4 }}>{bg.credit}</Text> : null}
    </View>
  );
}
