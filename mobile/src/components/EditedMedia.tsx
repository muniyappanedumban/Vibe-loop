// Renders a photo or video with its Darkroom edit (size/crop, rotate, flip, filter, light) without touching the file.
// Used by the editor preview, the media tray, feed cards and post detail, so everyone sees the same frame.
import React, { useEffect, useRef, useState } from 'react';
import { View, Image, StyleSheet, ViewStyle, Animated, Easing } from 'react-native';
import { useVideoPlayer, VideoView } from 'expo-video';
import { LensOverlay } from './Lens';
import type { ApiEdit } from '../lib/media';
import { lensFx, PORTRAIT_WINDOW, ZOOM } from '../lib/lensFx';
import { useReduceMotion } from '../lib/motion';

/** Slow Zoom (R52): a gentle push-in and back, looping; still when the person asked for less motion. */
export function SlowZoom({ on, children }: { on: boolean; children: React.ReactNode }) {
  const rm = useReduceMotion(); const v = useRef(new Animated.Value(0)).current;
  useEffect(() => {
    if (!on || rm) { v.setValue(0); return; }
    const loop = Animated.loop(Animated.sequence([Animated.timing(v, { toValue: 1, duration: ZOOM.ms, easing: Easing.inOut(Easing.quad), useNativeDriver: true }),
      Animated.timing(v, { toValue: 0, duration: ZOOM.ms, easing: Easing.inOut(Easing.quad), useNativeDriver: true })]));
    loop.start(); return () => loop.stop();
  }, [on, rm, v]);
  if (!on) return <>{children}</>;
  return <Animated.View style={[StyleSheet.absoluteFill, { transform: [{ scale: v.interpolate({ inputRange: [0, 1], outputRange: [ZOOM.from, ZOOM.to] }) }] }]}>{children}</Animated.View>;
}

function Vid({ uri, play }: { uri: string; play?: boolean }) {
  const player = useVideoPlayer(uri, p => { p.loop = true; p.muted = true; if (play) p.play(); });
  return <VideoView player={player} style={StyleSheet.absoluteFill} contentFit="fill" nativeControls={false} />;
}

/** `width` fixes the frame width; height follows the edited aspect (or `height` when given, e.g. fixed feed tiles). */
export function EditedMedia({ uri, kind = 'image', edit, width, height, srcAr: srcAr0, minAr, radius = 0, play, style, children }: {
  uri: string; kind?: 'image' | 'video'; edit?: ApiEdit | null; width?: number; height?: number; srcAr?: number; minAr?: number; radius?: number; play?: boolean; style?: ViewStyle; children?: React.ReactNode;
}) {
  const [box, setBox] = useState<{ w: number; h: number } | null>(width ? { w: width, h: height ?? 0 } : null);
  const S = edit?.srcAr ?? srcAr0 ?? 1; const c = edit?.crop ?? { x: 0, y: 0, w: 1, h: 1 };
  const A = (c.w * S) / c.h;                                  // shown aspect
  const shownA = minAr ? Math.max(A, minAr) : A;              // feeds cap very tall frames (e.g. 9:16 shows as 4:5, centred)
  const W = box?.w ?? 0; const H = height ?? (W ? W / shownA : 0);
  // the rotated+flipped source, scaled so the crop fills the frame (cover when a fixed height is forced)
  const scale = Math.max(W / c.w, (H * S) / c.h);
  const RW = scale, RH = scale / S;
  const left = -c.x * RW + (W - RW * c.w) / 2, top = -c.y * RH + (H - RH * c.h) / 2;  // centred cover; exact fit → 0
  const rot = edit?.rotate ?? 0; const sideways = rot % 180 !== 0;
  const iw = sideways ? RH : RW, ih = sideways ? RW : RH;
  const light = edit?.light ?? 0; const fx = lensFx(edit?.filter);
  return (
    <View onLayout={width ? undefined : e => { const w = e.nativeEvent.layout.width; if (Math.abs(w - (box?.w ?? 0)) > 0.5) setBox({ w, h: 0 }); }}
      style={[{ width: width ?? '100%', height: H || undefined, aspectRatio: H ? undefined : shownA, borderRadius: radius, overflow: 'hidden', backgroundColor: '#0E1838' }, style]}>
      {W ? (<SlowZoom on={!!fx.zoom}>
        <View style={{ position: 'absolute', left, top, width: RW, height: RH, transform: edit?.flip ? [{ scaleX: -1 }] : [] }}>
          <View style={{ position: 'absolute', left: (RW - iw) / 2, top: (RH - ih) / 2, width: iw, height: ih, transform: rot ? [{ rotate: `${rot}deg` }] : [] }}>
            {kind === 'video' ? <Vid uri={uri} play={play} /> : <>
              <Image source={{ uri }} style={StyleSheet.absoluteFill} resizeMode="stretch" blurRadius={fx.blur} accessibilityIgnoresInvertColors />
              {fx.portrait ? <View pointerEvents="none" style={{ position: 'absolute', left: iw * PORTRAIT_WINDOW.left, top: ih * PORTRAIT_WINDOW.top, width: iw * PORTRAIT_WINDOW.width, height: ih * PORTRAIT_WINDOW.height, borderRadius: iw, overflow: 'hidden' }}>
                <Image source={{ uri }} style={{ position: 'absolute', left: -iw * PORTRAIT_WINDOW.left, top: -ih * PORTRAIT_WINDOW.top, width: iw, height: ih }} resizeMode="stretch" accessibilityIgnoresInvertColors />
              </View> : null}</>}
          </View>
        </View></SlowZoom>) : null}
      {edit?.filter ? <LensOverlay lens={edit.filter} /> : null}
      {light ? <View pointerEvents="none" style={[StyleSheet.absoluteFill, { backgroundColor: light > 0 ? `rgba(255,255,255,${light * 0.8})` : `rgba(0,0,0,${-light * 0.9})` }]} /> : null}
      {children}
    </View>
  );
}
