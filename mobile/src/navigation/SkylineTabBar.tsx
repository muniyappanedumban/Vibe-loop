// R190 Skyline navigation (owner's pick, choice 1): a floating bar 14 px in from the edges, radius 26, on the module's surface
// with the card shadow; each tab an icon (22) over a bold 10 px label, accent when chosen, the soft ink otherwise; Create is a
// raised 50x50 gradient tile (radius 18, lifted 18 px). Used by the existing tab bars only while features.skyline is ON;
// the same routes, the same tabPress, nothing removed. Glass: the frosted panel and its border instead of the shadow.
import { TourSpot } from '../components/Tour';
import { vfs, vsp } from '../theme/tokens';
import { skyName } from '../lib/lexicon';
import { GlassBlur } from '../theme/GlassBlur';
import { Ev } from '../lib/motionEvent';
import { liveSheet } from '../theme/liveSheet';
import { useStrings } from '../lib/config';
import React from 'react';
import { View, Text, Pressable, StyleSheet, Platform } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Icon, IconName } from '../components/Icon';
import { BrandRing } from '../components/BrandMark';
/** Round D nav icons by place (route key): one icon family, nothing borrowed from another app. */
const OWN_ICON: Record<string, IconName> = { home: 'home', watch: 'play', me: 'user', talks: 'chat', moods: 'wave', calls: 'mic', Home: 'home', Feed: 'home', Motion: 'play', Watch: 'play', Flicks: 'play', Profile: 'user', Me: 'user', Talks: 'chat', Chats: 'chat', Chat: 'chat', Moods: 'spark', Calls: 'mic', Circle: 'users', Explore: 'compass', Search: 'search', Shop: 'shop', Notifications: 'bell' };
const ownIcon = (k: string): IconName => OWN_ICON[k] ?? OWN_ICON[k.replace(/Tab$/, '')] ?? 'spark';
import type { useSkyline } from '../theme/skylineHooks';
import { mainOf } from '../theme/skyline';

export type SkyTab = { key: string; name: string; label: string; icon: IconName; focused: boolean; onPress: () => void; centre?: boolean;
  /** a module's own icon set (Hush: ChatIcon) */ iconEl?: (color: string, size: number) => React.ReactNode; /** unread count */ badge?: number };
type Sky = NonNullable<ReturnType<typeof useSkyline>>;

