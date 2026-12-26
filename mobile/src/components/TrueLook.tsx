// Real colour for photos and videos (features.trueFilters, OFF; lib/newLooks.ts): LookPic is a photo, LookBox goes round anything else that can be recoloured
// (a video), LookTop lies on top (washes, dark edges, grain). LookTop must be a sibling of the picture in the same box: a wash multiplies or screens what is
// drawn before it in that box. Where that can't be (a live camera, a layer of its own) say `live`: then the nearest plain see-through colour is used.
import React, { useId } from 'react';
import { Image, Platform, StyleSheet, View, type ImageProps, type StyleProp, type ViewStyle } from 'react-native';
import Svg, { Defs, FeColorMatrix, FeGaussianBlur, Filter, Image as SvgImage, RadialGradient, Rect, Stop } from 'react-native-svg';
import { useConfig } from '../lib/config';
import { useEngineValues } from '../lib/socialEngines';
import { cssFilter, edges, grainOf, newLook, svgMatrix, tint, veil, washesOf, type NewLook, type Tune } from '../lib/newLooks';
import { parseLens } from '../lib/recipe';

const IOS = Platform.OS === 'ios', ANDROID = Platform.OS === 'android';
const BLENDS = !ANDROID || Number(Platform.Version) >= 29;      // blend modes start at Android 10; before it a wash would cover the picture
export const useTrueLooks = () => useConfig(s => (s.cfg.features as any)?.trueFilters === true);
export const trueLooksOn = () => (useConfig.getState().cfg.features as any)?.trueFilters === true;
const pct = (v: number) => Math.min(100, Math.max(0, v)) / 100;
/** How strong the admin lets the looks, the grain and the dark edges be, for everybody. */
export function useTune(): Tune { const g = useEngineValues('trueFilters'); return React.useMemo(() => ({ amt: pct(g.lookAmt), grain: pct(g.lookGrain), vig: pct(g.lookEdges) }), [g]); }
/** What a look is called now; `was` is its name on the old list. */
export const lookName = (key: string, was = key) => (trueLooksOn() ? newLook(key.split('@')[0], true)?.name : null) ?? was;
/** The look a lens key ("key@0.6") is drawn with, or null: then the old drawing in Lens.tsx is used. A new key is always drawn, whoever looks. */
export function useLook(lens?: string | null): { look: NewLook; t: number; tune: Tune } | null {
  const on = useTrueLooks(); const tune = useTune(); const { key, strength } = parseLens(lens); const look = newLook(key, on);
  return look ? { look, t: strength * tune.amt, tune } : null;
}
/** The style that recolours a view and all that is in it. On an iPhone only brightness is native, so there the rest is LookPic's matrix or LookTop's veil. */
export function filterStyle(l: NewLook, t: number): ViewStyle | null {
  if (IOS) { const b = 1 + (l.b - 1) * t; return Math.abs(b - 1) > 0.004 ? { filter: `brightness(${b})` } as ViewStyle : null; }
  const f = cssFilter(l, t, ANDROID); return f ? { filter: f } as ViewStyle : null;
}
/** A video, or anything that isn't a still photo. `recolours`: false when the player can't be recoloured (it is drawn behind the page). */
export function LookBox({ lens, children }: { lens?: string | null; children: React.ReactNode }) {
  const L = useLook(lens); const f = L ? filterStyle(L.look, L.t) : null;
  return f ? <View style={[StyleSheet.absoluteFill, f]}>{children}</View> : <>{children}</>;
}
/** A photo with the look's colours in it. The same props as Image; without a look it is an Image. */
export function LookPic({ lens, style, ...p }: ImageProps & { lens?: string | null }) {
  const L = useLook(lens); const id = useId().replace(/[^\w]/g, ''); const uri = (p.source as any)?.uri as string | undefined; const css = L ? cssFilter(L.look, L.t) : null;
  if (!L || !css || !uri) return <Image {...p} style={style} />;
  if (!IOS) return <View style={[style as StyleProp<ViewStyle>, filterStyle(L.look, L.t)]}><Image {...p} style={StyleSheet.absoluteFill} /></View>;
  const fit = p.resizeMode === 'stretch' ? 'none' : p.resizeMode === 'contain' ? 'xMidYMid meet' : 'xMidYMid slice';
  return <View style={style as StyleProp<ViewStyle>} accessible={p.accessible} accessibilityLabel={p.accessibilityLabel}><Svg width="100%" height="100%">
    <Defs><Filter id={`l${id}`}>{p.blurRadius ? <FeGaussianBlur stdDeviation={p.blurRadius / 2} /> : null}<FeColorMatrix type="matrix" values={svgMatrix(L.look, L.t)} /></Filter></Defs>
    <SvgImage href={{ uri }} width="100%" height="100%" preserveAspectRatio={fit} filter={`url(#l${id})`} onLoad={p.onLoad as any} /></Svg></View>;
}
/** Everything of a look that lies over the picture, except its frame (Lens.tsx draws the frames). No box of its own on purpose: see the top of this file. */
export function LookTop({ look: l, t, tune, live, video }: { look: NewLook; t: number; tune: Tune; live?: boolean; video?: boolean }) {
  const id = useId().replace(/[^\w]/g, ''); const fill = StyleSheet.absoluteFill; const vig = edges(l, t, tune.vig), grain = grainOf(l, t, tune.grain);
  const flat = live ? tint(l, t) : BLENDS ? null : tint(l, t, true); const grey = live || (IOS && video) ? veil(l, t) : 0;
  return <>
    {grey ? <View pointerEvents="none" style={[fill, { backgroundColor: '#808080', opacity: grey }]} /> : null}
    {flat ? <View pointerEvents="none" style={[fill, flat]} /> : null}
    {!live && BLENDS ? washesOf(l, t).map((w, i) => <View key={i} pointerEvents="none" style={[fill, { backgroundColor: w.color, opacity: w.alpha, mixBlendMode: w.blend } as ViewStyle]} />) : null}
    {vig ? <View pointerEvents="none" style={fill}><Svg width="100%" height="100%"><Defs><RadialGradient id={`v${id}`} cx="50%" cy="50%" rx="72%" ry="72%"><Stop offset="0.5" stopColor="#000" stopOpacity={0} /><Stop offset="1" stopColor="#000" stopOpacity={vig} /></RadialGradient></Defs>
      <Rect width="100%" height="100%" fill={`url(#v${id})`} /></Svg></View> : null}
    {grain ? <Image source={require('../../assets/grain.png')} resizeMode="repeat" accessible={false} style={[fill, { width: '100%', height: '100%', opacity: grain }]} /> : null}
  </>;
}
