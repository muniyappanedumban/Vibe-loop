import { DoorTop } from '../components/DoorTop';
import { usePageWindow } from '../lib/pageWidth';
import { rowAt, pageX } from '../lib/rtl';
import { vfs, vsp } from '../theme/tokens';
import { LightStatusBar } from '../components/LightStatusBar';
import { noGreen } from '../theme/skylineTheme';
import { liveSheet } from '../theme/liveSheet';
import { Ev } from '../lib/motionEvent';
import { authLook, authLayout } from '../theme/authLook';
import { design } from '../theme/designs';
import { t as $t, useConfig } from '../lib/config';
import { DUR } from '../theme/motionTokens';
// First-run: a branded loading screen, then 3 swipeable intro slides (Glow · Hush · Made in India) → Sign in.
import { useStillFor } from '../lib/motion';
import { MotionArt } from '../components/MotionArt';
import React, { useEffect, useRef, useState } from 'react';
import { MadeBy, MADE_BY } from '../components/MadeBy';
import { View, Text, StyleSheet, ScrollView, Pressable, ActivityIndicator, Animated } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { C, S } from '../theme/tokens';
import { Btn, Thumb } from '../components/UI';
import { Tagline } from '../components/Tagline';
import { Vibe } from '../components/Vibe';
import { Icon } from '../components/Icon';
import { BrandMark } from '../components/BrandMark';
import { FestOpen } from '../components/FestivalDay';
import { Mo } from '../lib/motionKit';
import { useSkyline } from '../theme/skylineHooks';
import { skyName } from '../lib/lexicon';

function Logo({ size = 32 }: { size?: number }) {
  return <BrandMark size={size} />;
}

/** A branded page before the welcome slides (logo, name, spinner): only where the admin switched both.onboarding_splash on. */
export function Splash() {
  const rm = useStillFor('both.onboarding_splash'); const fade = useRef(new Animated.Value(rm ? 1 : 0)).current;
  useEffect(() => { if (rm) { fade.setValue(1); return; } Animated.timing(fade, { toValue: 1, duration: DUR.slow, useNativeDriver: true }).start(); }, [rm]);
  return (
    <View style={{ flex: 1, backgroundColor: C.night, alignItems: 'center', justifyContent: 'center' }}>
      <LinearGradient colors={authLook(design()).night} style={StyleSheet.absoluteFill} />
      <FestOpen words />
      <Animated.View style={{ alignItems: 'center', opacity: fade, transform: [{ scale: fade.interpolate({ inputRange: [0, 1], outputRange: [0.9, 1] }) }] }}>
        <Ev motionKey="both.splash_aura" kind="shimmer"><Ev motionKey="both.splash_loops_join" kind="fan"><Logo size={84} /></Ev></Ev>
        <Ev motionKey="both.splash_letters" kind="rise"><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(38), letterSpacing: -1.4, marginTop: 18 }}>{$t("app.screens.Onboarding.vibeloop", "loopvib")}</Text></Ev>
        <Ev motionKey="both.splash_ripple" kind="pop"><Text style={{ color: 'rgba(255,255,255,0.6)', fontWeight: '700', marginTop: 6 }}>{$t("app.screens.Onboarding.glow_hush", "Glow · Hush")}</Text></Ev>
        <Ev motionKey="both.splash_beads" kind="rise"><ActivityIndicator color={C.lime} size="large" style={{ marginTop: 34 }} accessibilityLabel={$t("app.screens.Onboarding.loading", "Loading")} /></Ev>
      </Animated.View>
      <Ev motionKey="both.splash_credit" kind="rise" style={{ position: 'absolute', bottom: 36 }}><MadeBy dark /></Ev>
    </View>
  );
}