/** LoopVib places (features.ownNames, OFF): words only in a floating pill, and one button of its own beside it, right or left as the person chose. */
export function OwnBar({ sky, items, make, left }: { sky: Sky; items: { key: string; label: string; focused: boolean; badge?: number; onPress: () => void; icon?: IconName; /** a module's own icon drawing */ iconEl?: (color: string, size: number) => React.ReactNode }[]; make: { label: string; onPress: () => void; icon?: IconName }; left?: boolean }) {
  const ins = useSafeAreaInsets(); const { c, glass, radius, shadow, font } = sky; const band = ins.bottom > 20 ? ins.bottom : 0;
  const panel = glass ? { backgroundColor: glass.fill, borderWidth: 1, borderColor: glass.line } : { backgroundColor: c.surface, ...(sky.mode === 'light' ? shadow.card : { borderWidth: 1, borderColor: c.line }) };
  return (<>
    {band ? <View pointerEvents="none" style={{ position: 'absolute', left: 0, right: 0, bottom: 0, height: band, backgroundColor: c.bg }} /> : null}
    <View pointerEvents="box-none" style={[st.wrap, { bottom: Math.max(ins.bottom, 14), flexDirection: left ? 'row-reverse' : 'row', justifyContent: 'center', gap: 10 }]}>
      {/* Round D (owner 19 Dec): a slim pill with an icon and a small word per place, the chosen one in a blue circle; Make is a blue round button with the Sun ring */}
      <View style={[st.own, { borderRadius: 30 }, panel, glass && Platform.OS === 'web' ? ({ backdropFilter: `blur(${glass.blur}px)` } as any) : null]} accessibilityRole="tablist">
        {items.map(t => { const tint = t.focused ? mainOf(c).ink : c.inkSoft; return <Pressable key={t.key} onPress={t.onPress} accessibilityRole="tab" accessibilityState={{ selected: t.focused }} accessibilityLabel={t.badge ? `${t.label}, ${t.badge}` : t.label} style={st.ownItem}>
          <View style={[st.ownDot, t.focused ? { backgroundColor: mainOf(c).fill } : null]}>{t.iconEl ? t.iconEl(tint, 20) : <Icon name={t.icon ?? ownIcon(t.key)} size={20} color={tint} />}</View>
          {t.focused ? <View style={[st.ownMark, { backgroundColor: c.accent }]} /> : null}{/* owner 19 Dec: icons only; the word is the accessibility name. The mark lies over the tab: in the flow it pushed the chosen icon up */}
          {t.badge ? <View style={[st.badge, { top: 0, right: 6, backgroundColor: c.accent2 }]}><Text style={[st.badgeT, { color: c.onAccent }]}>{t.badge > 99 ? '99+' : t.badge}</Text></View> : null}</Pressable>; })}
      </View>
      <TourSpot id="glow.make"><Pressable onPress={make.onPress} accessibilityRole="button" accessibilityLabel={make.label}><LinearGradient colors={mainOf(c).grad as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={[st.ownMake, sky.mode === 'light' ? shadow.cta : null]}>
        {make.icon ? <Icon name={make.icon} size={26} color={mainOf(c).ink} /> : <BrandRing size={30} />}</LinearGradient></Pressable></TourSpot>
    </View>
  </>);
}

const VIDEO_BAR = { backgroundColor: 'rgba(8,10,18,0.72)', borderWidth: 1, borderColor: 'rgba(255,255,255,0.14)' };
export function SkylineTabBar({ sky, items, onVideo }: { sky: Sky; items: SkyTab[]; /** owner 20 Dec: over the full-screen player the bar is dark and see-through */ onVideo?: boolean }) {
  const [make, setMake] = React.useState(0);      // glow.make_button
  const str = useStrings(); const say = (l: string) => { const n = skyName(l); return str[`name.${n}`] ?? n; };   // plain name, translated when the pack has it
  const ins = useSafeAreaInsets(); const { c, radius, shadow, font } = sky; const glass = onVideo ? null : sky.glass;   // the dark player bar has no frost
  const panel = onVideo ? VIDEO_BAR : glass ? { backgroundColor: glass.fill, borderWidth: 1, borderColor: glass.line } : { backgroundColor: c.surface, ...(sky.mode === 'light' ? shadow.card : { borderWidth: 1, borderColor: c.line }) };
  // Android with the three system buttons (seen on a Galaxy S23, 14 Dec): the page scrolled on under the floating bar and its chips showed
  // behind the phone's own buttons. A strip of the page colour covers that band; with swipe navigation the band is thin and stays as it was.
  const band = ins.bottom > 20 ? ins.bottom : 0;
  return (<>
    {band ? <View pointerEvents="none" style={{ position: 'absolute', left: 0, right: 0, bottom: 0, height: band, backgroundColor: onVideo ? '#000' : c.bg }} /> : null}
    <View pointerEvents="box-none" style={[st.wrap, { bottom: Math.max(ins.bottom, 14) }]}>
      <View style={[st.bar, { borderRadius: radius.hero }, panel, glass && Platform.OS === 'web' ? ({ backdropFilter: `blur(${glass.blur}px)` } as any) : null]} accessibilityRole="tablist">
        {/* Glass on phones: a blur of the page behind the bar, over a veil of the base colour, so a row scrolling under it never reads through the labels (a build without expo-blur keeps the veil). The layer clips itself; the bar does not, so the centre button can rise above it. */}
        {glass && Platform.OS !== 'web' ? <View pointerEvents="none" style={[StyleSheet.absoluteFill, { borderRadius: radius.hero, overflow: 'hidden' }]}><View style={[StyleSheet.absoluteFill, { backgroundColor: c.bg, opacity: 0.78 }]} /><GlassBlur blur={glass.blur} /><View style={[StyleSheet.absoluteFill, { backgroundColor: glass.fill }]} /></View> : null}
        {items.map(t => { const tint = onVideo ? (t.focused ? '#fff' : 'rgba(255,255,255,0.72)') : !t.focused ? c.inkSoft : glass ? c.onAccent : c.accent; /* glass: the chosen tab is a filled pill like a chosen chip; two light tints on frost looked the same */ return t.centre ? (
          <Pressable key={t.key} onPress={() => { setMake(n => n + 1); t.onPress(); }} accessibilityRole="button" accessibilityLabel={say(t.label)} style={st.centreWrap}>
            <Ev motionKey="glow.make_button" kind="pop" when={make > 0} trigger={make}><LinearGradient colors={mainOf(c).grad as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={[st.centre, { borderRadius: radius.tile }, sky.mode === 'light' ? shadow.cta : null]}>
              <Icon name="plus" size={24} color={mainOf(c).ink} stroke={2.2} />
            </LinearGradient></Ev>
          </Pressable>
        ) : (
          <Pressable key={t.key} onPress={t.onPress} accessibilityRole="tab" accessibilityState={{ selected: t.focused }} accessibilityLabel={say(t.label)} style={st.item}>
            <View style={[st.pill, t.focused ? { backgroundColor: glass ? c.accent : c.surface2, borderColor: 'transparent' } : null, t.focused && onVideo ? { backgroundColor: 'rgba(255,255,255,0.18)' } : null]}>
              {t.iconEl ? t.iconEl(tint, 22) : <Icon name={t.icon} size={22} color={tint} stroke={2} />}
              {t.badge ? <View style={[st.badge, { backgroundColor: c.accent2 }]}><Text style={[st.badgeT, { color: c.onAccent }]}>{t.badge > 99 ? '99+' : t.badge}</Text></View> : null}
            </View>
            {t.focused ? <View style={[st.ownMark, { backgroundColor: c.accent }]} /> : null}
          </Pressable>
        ); })}
      </View>
    </View>
  </>);
}

const st = liveSheet(() => StyleSheet.create({
  wrap: { position: 'absolute', left: 14, right: 14 },
  bar: { flexDirection: 'row', justifyContent: 'space-around', alignItems: 'center', paddingVertical: vsp(10), paddingHorizontal: vsp(6), width: '100%', maxWidth: 692, alignSelf: 'center' },
  own: { flex: 1, maxWidth: 420, flexDirection: 'row', alignItems: 'center', padding: 5 }, ownItem: { flex: 1, minHeight: 48, paddingHorizontal: 4, alignItems: 'center', justifyContent: 'center' }, ownMark: { position: 'absolute', bottom: 1, width: 14, height: 3, borderRadius: 2 }, ownDot: { width: 40, height: 32, borderRadius: 16, alignItems: 'center', justifyContent: 'center' }, ownMake: { width: 56, height: 56, borderRadius: 28, alignItems: 'center', justifyContent: 'center', minWidth: 56, maxWidth: 56 },
  item: { alignItems: 'center', gap: 3, minWidth: 48, minHeight: 44, justifyContent: 'center' },
  lbl: { fontSize: vfs(10), fontWeight: '600' }, lblOn: { fontWeight: '800' },
  pill: { paddingHorizontal: vsp(14), paddingVertical: vsp(4), borderRadius: 14, borderWidth: 1, borderColor: 'transparent' },
  centreWrap: { marginTop: -18, minWidth: 50, alignItems: 'center' },
  badge: { position: 'absolute', top: -4, right: -10, minWidth: 16, minHeight: 16, borderRadius: 8, paddingHorizontal: vsp(4), alignItems: 'center', justifyContent: 'center' },
  badgeT: { fontSize: vfs(10), fontWeight: '800' },
  centre: { width: 50, height: 50, alignItems: 'center', justifyContent: 'center' },
}));

/** Room under a page for the floating bar (phone round 1, 19 Dec): the bar's height, its lift off the edge and a little air, so the last card is never under it. */
export function useBarSpace(): number { const ins = useSafeAreaInsets(); return 58 + Math.max(ins.bottom, 14) + 16; }
