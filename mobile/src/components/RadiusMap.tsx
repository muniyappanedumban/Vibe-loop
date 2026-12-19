// Ads: the chosen place and its circle on the admin's map background (the same one the Ads website and VibeMap use).
// No background chosen by the admin: nothing is drawn, the place and km stay as words. Nothing here asks for the person's location.
import { vfs, vsp } from '../theme/tokens';
import React, { useEffect, useRef, useState } from 'react';
import { View, Text, Image, PanResponder, Pressable } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { t as $t, useConfig } from '../lib/config';
import { call } from '../lib/api';
import { Icon } from './Icon';
import { nextKm, pullKm } from '../lib/shopAd';
import { TILE, tilesFor, tileUrl, fitCircle } from '../lib/cityMap';

const H = 180;
type Limits = { minKm: number; maxKm: number };
export function RadiusMap({ at, km, bg, onPull, limits }: { at: { lat: number; lng: number }; km: number; bg?: { url: string; credit?: string } | null; /** pulling the edge: the new size, and whether the finger is off */ onPull?: (km: number, done: boolean) => void; limits?: Limits }) {
  const [w, setW] = useState(0); const held = useRef<{ km: number; r: number; z: number } | null>(null); const now = useRef({ km, r: 0, w: 0, z: 0, on: onPull, lim: limits }); const last = useRef(km);
  const pan = useRef(PanResponder.create({
    onStartShouldSetPanResponder: e => { const n = now.current, d = Math.hypot(e.nativeEvent.locationX - n.w / 2, e.nativeEvent.locationY - H / 2); return !!n.on && Math.abs(d - n.r) < 30; },
    onPanResponderGrant: () => { const n = now.current; held.current = { km: n.km, r: n.r, z: n.z }; last.current = n.km; }, onPanResponderTerminationRequest: () => false,
    onPanResponderMove: (e, g) => { const n = now.current, h = held.current; if (!h || !n.on || !n.lim) return; const px = Math.hypot(start.current.x + g.dx - n.w / 2, start.current.y + g.dy - H / 2); const k = pullKm(h.km, h.r, px, n.lim); if (k !== last.current) { last.current = k; n.on(k, false); } },
    onPanResponderRelease: () => { held.current = null; now.current.on?.(last.current, true); }, onPanResponderTerminate: () => { held.current = null; now.current.on?.(last.current, true); },
  })).current; const start = useRef({ x: 0, y: 0 });
  if (!bg?.url) return null;
  const fit = fitCircle(at, km, Math.min(w || 320, H)), h = held.current; const f = h ? { z: h.z, r: h.r * km / h.km } : fit;      // the map stays still while the circle is pulled, then fits it
  now.current = { km, r: f.r, w, z: f.z, on: onPull, lim: limits };
   const tiles = w ? tilesFor(at, f.z, w, H, 24) : [];
  return (
    <View {...(onPull ? pan.panHandlers : {})} onTouchStart={e => { start.current = { x: e.nativeEvent.locationX, y: e.nativeEvent.locationY }; }} onLayout={e => setW(Math.round(e.nativeEvent.layout.width))} accessible accessibilityLabel={`Map: ${km} km around the chosen place`} style={{ height: H, borderRadius: 16, overflow: 'hidden', backgroundColor: C.line, marginTop: 8 }}>
      <View pointerEvents="none" style={{ position: 'absolute', left: 0, top: 0, right: 0, bottom: 0 }}>{tiles.map(t => <Image key={`${t.z}/${t.x}/${t.y}`} source={{ uri: tileUrl(bg.url, t) }} accessible={false} style={{ position: 'absolute', left: t.left, top: t.top, width: TILE + 0.5, height: TILE + 0.5 }} />)}</View>
      {w ? <View pointerEvents="none" style={{ position: 'absolute', left: w / 2 - f.r, top: H / 2 - f.r, width: f.r * 2, height: f.r * 2, borderRadius: f.r, borderWidth: 2, borderColor: C.violet, backgroundColor: C.violet + '26' }} /> : null}
      {w ? <View pointerEvents="none" style={{ position: 'absolute', left: w / 2 - 5, top: H / 2 - 5, width: 10, height: 10, borderRadius: 5, backgroundColor: C.violet, borderWidth: 2, borderColor: C.surface }} /> : null}
      {w && onPull && f.r < w / 2 ? <View pointerEvents="none" style={{ position: 'absolute', left: w / 2 + f.r - 11, top: H / 2 - 11, width: 22, height: 22, borderRadius: 11, backgroundColor: C.surface, borderWidth: 3, borderColor: C.violet }} /> : null}
      {bg.credit ? <Text pointerEvents="none" style={{ position: 'absolute', left: 6, bottom: 4, fontSize: vfs(10), color: C.ink, backgroundColor: C.surface + 'CC', paddingHorizontal: vsp(4), borderRadius: 4 }}>{bg.credit}</Text> : null}
    </View>
  );
}

