// APPEAR-2: Hush chat wallpapers — plain, colour, gradient, photo, dark and filter presets (admin-curated in
// /app-config → appearance.wallpapers) plus a personal photo. Only you see your wallpaper; it never changes the chat for others.
import React, { useEffect, useState } from 'react';
import { AppState, View, Image, Pressable, Text, StyleSheet } from 'react-native';
import { useVideoPlayer, VideoView } from 'expo-video';
import { batteryLow, onBatteryChange, watchBattery } from '../lib/lowBattery';
import { LinearGradient } from 'expo-linear-gradient';
import { t as $t, useConfig, useSwitch, Wallpaper as WP } from '../lib/config';
import { pickMany } from '../lib/media';
import { uploadMedia } from '../lib/uploads';
import { chat, Conv } from './useChat';
import { absUrl } from './media';
import { CC } from './theme';
import { ct } from './ui';
import { wallVeil } from '../theme/wallVeil';
import { isDark } from '../theme/appearance';
import { Ev } from '../lib/motionEvent';
import { useReduceMotion } from '../lib/motion';
import { clipSource } from '../lib/showUrl';

const presetOf = (value?: string | null): WP | undefined => {
  if (!value?.startsWith('preset:')) return undefined;
  return useConfig.getState().cfg.appearance?.wallpapers?.presets?.find(p => p.id === value.slice(7));
};

