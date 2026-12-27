// Guided tours and how-to videos (owner 19 Dec; server switch appTour, OFF; backend/app/app_tours.py).
//  <TourSpot id="ads.new">…</TourSpot>   marks a real button a step can point at (measured on screen)
//  <TourHost module="ads" />             on a person's first visit: 3–5 steps with Skip / Next / Don't show again
//  <HowItWorks module="ads" />           a "How it works" row, shown only once the admin has uploaded a video
// A step whose button is not on the screen shows as a card in the middle. Nothing shows while the switch is off.
import { topEdge } from '../lib/topEdge';
import { useOneSound } from '../lib/oneSound';
import { startsMuted } from '../lib/sound';
import { VideoControls } from './VideoControls';
import React, { useEffect, useRef, useState } from 'react';
import { Pressable, StyleSheet, Text, View, useWindowDimensions, type StyleProp, type ViewStyle } from 'react-native';
import { useVideoPlayer, VideoView } from 'expo-video';
import { call } from '../lib/api';
import { t as $t, useFeature, useShownLang } from '../lib/config';
import { showUrl } from '../lib/showUrl';
import { C, LOOK, T } from '../theme/tokens';
import { Icon } from './Icon';
import { MoModal } from '../lib/motion';
import { moduleOfRoute } from '../lib/tourRoutes';
import { claim, quiet, release, useRoute } from '../lib/guard';
import { create } from 'zustand';

type Step = { spot: string; title: string; text: string };
export type TourData = { show: boolean; steps?: Step[]; video?: string | null; name?: string };
type Box = { x: number; y: number; w: number; h: number };
const spots = new Map<string, () => Promise<Box | null>>();
const K = 'app.components.Tour.';

/** The tour for a module, read once per screen visit; null while loading or when the switch is off. */
export function useTour(module: string): [TourData | null, () => void] {
  const on = useFeature('appTour'); const lang = useShownLang(); const [d, setD] = useState<TourData | null>(null); const [n, setN] = useState(0);
  useEffect(() => { if (!on) { setD(null); return; } let live = true; call<TourData>('GET', `/tours/${module}?lang=${lang}`).then(x => { if (live) setD(x); }).catch(() => {}); return () => { live = false; }; }, [on, module, lang, n]);
  return [d, () => setN(x => x + 1)];
}

export function TourSpot({ id, children, style }: { id: string; children: React.ReactNode; style?: StyleProp<ViewStyle> }) {
  const ref = useRef<any>(null);
  useEffect(() => { const f = () => new Promise<Box | null>(ok => ref.current ? ref.current.measureInWindow((x: number, y: number, w: number, h: number) => ok(w ? { x, y, w, h } : null)) : ok(null));
    spots.set(id, f); return () => { if (spots.get(id) === f) spots.delete(id); }; }, [id]);
  return <View ref={ref} collapsable={false} style={style}>{children}</View>;
}

export function TourHost({ module }: { module: string }) {
  const [d] = useTour(module); const [i, setI] = useState(0); const [box, setBox] = useState<Box | null>(null); const [gone, setGone] = useState(false);
  const { width, height } = useWindowDimensions(); const steps = d?.steps ?? []; const s = steps[i];
  // One layer at a time (lib/guard): the tips come last. They wait until a notice is closed and never lie over a call, a sign-in or a payment.
  const overlay = useRoute(x => x.overlay), want = !!d?.show && !gone && !!s && !quiet(), mine = want && overlay === 'tour'; const [ready, setReady] = useState(false);
  useEffect(() => { if (!want) release('tour'); else if (overlay === null) claim('tour'); }, [want, overlay]); useEffect(() => () => release('tour'), []);
  // The button is looked up first, then the card appears beside it: it no longer opens in the middle and jumps.
  useEffect(() => { if (!mine) { setReady(false); return; } let live = true; const at = (b: Box | null) => { if (live) { setBox(b); setReady(true); } }; const f = s?.spot ? spots.get(s.spot) : undefined; if (f) f().then(at, () => at(null)); else at(null); return () => { live = false; }; }, [mine, s?.spot, i]);
  if (!mine || !ready || !s) return null;
  const end = (never = false) => { setGone(true); call('POST', `/tours/${module}/seen`).catch(() => {}); if (never) call('PUT', '/me/tours', { off: true }).catch(() => {}); };
  const below = box ? box.y + box.h + 12 < height * 0.6 : true; const top = box ? (below ? box.y + box.h + 12 : Math.max(16, box.y - 190)) : height * 0.32;
  return <MoModal transparent animationType="fade" visible onRequestClose={() => end()}>
    <View style={{ flex: 1, backgroundColor: 'rgba(14,12,30,0.55)' }}>
      {box ? <View pointerEvents="none" style={{ position: 'absolute', left: box.x - 6, top: box.y - 6, width: box.w + 12, height: box.h + 12, borderRadius: 14, borderWidth: 2, borderColor: '#fff' }} /> : null}
      <View accessibilityViewIsModal style={{ position: 'absolute', left: 16, width: Math.min(width - 32, 420), top, backgroundColor: C.surface, borderRadius: LOOK.cardRadius, padding: LOOK.cardPad + 4, borderWidth: LOOK.border, borderColor: C.line }}>
        <Text style={[T.tiny, { color: C.inkSoft }]}>{`${i + 1} / ${steps.length}`}</Text>
        <Text accessibilityRole="header" style={[T.h3 ?? T.body, { color: C.ink, fontWeight: '800', marginTop: 2 }]}>{s.title}</Text>
        <Text style={[T.body, { color: C.ink, marginTop: 4 }]}>{s.text}</Text>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: LOOK.rowGap, marginTop: 12 }}>
          <Pressable accessibilityRole="button" onPress={() => end(true)} hitSlop={8} style={{ minHeight: 44, justifyContent: 'center', paddingHorizontal: 6, marginLeft: -6 }}><Text style={[T.small, { color: C.inkSoft }]}>{$t(K + 'never', 'Don’t show again')}</Text></Pressable>
          <View style={{ flex: 1 }} />
          <Pressable accessibilityRole="button" onPress={() => end()} hitSlop={8} style={{ minHeight: 44, justifyContent: 'center', paddingHorizontal: 12 }}><Text style={[T.small, { color: C.ink, fontWeight: '700' }]}>{$t(K + 'skip', 'Skip')}</Text></Pressable>
          <Pressable accessibilityRole="button" onPress={() => (i + 1 < steps.length ? setI(i + 1) : end())} hitSlop={8} style={{ minHeight: 44, justifyContent: 'center', paddingHorizontal: 16, borderRadius: 999, backgroundColor: '#2F6BFF' }}>
            <Text style={[T.small, { color: '#fff', fontWeight: '800' }]}>{i + 1 < steps.length ? $t(K + 'next', 'Next') : $t(K + 'done', 'Done')}</Text></Pressable>
        </View>
      </View>
    </View>
  </MoModal>;
}

