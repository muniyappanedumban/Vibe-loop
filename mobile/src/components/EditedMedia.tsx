// Renders a photo or video with its Darkroom edit (size/crop, rotate, flip, filter, light) without touching the file.
// Used by the editor preview, the media tray, feed cards and post detail, so everyone sees the same frame.
import { useOneSound, useScreenFocused } from '../lib/oneSound';
import React, { useState } from 'react';
import { clipSource } from '../lib/showUrl';
import { View, StyleSheet, ViewStyle } from 'react-native';
import { useVideoPlayer, VideoView } from 'expo-video';
import { LensOverlay } from './Lens';
import { LookBox, LookPic, useLook } from './TrueLook';
import type { ApiEdit } from '../lib/media';
import { lensFx, PORTRAIT_WINDOW } from '../lib/lensFx';
import { SlowZoom } from './SlowZoom';


/** Behind another screen the player is let go (released), not only paused: kept players filled the phone's memory (owner 20 Dec, realme). */
function Vid(p: { uri: string; play?: boolean; sound?: boolean; soft?: boolean }) { return useScreenFocused() ? <VidOn {...p} /> : <View style={[StyleSheet.absoluteFill, { backgroundColor: '#000' }]} />; }
function VidOn({ uri, play, sound, soft }: { uri: string; play?: boolean; sound?: boolean; soft?: boolean }) {
  const player = useVideoPlayer(clipSource(uri), p => { p.loop = true; p.muted = !sound; if (play) p.play(); });      // silent unless asked (thumbnails, lists)
  useOneSound(player);   // one sound app-wide, stops behind other screens
  React.useEffect(() => { try { player.muted = !sound; } catch {} }, [player, sound]);
  return <VideoView player={player} style={StyleSheet.absoluteFill} surfaceType={soft ? 'textureView' : 'surfaceView'} contentFit="fill" nativeControls={false} />;
}

/** `width` fixes the frame width; height follows the edited aspect (or `height` when given, e.g. fixed feed tiles). */
export function EditedMedia({ uri, kind = 'image', edit, width, height, srcAr: srcAr0, minAr, radius = 0, play, sound, style, children }: {
  uri: string; kind?: 'image' | 'video'; edit?: ApiEdit | null; width?: number; height?: number; srcAr?: number; minAr?: number; radius?: number; play?: boolean; sound?: boolean; style?: ViewStyle; children?: React.ReactNode;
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
  const light = edit?.light ?? 0; const fx = lensFx(edit?.filter); const soft = !!useLook(edit?.filter);   // soft: a video that is recoloured is drawn in the page, not behind it
  return (
    <View onLayout={width ? undefined : e => { const w = e.nativeEvent.layout.width; if (Math.abs(w - (box?.w ?? 0)) > 0.5) setBox({ w, h: 0 }); }}
      style={[{ width: width ?? '100%', height: H || undefined, aspectRatio: H ? undefined : shownA, borderRadius: radius, overflow: 'hidden', backgroundColor: '#0E1838' }, style]}>
      {W ? (<SlowZoom on={!!fx.zoom}>
        <View style={{ position: 'absolute', left, top, width: RW, height: RH, transform: edit?.flip ? [{ scaleX: -1 }] : [] }}>
          <View style={{ position: 'absolute', left: (RW - iw) / 2, top: (RH - ih) / 2, width: iw, height: ih, transform: rot ? [{ rotate: `${rot}deg` }] : [] }}>
            {kind === 'video' ? <LookBox lens={edit?.filter}><Vid uri={uri} play={play} sound={sound} soft={soft} /></LookBox> : <>
              <LookPic lens={edit?.filter} source={{ uri }} style={StyleSheet.absoluteFill} resizeMode="stretch" blurRadius={fx.blur} accessibilityIgnoresInvertColors />
              {fx.portrait ? <View pointerEvents="none" style={{ position: 'absolute', left: iw * PORTRAIT_WINDOW.left, top: ih * PORTRAIT_WINDOW.top, width: iw * PORTRAIT_WINDOW.width, height: ih * PORTRAIT_WINDOW.height, borderRadius: iw, overflow: 'hidden' }}>
                <LookPic lens={edit?.filter} source={{ uri }} style={{ position: 'absolute', left: -iw * PORTRAIT_WINDOW.left, top: -ih * PORTRAIT_WINDOW.top, width: iw, height: ih }} resizeMode="stretch" accessibilityIgnoresInvertColors />
              </View> : null}</>}
          </View>
        </View></SlowZoom>) : null}
      {edit?.filter ? <LensOverlay lens={edit.filter} live={false} video={kind === 'video'} /> : null}
      {light ? <View pointerEvents="none" style={[StyleSheet.absoluteFill, { backgroundColor: light > 0 ? `rgba(255,255,255,${light * 0.8})` : `rgba(0,0,0,${-light * 0.9})` }]} /> : null}
      {children}
    </View>
  );
}
