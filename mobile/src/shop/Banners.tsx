// The shop's banners as people see them: swipes on top, a line, a card between products, the footer, the side of a wide page, full screen once a day (server: shop_banners.py, all OFF).
// Nothing to show: nothing is drawn. "Sponsored" stands on everything paid. What moves has Stop, and stays still when the phone or the person wants less movement.
import { rowAt, pageX } from '../lib/rtl';
import { usePageWindow } from '../lib/pageWidth';
import { vfs, vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import React, { useEffect, useRef, useState } from 'react';
import { AppState, Dimensions, Image, Platform, Pressable, ScrollView, Text, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { useFocusEffect } from '@react-navigation/native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Btn, Chip } from '../components/UI';
import { VideoClip } from '../components/VideoClip';
import { online } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { deviceId } from '../lib/device';
import { openLink } from '../lib/guard';
import { MoModal, useMotion } from '../lib/motion';
import { picture } from '../lib/picture';
import { track } from '../lib/promoEvents';
import { screenKind } from '../lib/promoLook';
import { showUrl } from '../lib/showUrl';
import { C, S, T } from '../theme/tokens';
import { ban } from './bannerApi';
import { next, partOf, tone, without, type Banner, type Page, type Place } from './bannerRules';

const HIGH: Record<Place['size'], number> = { wide: 132, card: 132, slim: 68, line: 68, tall: 300, full: 0 };
const said = new Set<string>();      // counted once for each time the server gave it

export function useShopBanners(page: Page, o: { kind?: string | null; q?: string; pin?: string | null; hood?: string | null } = {}, ask = true) {
  const on = useSwitch(partOf(page)), [ps, setPs] = useState<Place[]>([]), [gone, setGone] = useState<string[]>([]); const n = useRef(0);
  useFocusEffect(React.useCallback(() => {
    if (!on || !ask || !online()) { setPs([]); return; } const me = ++n.current;
    const t = setTimeout(async () => { const w = Dimensions.get('window'); try { const r = await ban.shown(page, { ...o, device: screenKind(Platform.OS, Math.min(w.width, w.height), w.width), deviceId: await deviceId() }); if (me === n.current) { said.clear(); setPs(r.places); } } catch { if (me === n.current) setPs([]); } }, o.q ? 700 : 0);      // no banner is no fault
    return () => { clearTimeout(t); n.current++; };
  }, [on, ask, page, o.kind, o.q, o.pin, o.hood]));
  const hide = (b: Banner, brand?: boolean) => { track(b.id, b.version, 'hide'); setGone(g => [...g, brand ? b.brand.id : b.id]); if (brand) ban.setMe({ hide: b.brand.id }).catch(() => {}); };
  return { places: without(ps, gone), hide };
}

const label = (b: Banner) => b.labelText ?? (b.sponsored ? $t('app.shop.ban.sponsored', 'Sponsored') : 'LoopVib');
const open = (b: Banner) => { track(b.id, b.version, 'click'); openLink(b.cta?.deepLink ?? b.cta?.url); };

function One({ b, size, w, on, hide }: { b: Banner; size: Place['size']; w: number | '100%'; on: boolean; hide: (b: Banner, brand?: boolean) => void }) {
  const [more, setMore] = useState(false), [play, setPlay] = useState(b.plays); const low = size === 'slim' || size === 'line', tall = size === 'tall'; const [c1, c2] = tone(b.tone); const src = showUrl(b.media?.url), video = b.media?.kind === 'video';
  useEffect(() => { const k = `${b.id}:${b.version}`; if (on && !said.has(k)) { said.add(k); track(b.id, b.version, 'render', { surface: 'shop' }); } }, [on, b.id, b.version]);
  const art = src ? (video ? (play && on ? <View style={{ flex: 1 }}><VideoClip uri={src} h={tall ? 170 : HIGH[size]} once muted localSound onEnd={() => { track(b.id, b.version, 'complete'); setPlay(false); }} /></View> : <Pressable accessibilityRole="button" accessibilityLabel={$t('app.shop.ban.play', 'Play the video')} onPress={() => setPlay(true)} style={{ flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(0,0,0,.3)' }}><Text style={{ color: '#FFFFFF', fontWeight: '800' }}>{$t('app.shop.ban.watch', 'Watch')}</Text></Pressable>)
    : <Image source={{ uri: picture(src, 400) }} resizeMode="cover" style={{ flex: 1 }} accessible={false} />) : null;
  return <View style={{ width: w }}><LinearGradient colors={[c1, c2]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={{ borderRadius: 18, overflow: 'hidden', minHeight: HIGH[size], flexDirection: tall ? 'column' : 'row' }}>
    <View style={{ flex: tall ? undefined : 1, padding: low ? 10 : 14, justifyContent: 'center' }}>
      <Pressable onPress={() => open(b)} accessibilityRole="link" accessibilityLabel={`${label(b)}. ${b.title}. ${b.text}`} style={{ minHeight: 44, justifyContent: 'center', gap: 3 }}>
        <Text numberOfLines={low ? 1 : 2} style={{ color: '#FFFFFF', fontWeight: '800', fontSize: low ? 15 : tall ? 22 : 18 }}>{b.title}</Text>
        {b.text && !low ? <Text numberOfLines={2} style={{ color: '#FFFFFF', fontSize: vfs(13) }}>{b.text}</Text> : null}</Pressable>
      <Pressable onPress={() => setMore(m => !m)} accessibilityRole="button" accessibilityState={{ expanded: more }} accessibilityLabel={`${label(b)}, ${$t('app.shop.ban.more', 'hide it or see why')}`} hitSlop={10} style={{ alignSelf: 'flex-start', marginTop: 4, backgroundColor: 'rgba(0,0,0,.45)', borderRadius: 99, paddingHorizontal: vsp(10), paddingVertical: vsp(3) }}><Text style={{ color: '#FFFFFF', fontWeight: '700', fontSize: vfs(12) }}>{label(b)}</Text></Pressable></View>
    {art ? <View style={tall ? { height: 170 } : { width: low ? 84 : '38%' }}>{art}</View> : null}</LinearGradient>
    {more ? <View style={{ paddingVertical: S.sm, gap: 6 }}>{b.why.map(x => <Text key={x} style={T.small}>{x}</Text>)}<View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Chip label={$t('app.shop.ban.hide', 'Hide')} onPress={() => hide(b)} /><Chip label={$t('app.shop.ban.hide_brand', 'Never from {n}').replace('{n}', b.brand.name)} onPress={() => hide(b, true)} /></View></View> : null}</View>;
}

/** One place: its banners next to each other, with dots; a moving one goes on by itself until somebody touches it or taps Stop. */
export function BannerPlace({ p, hide }: { p: Place; hide: (b: Banner, brand?: boolean) => void }) {
  const still = !useMotion('glow.promo_banner'); const [w, setW] = useState(0), [at, setAt] = useState(0), [stop, setStop] = useState(false); const sc = useRef<any>(null); const n = p.items.length, i = Math.min(at, n - 1); const runs = n > 1 && !stop && !still && p.items.some(b => b.moving);
  useEffect(() => { if (!runs || !w) return; const t = setInterval(() => { if (AppState.currentState === 'active') setAt(a => { const k = next(a, n); sc.current?.scrollTo({ x: pageX(k, w, n), animated: !still }); return k; }); }, 6000); return () => clearInterval(t); }, [runs, w, n]);
  if (!n) return null;
  return <View style={{ marginBottom: S.md }} onLayout={e => setW(Math.floor(e.nativeEvent.layout.width))}>
    {n === 1 ? <One b={p.items[0]} size={p.size} w="100%" on hide={hide} /> : w ? <><ScrollView ref={sc} horizontal pagingEnabled showsHorizontalScrollIndicator={false} onScrollBeginDrag={() => setStop(true)} scrollEventThrottle={64} onScroll={e => { const k = Math.round(rowAt(e.nativeEvent) / w); if (stop || still || !p.items.some(b => b.moving)) setAt(k); }}>{p.items.map((b, k) => <One key={b.id} b={b} size={p.size} w={w} on={k === i} hide={hide} />)}</ScrollView>
      <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 6, marginTop: 6 }}>{p.items.map((b, k) => <Pressable key={b.id} accessibilityRole="button" accessibilityLabel={$t('app.shop.ban.n_of', '{a} of {b}').replace('{a}', String(k + 1)).replace('{b}', String(n))} accessibilityState={{ selected: k === i }} hitSlop={{ top: 16, bottom: 16, left: 3, right: 3 }} onPress={() => { setStop(true); setAt(k); sc.current?.scrollTo({ x: pageX(k, w, n), animated: !still }); }} style={{ width: k === i ? 20 : 8, height: 8, borderRadius: 4, backgroundColor: k === i ? C.violet : C.line }} />)}
        {runs ? <Pressable onPress={() => setStop(true)} accessibilityRole="button" hitSlop={12} style={{ position: 'absolute', right: 0, minHeight: 44, justifyContent: 'center' }}><Text style={[T.small, { color: linkInk(), fontWeight: '700' }]}>{$t('app.shop.ban.stop', 'Stop')}</Text></Pressable> : null}</View></> : <View style={{ height: HIGH[p.size] }} />}</View>;
}

/** All places of a page. `pos`: only those that stand after that many parts of the page. */
export function ShopBanners({ page, kind, q, pin, pos }: { page: Page; kind?: string | null; q?: string; pin?: string | null; pos?: number }) {
  const wide = usePageWindow().width >= 960; const { places, hide } = useShopBanners(page, { kind, q, pin }, page !== 'side' || wide);
  return <>{places.filter(p => p.size !== 'full' && (pos === undefined || p.pos === pos)).map(p => <BannerPlace key={p.id} p={p} hide={hide} />)}</>;
}

/** Full screen when the shop opens: ours only, once a day, with Close in the first moment. */
export function OpeningBanner({ pin }: { pin?: string | null }) {
  const { places } = useShopBanners('open', { pin }); const [shut, setShut] = useState(false); const top = useSafeAreaInsets(); const b = places[0]?.items[0];
  useEffect(() => { if (b) track(b.id, b.version, 'render', { surface: 'shop' }); }, [b?.id]);
  if (!b || shut) return null; const [c1, c2] = tone(b.tone), src = b.media?.kind === 'image' ? showUrl(b.media.url) : null; const close = () => { track(b.id, b.version, 'close'); setShut(true); };
  return <MoModal visible transparent={false} animationType="none" onRequestClose={close}><LinearGradient colors={[c1, c2]} style={{ flex: 1, paddingTop: top.top + S.md, paddingBottom: top.bottom + S.lg, paddingHorizontal: S.lg }}>
    <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}><Text style={{ flexShrink: 1, color: '#FFFFFF', fontWeight: '700' }}>{label(b)}</Text><Pressable onPress={close} accessibilityRole="button" style={{ minHeight: 44, paddingHorizontal: vsp(18), borderRadius: 22, justifyContent: 'center', backgroundColor: 'rgba(0,0,0,.45)' }}><Text style={{ color: '#FFFFFF', fontWeight: '800' }}>{$t('app.shop.ban.close', 'Close')}</Text></Pressable></View>
    <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', gap: S.lg }}><Text accessibilityRole="header" style={{ color: '#FFFFFF', fontWeight: '800', fontSize: vfs(30), textAlign: 'center' }}>{b.title}</Text>{src ? <Image source={{ uri: picture(src, 800) }} resizeMode="contain" accessible={false} style={{ width: '100%', maxWidth: 420, height: '50%', borderRadius: 24 }} /> : null}{b.text ? <Text style={{ color: '#FFFFFF', fontSize: vfs(16), textAlign: 'center' }}>{b.text}</Text> : null}</View>
    {b.cta ? <Btn title={b.cta.label} onPress={() => { setShut(true); open(b); }} /> : null}</LinearGradient></MoModal>;
}
