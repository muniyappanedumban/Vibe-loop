// EM-04-027 / EM-04-045 launch content: the admin-set splash for the side you're opening (theme.<module>.splash, checked
// on the server by #360: text ≤ 60, image from /media or https, bg #hex). Shown while the app starts and for a moment
// after; tap to skip. Without a splash it's the look's own background: a dark screen
// between Android's white start window and a light home was a flash at every start (APK 219).
import { vfs, vsp } from '../theme/tokens';
import React, { useEffect, useRef, useState } from 'react';
import { useTaglines } from './Tagline';
import { Icon } from './Icon';
/** 19 Dec taglines (OFF): the two splash lines under the name */
function SplashLines() { const l = useTaglines('splash'); return l ? <>{l.map(x => x === '{indiaFlag}' ? <View key={x} style={{ marginTop: 6 }} accessibilityLabel={$t("app.components.LaunchSplash.india", "India")}><Icon name="indiaFlag" size={22} color="#fff" /></View> : <Text key={x} style={{ color: '#fff', opacity: 0.85, fontSize: vfs(13), marginTop: 4 }}>{x}</Text>)}</> : null; }   // owner 21 Dec: "{indiaFlag}" line = the flag glyph
import { Animated, Easing, Platform, StyleSheet, View, Text, Image, Pressable } from 'react-native';
import { C } from '../theme/tokens';
import { TOKENS } from '../theme/applyTheme';
import { useSession } from '../lib/api';
import { t as $t } from '../lib/config';
import { useMotion } from '../lib/motion';
import { START, StartGround } from './StartGround';
import { BrandRing } from './BrandMark';
import { FestOpen } from './FestivalDay';
import { wornFestival } from '../theme/festivalWear';
import { DUR } from '../theme/motionTokens';

/** Each side's name on the one start picture (StartGround). Owner 27 Dec: the coloured page per side came after two other pages and looked like
 *  three starts, so the ground and the ring are now the same from the tap on, and only the words come in, softly. Admin splashes still win. */
const LOOKS: Record<string, { name: [string, string]; line: [string, string]; italic?: boolean }> = {
  social: { name: ['app.splash.glow', 'Glow'], line: ['app.splash.glow_line', 'Posts, clips, stories'] },
  chat: { name: ['app.splash.hush', 'Hush'], line: ['app.splash.hush_line', 'Quiet chats and calls'], italic: true },
  shop: { name: ['app.splash.shop', 'Shop'], line: ['app.splash.shop_line', 'Order from shops near you'] },
  lift: { name: ['app.splash.lift', 'Lift'], line: ['app.splash.lift_line', 'Rides you share'] },
  ads: { name: ['app.splash.ads', 'Ads Manager'], line: ['app.splash.ads_line', 'Reach people near you'] },
};
export function ModuleSplash({ module }: { module: string }) {
  const k = LOOKS[module] ? module : 'social'; const l = LOOKS[k]; const mo = useMotion('both.launch_logo');
  const f = wornFestival(k === 'chat' ? 'hush' : 'glow');      // features.festivalLooks: the festival kept on this phone, also before the settings came
  const v = useRef(new Animated.Value(mo ? 0 : 1)).current;
  useEffect(() => { if (mo) Animated.timing(v, { toValue: 1, duration: DUR.quick, easing: Easing.out(Easing.cubic), useNativeDriver: Platform.OS !== 'web' }).start(); else v.setValue(1); }, [mo]);
  return <StartGround><Animated.View style={[StyleSheet.absoluteFill, { opacity: v }]}>
    {f?.pic ? <><FestOpen words /><View style={[StyleSheet.absoluteFill, { alignItems: 'center', justifyContent: 'center' }]}><BrandRing size={START.ring} /></View></> : null}
    {/* the words hang under the ring, so the ring stays in the exact middle */}
    <View style={{ position: 'absolute', left: 24, right: 24, top: '50%', paddingTop: START.ring / 2 + 10, alignItems: 'center' }}>
      <Text style={{ color: '#fff', fontSize: vfs(40), fontWeight: '900', fontStyle: l.italic ? 'italic' : 'normal', letterSpacing: -1 }}>{$t(l.name[0], l.name[1])}</Text>
      <Text style={{ color: '#fff', fontSize: vfs(14), marginTop: 4, textAlign: 'center' }}>{$t(l.line[0], l.line[1])}</Text>
      <SplashLines />
    </View>
    <Text style={{ position: 'absolute', bottom: 64, left: 0, right: 0, textAlign: 'center', color: '#fff', fontSize: vfs(11), letterSpacing: 1.5 }}>{$t('app.splash.by', 'LOOPVIB · A product of DENDO')}</Text>
  </Animated.View></StartGround>;
}

const HEX = /^#[0-9a-fA-F]{6}$/;
export function splashFor(module: string) {
  const s = TOKENS[module === 'chat' ? 'chat' : 'social']?.splash;
  return s && (s.text || s.image) ? s : null;
}
/** `own`: another opening picture than the side's, as the shop's (shop/ShopOpening.tsx). */
export function LaunchSplash({ module, onDone, own }: { module: string; onDone?: () => void; own?: { text?: string; image?: string; bg?: string } }) {
  const s = own ?? splashFor(module);
  const bg = s?.bg && HEX.test(s.bg) ? s.bg : START.blue;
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

/** The start picture over the app: one and the same view from the first draw until the first page stands (`leave`), then one soft fade.
 *  Should the first page never report, it goes by itself after `most`, so a person never stays in front of it. */
export function StartCover({ module, ready, leave, most = 4000 }: { module: string; ready: boolean; leave: boolean; most?: number }) {
  const mo = useMotion('both.launch_logo'); const [gone, setGone] = useState(false); const fade = useRef(new Animated.Value(1)).current; const going = useRef(false); const born = useRef(Date.now());
  const go = (ms = mo ? 240 : 0) => { if (going.current) return; going.current = true; Animated.timing(fade, { toValue: 0, duration: ms, useNativeDriver: Platform.OS !== 'web' }).start(() => setGone(true)); };
  // an admin's picture is meant to be seen for a moment; ours only covers the work
  useEffect(() => { if (!leave) return; const t = setTimeout(() => go(), Math.max(120, splashFor(module) ? 600 - (Date.now() - born.current) : 0)); return () => clearTimeout(t); }, [leave]);
  useEffect(() => { if (!ready) return; const t = setTimeout(() => go(), most); return () => clearTimeout(t); }, [ready]);
  if (gone) return null;
  return <Animated.View style={[StyleSheet.absoluteFill, { opacity: fade }]}><LaunchSplash module={module} onDone={ready ? () => go(120) : undefined} /></Animated.View>;
}