const SLIDES = [
  { key: 'glow', tag: 'GLOW', title: 'Share your world.', accent: 'Let it glow.', body: 'Posts, stories and videos with filters, auto-edit and music, for your circle or the whole city.',
    points: [['image', 'Photos & 1-minute videos'], ['spark', 'Filters, captions & auto edit'], ['users', 'Follow creators, collab & vouch']] },
  { key: 'hush', tag: 'HUSH', title: 'Talk freely.', accent: 'Keep it hush.', body: 'Chats, voice notes, calls, Moods and local groups — all under one @ID.',
    points: [['chat', 'Live chat with blue ticks & typing'], ['mic', 'Voice & face calls, voice notes'], ['shield', 'Chat locks & privacy controls']] },
  { key: 'india', tag: 'LOOPVIB', title: 'One app.', accent: 'Two vibes.', body: 'Switch between Glow and Hush with one tap. Built with care in India.',
    points: [['loops', 'Up to 5 accounts, one switch'], ['globe', 'Your language, your region'], ['star', 'Made in India']] },
] as const;

function Art({ k, on }: { k: string; on: boolean }) {
  const sky = useSkyline('hush');   // R190: Skyline's sent bubble is the Hush accent (no green), ticks are icons
  if (k === 'glow') return (
    <View style={s.collage}>
      <View style={[s.tile, { transform: [{ rotate: '-8deg' }], left: 8, top: 30 }]}><Thumb hue={265} w={112} h={170} label={$t("app.screens.Onboarding.golden_hour", "Golden hour")} /></View>
      <View style={[s.tile, { zIndex: 2, left: 104, top: 0 }]}><Ev motionKey="both.intro_lens_sweep" kind="shimmer" when={on}><Thumb hue={330} w={128} h={196} label={$t("app.screens.Onboarding.new_drop", "New post")} /></Ev></View>
      <View style={[s.tile, { transform: [{ rotate: '8deg' }], left: 214, top: 34 }]}><Thumb hue={sky ? 215 : 40} w={112} h={170} label={$t("app.screens.Onboarding.chai_run", "Chai run")} /></View>
      {sky ? null : <><View style={[s.vibe, { left: 0, top: 196 }]}><Vibe kind="share" size={46} /></View><View style={[s.vibe, { right: 6, top: 4 }]}><Vibe kind="work" size={38} /></View></>}{/* Skyline: icons, not face stickers */}
    </View>);
  if (k === 'hush') return (
    <View style={[s.collage, { justifyContent: 'center', gap: 10, paddingHorizontal: vsp(6) }]}>
      <View style={[s.bub, { alignSelf: 'flex-start', backgroundColor: 'rgba(255,255,255,0.12)' }]}><Text style={s.bubT}>{$t("app.screens.Onboarding.saturday_8am", "Saturday 8am?")}</Text></View>
      <View style={[s.bub, { alignSelf: 'flex-end', backgroundColor: sky ? sky.c.accent : noGreen('#0D795C') }]}><Text style={s.bubT}>{$t("app.screens.Onboarding.in_bringing_the_camera", "In. Bringing the camera")}</Text>{sky ? <View style={{ flexDirection: 'row', alignSelf: 'flex-end' }}><Icon name="check" size={12} color="#fff" /><Icon name="check" size={12} color="#fff" /></View> : <Text style={{ color: '#9BE7FF', fontSize: vfs(11), fontWeight: '700', alignSelf: 'flex-end' }}>✓✓</Text>}</View>
      <View style={[s.bub, { alignSelf: 'flex-start', backgroundColor: 'rgba(255,255,255,0.12)', flexDirection: 'row', alignItems: 'center', gap: 8 }]}><Icon name="mic" size={16} color="#fff" /><Ev motionKey="both.intro_voice_wave" kind="slide" when={on}><View style={{ width: 120, height: 4, borderRadius: 2, backgroundColor: 'rgba(255,255,255,0.4)' }} /></Ev><Text style={s.bubT}>0:12</Text></View>
      <Ev motionKey="both.intro_typing" kind="shimmer" when={on}><Text style={{ color: 'rgba(255,255,255,0.55)', fontWeight: '700', marginLeft: 4 }}>{$t("app.screens.Onboarding.typing", "typing…")}</Text></Ev>
    </View>);
  return (
    <View style={[s.collage, { alignItems: 'center', justifyContent: 'center' }]}>
      <Ev motionKey="both.intro_orbit" kind="spin" when={on}><Logo size={96} /></Ev>
      <Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(30), letterSpacing: -1, marginTop: 16 }}>{$t("app.screens.Onboarding.vibeloop", "loopvib")}</Text>
      <View style={{ flexDirection: 'row', direction: 'ltr', alignItems: 'center', gap: 8, marginTop: 14, paddingHorizontal: vsp(14), paddingVertical: vsp(8), borderRadius: 999, borderWidth: 1, borderColor: 'rgba(255,255,255,0.25)' }}>
        <Text style={{ color: 'rgba(255,255,255,0.7)', fontWeight: '700' }}>{$t("app.screens.Onboarding.made_in", "Made in")}</Text><Text style={{ color: C.lime, fontWeight: '700', letterSpacing: 1 }}>{$t("app.screens.Onboarding.india", "INDIA")}</Text>
      </View>
      <Text style={{ color: 'rgba(255,255,255,0.55)', fontWeight: '600', fontSize: vfs(12), marginTop: 10 }}>{MADE_BY.crafted}</Text>
    </View>);
}