/** Full-bleed background behind the messages. Renders nothing for "plain" or no choice. */
export function Wallpaper({ value, url, mod = 'chat', sample }: { value?: string | null; url?: string | null; mod?: 'social' | 'chat'; /** a small picture in the picker: the true colours */ sample?: boolean }) {
  const body = <WallBody value={value} url={url} />; const on = useConfig(s => s.cfg.appearance?.wallpapers?.enabled === true);
  if (!on || sample || !value || value === 'none') return body;
  const p = presetOf(value); if (value.startsWith('preset:') && (!p || p.kind === 'plain')) return body;
  const colors = value.startsWith('color:') ? [value.slice(6)] : p?.kind === 'gradient' ? p.colors ?? [] : p?.color ? [p.color] : null;
  const veil = colors || mod === 'social' ? wallVeil(colors, isDark(mod)) : null;      // a photo behind a chat stays as it is: its bubbles have their own ground
  return <>{body}{veil ? <View pointerEvents="none" style={[StyleSheet.absoluteFill, { backgroundColor: veil }]} /> : null}</>;
}
function WallBody({ value, url }: { value?: string | null; url?: string | null }) {
  const on = useConfig(s => s.cfg.appearance?.wallpapers?.enabled === true);   // R114 port: missing = OFF (strict)
  if (!on || !value) return null;
  if (value.startsWith('color:')) return <View pointerEvents="none" style={[StyleSheet.absoluteFill, { backgroundColor: value.slice(6) }]} />;
  if (value.startsWith('video:')) return url ? <MovingWall url={url} /> : null;
  if (value.startsWith('personal:')) return url ? <Image pointerEvents="none" source={{ uri: absUrl(url) }} style={StyleSheet.absoluteFill} resizeMode="cover" accessibilityIgnoresInvertColors /> : null;
  const p = presetOf(value);
  if (!p || p.kind === 'plain') return null;
  if (p.kind === 'gradient' && p.colors) return <LinearGradient pointerEvents="none" colors={p.colors as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={StyleSheet.absoluteFill} />;
  if ((p.kind === 'color' || p.kind === 'dark') && p.color) return <View pointerEvents="none" style={[StyleSheet.absoluteFill, { backgroundColor: p.color }]} />;
  if ((p.kind === 'photo' || p.kind === 'filter') && p.image) return (
    <View pointerEvents="none" style={StyleSheet.absoluteFill}>
      <Image source={{ uri: absUrl(p.image) }} style={StyleSheet.absoluteFill} resizeMode="cover" accessibilityIgnoresInvertColors />
      {p.kind === 'filter' && p.tint ? <View style={[StyleSheet.absoluteFill, { backgroundColor: p.tint, opacity: p.tintOpacity ?? 0.3 }]} /> : null}
    </View>);
  return null;
}

/** movingWallpaper (OFF): my own film of up to 10 seconds, without sound. It stands still when the battery is low, when the phone asks for less motion, and while the app is away. */
function MovingWall({ url }: { url: string }) {
  const on = useSwitch('movingWallpaper'), calm = useReduceMotion(); const [go, setGo] = useState(() => !batteryLow()); const player = useVideoPlayer(clipSource(absUrl(url)!), p => { p.loop = true; p.muted = true; });
  useEffect(() => { watchBattery(Number(useConfig.getState().cfg.limits?.lowBatteryPct) || 20); const see = () => setGo(!batteryLow() && AppState.currentState === 'active'); see(); const off = onBatteryChange(see), a = AppState.addEventListener('change', see); return () => { off(); a.remove(); }; }, []);
  useEffect(() => { try { if (on && go && !calm) player.play(); else player.pause(); } catch {} }, [on, go, calm, player]);
  return on ? <View pointerEvents="none" style={StyleSheet.absoluteFill} accessibilityElementsHidden importantForAccessibility="no-hide-descendants"><VideoView player={player} style={StyleSheet.absoluteFill} contentFit="cover" nativeControls={false} /></View> : null;
}

function Swatch({ value, active, label, onPress }: { value: string; active: boolean; label: string; onPress: () => void }) {
  return (
    <Ev motionKey="both.wallpaper_pick" kind="pop" when={active} trigger={active}><Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={`Wallpaper ${label}`} accessibilityState={{ selected: active }}
      style={{ width: 48, height: 64, borderRadius: 12, overflow: 'hidden', borderWidth: active ? 3 : 1, borderColor: active ? CC.sun : CC.line, backgroundColor: CC.surface }}>
      <Wallpaper value={value} sample />
      {value === 'none' || presetOf(value)?.kind === 'plain' ? <Text style={[ct.tiny, { textAlign: 'center', marginTop: 24 }]}>{$t("app.chat.Wallpaper.plain", "Plain")}</Text> : null}
    </Pressable></Ev>);
}

const COLORS = ['#EAF4F4', '#FFF4E0', '#F3E8FF', '#E3F2FD', '#1B2C33'];

/** Settings → Appearance → Glow home background: presets + colours + a photo kept on this device. */
export function HomeWallpaperPicker() {
  const w = useConfig(s => s.cfg.appearance?.wallpapers);
  const { useHomeWallpaper } = require('../theme/homeWallpaper');
  const cur: string = useHomeWallpaper((x: any) => x.value); const set: (v: string) => void = useHomeWallpaper((x: any) => x.set);
  if (w?.enabled !== true || w.home !== true) return null;   // R114 port: missing = OFF (strict)
  const allow = (k: string) => (w?.kinds ?? {})[k] !== false;
  const photo = async () => { try { const [f] = await pickMany('gallery', { allow: 'images', max: 1 }); if (f) set(`personal:${f.uri}`); } catch {} };
  return (
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: 8 }}>
      <Swatch value="none" label={$t("app.chat.Wallpaper.none", "none")} active={cur === 'none'} onPress={() => set('none')} />
      {(w?.presets ?? []).filter(p => allow(p.kind)).map(p => <Swatch key={p.id} value={`preset:${p.id}`} label={p.name} active={cur === `preset:${p.id}`} onPress={() => set(`preset:${p.id}`)} />)}
      {allow('color') ? COLORS.map(col => <Swatch key={col} value={`color:${col}`} label={col} active={cur === `color:${col}`} onPress={() => set(`color:${col}`)} />) : null}
      {allow('personal') ? <Pressable onPress={photo} accessibilityRole="button" accessibilityLabel={$t("app.chat.Wallpaper.use_my_own_photo", "Use my own photo")}
        style={{ width: 48, height: 64, borderRadius: 12, borderWidth: cur.startsWith('personal:') ? 3 : 1, borderColor: cur.startsWith('personal:') ? CC.sun : CC.line, alignItems: 'center', justifyContent: 'center' }}><Text style={ct.tiny}>{$t("app.chat.Wallpaper.my_photo", "My photo")}</Text></Pressable> : null}
    </View>);
}