function Player({ url, onClose }: { url: string; onClose: () => void }) {
  const player = useVideoPlayer(showUrl(url) ?? '', p => { p.muted = startsMuted(); p.play(); }); useOneSound(player);
  return <MoModal animationType="slide" visible onRequestClose={onClose}><View style={{ flex: 1, backgroundColor: '#000', justifyContent: 'center' }}>
    <View style={{ width: '100%', aspectRatio: 9 / 16, maxHeight: '90%' }}><VideoView player={player} style={StyleSheet.absoluteFill} nativeControls={false} contentFit="contain" /><VideoControls player={player} speeds={false} /></View>
    <Pressable accessibilityRole="button" accessibilityLabel={$t(K + 'close', 'Close')} onPress={onClose} style={{ position: 'absolute', top: topEdge(48), right: 16, width: 44, height: 44, borderRadius: 22, backgroundColor: 'rgba(255,255,255,0.2)', alignItems: 'center', justifyContent: 'center' }}><Icon name="close" size={22} color="#fff" /></Pressable>
  </View></MoModal>;
}

/** "How it works" for a module: hidden until the admin has uploaded a video for it. */
export function HowItWorks({ module, data }: { module: string; data?: TourData | null }) {
  const [own] = useTour(module); const d = data === undefined ? own : data; const [open, setOpen] = useState(false);
  if (!d?.video) return null;
  return <>
    <Pressable accessibilityRole="button" onPress={() => setOpen(true)} style={{ flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: LOOK.listRow, paddingHorizontal: LOOK.cardPad, backgroundColor: C.surface, borderRadius: LOOK.cardRadius, borderWidth: LOOK.border, borderColor: C.line, marginBottom: LOOK.rowGap }}>
      <Icon name="play" size={LOOK.icon} color="#2F6BFF" /><View style={{ flex: 1 }}><Text style={[T.body, { color: C.ink, fontWeight: '700' }]}>{$t(K + 'how', 'How it works')}</Text>{d.name ? <Text style={[T.small, { color: C.inkSoft }]}>{d.name}</Text> : null}</View>
      <Icon name="chevron" size={20} color={C.inkSoft} /></Pressable>
    {open ? <Player url={d.video} onClose={() => setOpen(false)} /> : null}
  </>;
}

export { TOUR_MODULES, moduleOfRoute, moduleOfStore } from '../lib/tourRoutes';
/** One host for the whole app (App.tsx): follows the current screen, so no screen needs its own TourHost. */
const useOver = create<{ route: string | null; m: string | null }>(() => ({ route: null, m: null }));
/** A screen that belongs to another module than its route name says (a food store inside Shop) tells the one host which tour to show. */
export function useTourModule(route: string | null, m: string | null) { useEffect(() => { if (!route || !m) return; useOver.setState({ route, m }); return () => { if (useOver.getState().route === route) useOver.setState({ route: null, m: null }); }; }, [route, m]); }
export function RouteTour({ route }: { route: string | null }) { const on = useFeature('appTour'); const o = useOver(); const m = o.route && o.route === route ? o.m : moduleOfRoute(route); return on && m ? <TourHost key={m} module={m} /> : null; }