/** The three slide points that have a move of their own: the spark twinkles, the lock clicks, the languages turn over. */
const POINT_MOVES: Record<string, [string, 'shimmer' | 'stamp' | 'fan']> = { spark: ['both.intro_spark_twinkle', 'shimmer'], shield: ['both.intro_lock', 'stamp'], globe: ['both.intro_language_cards', 'fan'] };
function PointMove({ icon, on, children }: { icon: string; on: boolean; children: React.ReactNode }) { const m = POINT_MOVES[icon]; return m ? <Ev motionKey={m[0]} kind={m[1]} when={on}>{children}</Ev> : <>{children}</>; }

function OnboardingInner({ navigation }: any) {
  const ins = useSafeAreaInsets(); const { width } = usePageWindow();
  // owner 27 Dec: this was a second loading page of 1.6 s in which nothing loads; the start picture has just been there. Only where the admin puts it on
  const [loading, setLoading] = useState(() => (useConfig.getState().cfg as any).motion?.places?.['both.onboarding_splash'] === true); const [i, setI] = useState(0); const ref = useRef<any>(null);
  useEffect(() => { const t = setTimeout(() => setLoading(false), 1600); return () => clearTimeout(t); }, []);
  const explainOn = useConfig(c => (c.cfg.features as any).permissionExplain === true);   // features.permissionExplain (OFF)
  const rm = useStillFor('both.onboarding_splash');      // every hook before the first return: the splash ends after 1.6 s and the next render must call the same hooks
  const [pageH, setPageH] = useState(0); const sky = useSkyline('glow');   // R190 full rebuild: the preview's intro (heading face, left edge, no green)
  if (loading) return <Splash />;
  const go = (n: number) => { ref.current?.scrollTo({ x: pageX(n, width, SLIDES.length), animated: !rm }); setI(n); };
  const last = i === SLIDES.length - 1; const lay = authLayout(design()); const bright = authLook(design()).accent ?? C.lime; const mid = lay.center ? { textAlign: 'center' as const } : null;   // R106b: the design's own slide layout
  return (
    <View style={{ flex: 1, overflow: 'hidden', backgroundColor: C.night }}>
      <LinearGradient colors={authLook(design()).night} style={StyleSheet.absoluteFill} />
      <FestOpen />
      <View style={[s.blob, { backgroundColor: authLook(design()).blobs?.[1] ?? (i === 1 ? (sky ? sky.c.accent2 : noGreen('#0D795C')) : C.pink), top: 60, right: -60 }]} />
      <View style={[s.blob, { backgroundColor: authLook(design()).blobs?.[0] ?? C.violet, top: 240, left: -80 }]} />
      <View style={{ paddingTop: ins.top + 16, paddingHorizontal: vsp(22), flexDirection: 'row', alignItems: 'center', gap: 8 }}>
        <Logo /><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(18), letterSpacing: -0.5 }}>{$t("app.screens.Onboarding.vibeloop", "loopvib")}</Text>
        <View style={{ flex: 1 }} />
        {!last ? <Pressable onPress={() => navigation.navigate('SignIn')} accessibilityRole="button" style={{ minWidth: 44, minHeight: 44, alignItems: 'flex-end', justifyContent: 'center' }}><Text style={{ color: 'rgba(255,255,255,0.7)', fontWeight: '700' }}>{$t("app.screens.Onboarding.skip", "Skip")}</Text></Pressable> : null}
      </View>
      <ScrollView ref={ref} horizontal pagingEnabled showsHorizontalScrollIndicator={false} onMomentumScrollEnd={e => setI(Math.round(rowAt(e.nativeEvent) / width))} onLayout={e => setPageH(e.nativeEvent.layout.height)} style={{ flex: 1 }}>
        {SLIDES.map((sl, n) => { const art = <Ev motionKey="both.intro_tiles_fan" kind="pop" when={n === i && sl.key === 'glow'}><Ev motionKey="both.intro_bubbles" kind="pop" when={n === i && sl.key === 'hush'}><Art k={sl.key} on={n === i} /></Ev></Ev>; return (
          <ScrollView key={sl.key} style={[{ width }, pageH ? { height: pageH } : null]} contentContainerStyle={{ paddingHorizontal: Math.max(22, (width - 720) / 2), paddingBottom: vsp(20) }}>{/* a fixed page height so the text scrolls on small screens (web too); a centred column of at most 720 on tablets: side padding, which web honours */}
            <DoorTop at={n / SLIDES.length + 0.1} who={sl.key} style={{ marginBottom: 8 }} />
            <MotionArt slot="admin.onboarding_slides" motionKey="admin.onboarding_slides" kind="slide" style={{ width: '100%', height: 180, marginBottom: 8 }} />
            {lay.copyFirst ? null : art}
            <Text style={[s.tag, mid, lay.copyFirst && { marginTop: 24 }]}>{sl.tag}</Text>
            <Ev motionKey="both.intro_title_wipe" kind="pop" when={n === i}><Text style={[s.h, mid, sky && { fontSize: vfs(28), lineHeight: 41, letterSpacing: 0, fontWeight: '800', fontFamily: sky.font.heading, textAlign: 'left' }]}>{sl.title}{'\n'}<Text style={{ color: sky ? '#fff' : sl.key === 'hush' ? '#5EE2B8' : bright, opacity: sky ? 0.78 : 1 }}>{sl.accent}</Text></Text></Ev>
            <Ev motionKey="both.intro_text_rise" kind="pop" when={n === i}><Text style={[s.p, mid, sky && { fontFamily: sky.font.body, textAlign: 'left' }]}>{sky ? skyName(sl.body).replace(/\btints\b/, 'looks').replace(' — ', ', ') : sl.body}</Text></Ev><Tagline place={`welcome${n + 1}`} style={[{ marginTop: S.sm }, mid]} />
            {lay.copyFirst ? art : null}
            {sl.points.map(([ic, t]) => (
              <View key={t} style={[s.point, lay.points, sky && { marginTop: 8 }]}><View style={[s.pointIcon, sky && { backgroundColor: 'rgba(255,255,255,0.14)', borderRadius: sky.radius.chip }]}><PointMove icon={ic} on={n === i}><Icon name={ic as any} size={18} color={sky ? '#fff' : bright} /></PointMove></View><Text style={[{ color: '#fff', fontWeight: '700', flex: 1 }, sky && { ...sky.type.body, fontWeight: '600', fontFamily: sky.font.body, textAlign: 'left' }]}>{sky ? skyName(t) : t}</Text></View>))}
          </ScrollView>); })}
      </ScrollView>
      <View style={[{ paddingHorizontal: vsp(22), paddingBottom: ins.bottom + 20 }, sky && { width: '100%', maxWidth: 764, alignSelf: 'center' }]}>
        {explainOn && last ? <Mo motionKey="both.r72_shared_permission_card_explain"><View style={{ backgroundColor: 'rgba(255,255,255,0.1)', borderRadius: 16, padding: vsp(14), marginBottom: 14 }}>
          <Text style={{ color: '#fff', fontWeight: '700', marginBottom: 6 }}>{$t("app.screens.Onboarding.perm_title", "Your phone will ask you a few things later")}</Text>
          {[$t("app.screens.Onboarding.perm_notifications", "Notifications: messages, calls and sign-in alerts"), $t("app.screens.Onboarding.perm_camera", "Camera and microphone: only when you film, call or record"), $t("app.screens.Onboarding.perm_photos", "Photos: only the ones you pick")].map(x => <Text key={x} style={{ color: 'rgba(255,255,255,0.85)', marginTop: 2 }}>• {x}</Text>)}
          <Text style={{ color: 'rgba(255,255,255,0.7)', marginTop: 6, fontSize: vfs(12) }}>{$t("app.screens.Onboarding.perm_say_no", "You can say no to any of them and change it later in your phone's settings.")}</Text>
        </View></Mo> : null}
        <Ev motionKey="both.intro_page_dots" kind="pop" trigger={i}><View style={{ flexDirection: 'row', justifyContent: 'center', gap: 8, marginBottom: 16 }}>
          {SLIDES.map((sl, n) => <Pressable key={sl.key} onPress={() => go(n)} accessibilityRole="button" accessibilityLabel={`Slide ${n + 1} of ${SLIDES.length}`} accessibilityState={{ selected: n === i }} hitSlop={{ top: 18, bottom: 18, left: 4, right: 4 }} style={{ minWidth: 24, minHeight: 44, alignItems: 'center', justifyContent: 'center' }}><View style={[s.dot, n === i && s.dotOn]} /></Pressable>)}
        </View></Ev>
        <Ev motionKey="both.intro_next" kind="pop" trigger={last}><Btn title={last ? 'Get started' : 'Next'} icon={last ? 'spark' : undefined} onPress={() => (last ? navigation.navigate('SignIn') : go(i + 1))} /></Ev>
      </View>
    </View>
  );
}
const s = liveSheet(() => StyleSheet.create({
  blob: { position: 'absolute', width: 260, height: 260, borderRadius: 130, opacity: 0.3 },
  collage: { height: 260, width: 340, maxWidth: '100%', alignSelf: 'center', marginTop: 22, marginBottom: 8 },   // the tiles span 340: centred on wide screens
  tile: { position: 'absolute', borderRadius: 22, shadowColor: '#000', shadowOpacity: 0.4, shadowRadius: 20 },
  vibe: { position: 'absolute' },
  bub: { maxWidth: 260, paddingHorizontal: vsp(14), paddingVertical: vsp(10), borderRadius: 18 },
  bubT: { color: '#fff', fontWeight: '700' },
  tag: { color: 'rgba(255,255,255,0.55)', fontWeight: '700', letterSpacing: 2, fontSize: vfs(12), marginBottom: 6 },
  h: { color: '#fff', fontSize: vfs(38), fontWeight: '700', letterSpacing: -1.5, lineHeight: 42 },
  p: { color: 'rgba(255,255,255,0.7)', fontSize: vfs(15), lineHeight: 22, marginTop: 10, fontWeight: '500' },
  point: { flexDirection: 'row', alignItems: 'center', gap: 12, marginTop: 12 },
  pointIcon: { width: 36, height: 36, borderRadius: 12, backgroundColor: 'rgba(200,244,90,0.12)', alignItems: 'center', justifyContent: 'center' },
  dot: { width: 8, height: 8, borderRadius: 4, backgroundColor: 'rgba(255,255,255,0.3)' },
  dotOn: { width: 26, backgroundColor: C.lime },
}));

/** L1794: the starting pages are dark, so the clock and icons are light here whatever the app theme is. */
export default function Onboarding(p: any) { return <><LightStatusBar /><OnboardingInner {...p} /></>; }