const K = 'app.components.RadiusMap.';
/** The circle of an ad (adsCircle, OFF): minus and plus, pulling the edge, and how many people match. The smallest and widest size are the admin's.
 *  While the switch is off the screen keeps its own sizes and only the map is drawn. */
const counted = new Map<string, string>();      // a size looked at before isn't counted again (the server allows ten counts in ten minutes)
export const useCircle = () => useConfig(s => (s.cfg.features as any)?.adsCircle === true);
export function RadiusPick({ at, km, bg, limits, onKm, targeting }: { at: { lat: number; lng: number }; km: number; bg?: { url: string; credit?: string } | null; limits: Limits; onKm: (km: number) => void; targeting: Record<string, unknown> }) {
  const [pull, setPull] = useState<number | null>(null); const [n, setN] = useState<string | null>(null); const shown = pull ?? km; const ask = JSON.stringify({ ...targeting, radius: { lat: at.lat, lng: at.lng, km } });
  useEffect(() => { const seen = counted.get(ask); if (seen) return setN(seen); let live = true; setN(null); const id = setTimeout(() => call<any>('POST', '/business/campaigns/estimate', { targeting: JSON.parse(ask) }).then(r => { const b = r?.audience?.bucket ?? ''; if (b) counted.set(ask, b); if (live) setN(b); }, () => { if (live) setN(''); }), 1500); return () => { live = false; clearTimeout(id); }; }, [ask]);
  const btn = (up: boolean) => { const to = nextKm(km, up, limits), no = to === km; return <Pressable disabled={no} onPress={() => onKm(to)} accessibilityRole="button" accessibilityState={{ disabled: no }} accessibilityLabel={up ? $t(K + 'wider', 'Wider circle') : $t(K + 'smaller', 'Smaller circle')}
    style={({ pressed }) => ({ width: 48, height: 48, borderRadius: 24, alignItems: 'center', justifyContent: 'center', backgroundColor: C.surface, borderWidth: 1, borderColor: C.line, opacity: no ? 0.35 : pressed ? 0.6 : 1 })}>{up ? <Icon name="plus" size={22} color={C.violet} /> : <View style={{ width: 16, height: 2.5, borderRadius: 2, backgroundColor: C.violet }} />}</Pressable>; };
  return <View style={{ marginTop: S.sm }}>
    <RadiusMap at={at} km={shown} bg={bg} limits={limits} onPull={(k, done) => { if (done) { setPull(null); if (k !== km) onKm(k); } else setPull(k); }} />
    <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginTop: S.sm }}>{btn(false)}
      <View style={{ alignItems: 'center', flex: 1 }}><Text style={T.h2} accessibilityLiveRegion="polite">{`${shown} km`}</Text><Text style={T.small}>{$t(K + 'sizes', '{a} to {b} km').replace('{a}', String(limits.minKm)).replace('{b}', String(limits.maxKm))}</Text></View>{btn(true)}</View>
    <Text style={[T.small, { marginTop: 6, textAlign: 'center' }]}>{n === null ? $t(K + 'counting', 'Counting people…') : n ? $t(K + 'match', '{n} people match today. A guess, not a promise.').replace('{n}', n[0].toUpperCase() + n.slice(1)) : $t(K + 'no_count', 'The count will be back in a few minutes.')}</Text>
  </View>;
}
