// Renders canvas text/emoji stickers (routes_signature Sticker: kind, value, x, y 0..1, scale, rot, color, photo) on a post's
// first photo. The backend stored them already; nothing drew them. Meme top/bottom text (Memeforge) uses this too.
import React from 'react';
import { View, Text, StyleSheet } from 'react-native';

export type CanvasSticker = { kind: 'emoji' | 'moji' | 'text'; value: string; x: number; y: number; scale?: number; rot?: number; color?: string; photo?: number };

export function CanvasText({ stickers, photo = 0, base = 26 }: { stickers?: CanvasSticker[] | null; photo?: number; base?: number }) {
  const list = (stickers ?? []).filter(s => (s.photo ?? 0) === photo && (s.kind === 'text' || s.kind === 'emoji'));
  if (!list.length) return null;
  return (
    <View pointerEvents="none" style={StyleSheet.absoluteFill}>
      {list.map((s, i) => (
        // lines in the lower half grow upwards from their anchor, so a two-line bottom caption never runs off the photo
        <View key={i} style={[{ position: 'absolute', left: 0, right: 0, alignItems: 'center', transform: [{ rotate: `${s.rot ?? 0}deg` }] },
          s.y > 0.5 ? { bottom: `${(1 - s.y) * 100}%` } : { top: `${s.y * 100}%` }]}>
          <Text style={[st.t, { fontSize: base * (s.scale ?? 1), color: s.color ?? '#FFFFFF', marginLeft: `${(s.x - 0.5) * 200}%` as any }]} numberOfLines={2}>{s.value}</Text>
        </View>))}
    </View>
  );
}
const st = StyleSheet.create({ t: { fontWeight: '900', textAlign: 'center', paddingHorizontal: 12, textShadowColor: '#000', textShadowOffset: { width: 0, height: 0 }, textShadowRadius: 6, letterSpacing: 0.5 } });
