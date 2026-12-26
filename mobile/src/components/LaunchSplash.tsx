// EM-04-027 / EM-04-045 launch content: the admin-set splash for the side you're opening (theme.<module>.splash, checked
// on the server by #360: text ≤ 60, image from /media or https, bg #hex). Shown while the app starts and for a moment
// after; tap to skip. Without a splash it's the look's own background: a dark screen
// between Android's white start window and a light home was a flash at every start (APK 219).
import { vfs, vsp } from '../theme/tokens';
import React from 'react';
import { useTaglines } from './Tagline';
import { Icon } from './Icon';
/** 19 Dec taglines (OFF): the two splash lines under the name */
function SplashLines() { const l = useTaglines('splash'); return l ? <>{l.map(x => x === '{indiaFlag}' ? <View key={x} style={{ marginTop: 6 }} accessibilityLabel={$t("app.components.LaunchSplash.india", "India")}><Icon name="indiaFlag" size={22} color="#fff" /></View> : <Text key={x} style={{ color: '#fff', opacity: 0.85, fontSize: vfs(13), marginTop: 4 }}>{x}</Text>)}</> : null; }   // owner 21 Dec: "{indiaFlag}" line = the flag glyph
import { View, Text, Image, Pressable } from 'react-native';
import { C } from '../theme/tokens';
import { TOKENS } from '../theme/applyTheme';
import { useSession } from '../lib/api';
import { t as $t } from '../lib/config';
import { LinearGradient } from 'expo-linear-gradient';
import { BrandRing } from './BrandMark';
import { FestOpen } from './FestivalDay';
import { wornFestival } from '../theme/festivalWear';

/** Round C/D design: every side opens on its own colour with the Sun ring and its name. Used while the app starts and,
 *  unchanged, by the logo cover after it mounts, so the two never blink (owner 19 Dec). Admin splashes still win. */
const LOOKS: Record<string, { c: [string, string, ...string[]]; name: [string, string]; line: [string, string]; italic?: boolean }> = {
  social: { c: ['#FF6A4D', '#6A4DFF', '#1638B8'], name: ['app.splash.glow', 'Glow'], line: ['app.splash.glow_line', 'Posts, clips, stories'] },
  chat: { c: ['#6A4DFF', '#22145E', '#0B0820'], name: ['app.splash.hush', 'Hush'], line: ['app.splash.hush_line', 'Quiet chats and calls'], italic: true },
  shop: { c: ['#FFB21E', '#FF6A4D'], name: ['app.splash.shop', 'Shop'], line: ['app.splash.shop_line', 'Order from shops near you'] },
  lift: { c: ['#0E1838', '#1638B8'], name: ['app.splash.lift', 'Lift'], line: ['app.splash.lift_line', 'Rides you share'] },
  ads: { c: ['#FFB21E', '#0E1838', '#0E1838'], name: ['app.splash.ads', 'Ads Manager'], line: ['app.splash.ads_line', 'Reach people near you'] },
};
export function ModuleSplash({ module }: { module: string }) {
  const k = LOOKS[module] ? module : 'social'; const l = LOOKS[k];
  const f = wornFestival(k === 'chat' ? 'hush' : 'glow');      // features.festivalLooks: the festival kept on this phone, also before the settings came
  return <LinearGradient colors={l.c} start={{ x: 0.1, y: 0 }} end={{ x: 0.9, y: 1 }} style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}>
    {f?.pic ? <FestOpen words /> : null}
    <BrandRing size={86} />
    <Text style={{ color: '#fff', fontSize: vfs(44), fontWeight: '900', marginTop: 10, fontStyle: l.italic ? 'italic' : 'normal', letterSpacing: -1 }}>{$t(l.name[0], l.name[1])}</Text>
    <Text style={{ color: '#fff', opacity: 0.9, fontSize: vfs(14), marginTop: 4 }}>{$t(l.line[0], l.line[1])}</Text>
    <SplashLines />
    <Text style={{ position: 'absolute', bottom: 28, color: '#fff', opacity: 0.8, fontSize: vfs(11), letterSpacing: 1.5 }}>{$t('app.splash.by', 'LOOPVIB · A product of DENDO')}</Text>
  </LinearGradient>;
}

const HEX = /^#[0-9a-fA-F]{6}$/;
export function splashFor(module: string) {
  const s = TOKENS[module === 'chat' ? 'chat' : 'social']?.splash;
  return s && (s.text || s.image) ? s : null;
}
/** `own`: another opening picture than the side's, as the shop's (shop/ShopOpening.tsx). */
export function LaunchSplash({ module, onDone, own }: { module: string; onDone?: () => void; own?: { text?: string; image?: string; bg?: string } }) {
  const s = own ?? splashFor(module);
  const bg = s?.bg && HEX.test(s.bg) ? s.bg : s ? C.ink : C.bg;
  const img = s?.image ? (s.image.startsWith('/media/') ? useSession.getState().apiUrl + s.image : /^https:\/\//.test(s.image) ? s.image : null) : null;
  if (own && img) return <Pressable onPress={onDone} accessibilityRole="button" accessibilityLabel={[own.text, $t('app.shop.guide.skip', 'Tap to skip')].filter(Boolean).join('. ')} style={{ flex: 1, backgroundColor: C.ink }}>
    <Image source={{ uri: img }} style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, width: '100%', height: '100%' }} resizeMode="cover" accessibilityIgnoresInvertColors />
    <View style={{ flex: 1 }} /><View style={{ backgroundColor: 'rgba(11,19,43,0.72)', padding: vsp(24), paddingBottom: vsp(40) }}>{own.text ? <Text style={{ color: '#fff', fontSize: vfs(24), lineHeight: 30, fontWeight: '800' }}>{own.text.slice(0, 60)}</Text> : null}<Text style={{ color: '#fff', fontSize: vfs(14), marginTop: 8 }}>{$t('app.shop.guide.skip', 'Tap to skip')}</Text></View></Pressable>;
  if (!s) return <Pressable accessibilityRole="button" onPress={onDone} disabled={!onDone} accessibilityLabel={$t("app.components.LaunchSplash.loopvib_is_starting", "LoopVib is starting")} style={{ flex: 1 }}><ModuleSplash module={module} /></Pressable>;
  return (
    <Pressable accessibilityRole="button" onPress={onDone} disabled={!onDone} accessibilityLabel={s?.text || 'LoopVib is starting'} style={{ flex: 1, backgroundColor: bg, alignItems: 'center', justifyContent: 'center', padding: vsp(32) }}>
      {img ? <Image source={{ uri: img }} style={{ width: 180, height: 180, marginBottom: 20 }} resizeMode="contain" accessibilityIgnoresInvertColors /> : null}
      {s?.text ? <Text style={{ color: '#fff', fontSize: vfs(20), fontWeight: '700', textAlign: 'center' }}>{String(s.text).slice(0, 60)}</Text> : null}
    </Pressable>
  );
}