/** Chat settings → Wallpaper. Shows only the kinds the admin allows. */
export function WallpaperPicker({ c, patch, show }: { c: Conv; patch: (b: any, ok?: string) => Promise<any>; show: (m: string, e?: boolean) => void }) {
  const w = useConfig(s => s.cfg.appearance?.wallpapers); const film = useSwitch('movingWallpaper');
  if (w?.enabled !== true) return null;   // R114 port: missing = OFF (strict)
  const kinds = w?.kinds ?? {}; const allow = (k: string) => kinds[k] !== false;
  const cur = c.wallpaper ?? 'none';
  const set = (v: string) => patch({ wallpaper: v }, 'Wallpaper changed');
  const moving = async () => {
    try {
      const [f] = await pickMany('gallery', { allow: 'videos', max: 1 }); if (!f) return;
      if ((f.durationSec ?? 0) > 10.5) return show($t('app.chat.Wallpaper.too_long', 'Choose a video of up to 10 seconds.'), true);
      const up = await uploadMedia(f.uri, f.mime, f.name); await chat.patchConv(c.id, { wallpaper: `video:${up.url.split('?')[0]}` }); show($t('app.chat.Wallpaper.changed', 'Wallpaper changed'));
    } catch (e: any) { show(e.message, true); }
  };
  const personal = async () => {
    try {
      const [f] = await pickMany('gallery', { allow: 'images', max: 1 }); if (!f) return;
      const up = await uploadMedia(f.uri, f.mime, f.name);
      await chat.patchConv(c.id, { wallpaper: `personal:${up.url.split('?')[0]}` }); show($t('app.chat.Wallpaper.wallpaper_changed', 'Wallpaper changed'));
    } catch (e: any) { show(e.message, true); }
  };
  return (
    <View>
      <Text style={[ct.tiny, { marginTop: 8 }]}>{$t("app.chat.Wallpaper.wallpaper_only_you_see_it", "WALLPAPER (ONLY YOU SEE IT)")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: 8 }}>
        <Swatch value="none" label={$t("app.chat.Wallpaper.none", "none")} active={cur === 'none'} onPress={() => set('none')} />
        {(w?.presets ?? []).filter(p => allow(p.kind)).map(p => <Swatch key={p.id} value={`preset:${p.id}`} label={p.name} active={cur === `preset:${p.id}`} onPress={() => set(`preset:${p.id}`)} />)}
        {allow('color') ? COLORS.map(col => <Swatch key={col} value={`color:${col}`} label={col} active={cur === `color:${col}`} onPress={() => set(`color:${col}`)} />) : null}
        {allow('personal') ? (
          <Pressable onPress={personal} accessibilityRole="button" accessibilityLabel={$t("app.chat.Wallpaper.use_my_own_photo", "Use my own photo")}
            style={{ width: 48, height: 64, borderRadius: 12, borderWidth: cur.startsWith('personal:') ? 3 : 1, borderColor: cur.startsWith('personal:') ? CC.sun : CC.line, alignItems: 'center', justifyContent: 'center' }}>
            <Text style={ct.tiny}>{$t("app.chat.Wallpaper.my_photo", "My photo")}</Text>
          </Pressable>) : null}
        {film && allow('personal') ? <Pressable onPress={moving} accessibilityRole="button" accessibilityLabel={$t('app.chat.Wallpaper.use_video', 'Use a short video of mine')} style={{ width: 48, height: 64, borderRadius: 12, borderWidth: cur.startsWith('video:') ? 3 : 1, borderColor: cur.startsWith('video:') ? CC.sun : CC.line, alignItems: 'center', justifyContent: 'center' }}><Text style={[ct.tiny, { textAlign: 'center' }]}>{$t('app.chat.Wallpaper.my_video', 'My video')}</Text></Pressable> : null}
      </View>
      {film ? <Text style={[ct.small, { marginBottom: 8 }]}>{$t('app.chat.Wallpaper.video_note', 'Up to 10 seconds, without sound. It stands still when the battery is low.')}</Text> : null}
    </View>);
}
