// How an own promotion looks inside its card: story (timed pages), carousel (swipe), short video or Drift (tall), flash card.
import { rowAt } from '../lib/rtl';
import { vfs, vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, Image, ScrollView } from 'react-native';
import { useSession } from '../lib/api';
import { useReduceMotion } from '../lib/motion';
import { fullUrl, type Look, subsEdit, type PromoFrame } from '../lib/promoLook';
import { VideoClip } from './VideoClip';

const STORY_MS = 5000;
export function PromoLook({ look, frames, at, setAt, subs }: { /** lines for the one video of a short video, Drift or flash card */ subs?: unknown; look: Look; frames: PromoFrame[]; at: number; setAt: (i: number) => void }) {
  const api = useSession(s => s.apiUrl); const still = useReduceMotion(); const [w, setW] = useState(0); const n = frames.length; const f = frames[at] ?? frames[0];
  const [held, setHeld] = useState(false);
  useEffect(() => { if (look !== 'story' || still || held || at >= n - 1) return; const t = setTimeout(() => setAt(at + 1), STORY_MS); return () => clearTimeout(t); }, [look, at, still, held, n]);
  const h = look === 'carousel' ? 220 : look === 'blink' ? 200 : 400;
  const pic = (x: PromoFrame, live: boolean) => x.kind === 'video' ? <VideoClip uri={fullUrl(x.url, api)} h={h} active={live} localSound={live} ctlTop={n > 1 ? 34 : 14} edit={look === 'tall' || look === 'blink' ? subsEdit(subs) : undefined} />
    : <Image source={{ uri: fullUrl(x.url, api) }} style={{ width: '100%', height: h }} resizeMode="cover" accessible={!!x.alt} accessibilityLabel={x.alt || undefined} />;
  const words = (x: PromoFrame) => x.title || x.text ? <View pointerEvents="none" style={{ position: 'absolute', left: 0, right: 0, bottom: 0, padding: vsp(12), backgroundColor: 'rgba(0,0,0,0.82)' }}>
    {x.title ? <Text style={{ color: '#FFFFFF', fontWeight: '700', fontSize: vfs(16) }}>{x.title}</Text> : null}{x.text ? <Text style={{ color: '#FFFFFF', fontSize: vfs(13), marginTop: 2 }}>{x.text}</Text> : null}</View> : null;
  const step = (d: number) => setAt(Math.max(0, Math.min(n - 1, at + d)));
  return <View onLayout={e => setW(e.nativeEvent.layout.width)} style={{ borderRadius: 14, overflow: 'hidden', marginTop: 10, height: h, backgroundColor: '#000000' }}>
    {look === 'carousel' ? (w ? <ScrollView horizontal pagingEnabled showsHorizontalScrollIndicator={false} onMomentumScrollEnd={e => setAt(Math.round(rowAt(e.nativeEvent) / w))}>
      {frames.map((x, i) => <View key={x.url + i} style={{ width: w, height: h }}>{pic(x, i === at)}{words(x)}</View>)}</ScrollView> : null)
      : <>{pic(f, true)}{words(f)}</>}
    {look === 'story' ? <View style={{ position: 'absolute', top: f.kind === 'video' ? 80 : 0 /* the speaker stays free */, left: 0, right: 0, bottom: 0, flexDirection: 'row' }}>
      <Pressable style={{ flex: 1 }} onPress={() => step(-1)} onPressIn={() => setHeld(true)} onPressOut={() => setHeld(false)} accessibilityRole="button" accessibilityLabel={$t('app.components.PromoLooks.back', 'Previous page')} />
      <Pressable style={{ flex: 2 }} onPress={() => step(1)} onPressIn={() => setHeld(true)} onPressOut={() => setHeld(false)} accessibilityRole="button" accessibilityLabel={$t('app.components.PromoLooks.next', 'Next page')} /></View> : null}
    {n > 1 ? <View pointerEvents="none" style={{ position: 'absolute', top: 8, left: 8, right: 8, flexDirection: 'row', gap: 4, padding: vsp(5), borderRadius: 8, backgroundColor: 'rgba(0,0,0,0.6)' }}>
      {frames.map((_, i) => <View key={i} style={{ flex: 1, height: 3, borderRadius: 2, backgroundColor: (look === 'story' ? i <= at : i === at) ? '#FFFFFF' : 'rgba(255,255,255,0.4)' }} />)}</View> : null}
  </View>;
}
