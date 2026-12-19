// R190 Skyline navigation (owner's pick, choice 1): a floating bar 14 px in from the edges, radius 26, on the module's surface
// with the card shadow; each tab an icon (22) over a bold 10 px label, accent when chosen, the soft ink otherwise; Create is a
// raised 50x50 gradient tile (radius 18, lifted 18 px). Used by the existing tab bars only while features.skyline is ON;
// the same routes, the same tabPress, nothing removed. Glass: the frosted panel and its border instead of the shadow.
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
import type { useSkyline } from '../theme/skylineHooks';

export type SkyTab = { key: string; name: string; label: string; icon: IconName; focused: boolean; onPress: () => void; centre?: boolean;
  /** a module's own icon set (Hush: ChatIcon) */ iconEl?: (color: string, size: number) => React.ReactNode; /** unread count */ badge?: number };
type Sky = NonNullable<ReturnType<typeof useSkyline>>;

/** LoopVib places (features.ownNames, OFF): words only in a floating pill, and one button of its own beside it, right or left as the person chose. */
export function OwnBar({ sky, items, make, left }: { sky: Sky; items: { key: string; label: string; focused: boolean; badge?: number; onPress: () => void }[]; make: { label: string; onPress: () => void }; left?: boolean }) {
  const ins = useSafeAreaInsets(); const { c, glass, radius, shadow, font } = sky; const band = ins.bottom > 20 ? ins.bottom : 0;
  const panel = glass ? { backgroundColor: glass.fill, borderWidth: 1, borderColor: glass.line } : { backgroundColor: c.surface, ...(sky.mode === 'light' ? shadow.card : { borderWidth: 1, borderColor: c.line }) };
  return (<>
    {band ? <View pointerEvents="none" style={{ position: 'absolute', left: 0, right: 0, bottom: 0, height: band, backgroundColor: c.bg }} /> : null}
    <View pointerEvents="box-none" style={[st.wrap, { bottom: Math.max(ins.bottom, 14), flexDirection: left ? 'row-reverse' : 'row', justifyContent: 'center', gap: 10 }]}>
      <View style={[st.own, { borderRadius: radius.hero }, panel, glass && Platform.OS === 'web' ? ({ backdropFilter: `blur(${glass.blur}px)` } as any) : null]} accessibilityRole="tablist">
        {glass && Platform.OS !== 'web' ? <View pointerEvents="none" style={[StyleSheet.absoluteFill, { borderRadius: radius.hero, overflow: 'hidden' }]}><View style={[StyleSheet.absoluteFill, { backgroundColor: c.bg, opacity: 0.78 }]} /><GlassBlur blur={glass.blur} /><View style={[StyleSheet.absoluteFill, { backgroundColor: glass.fill }]} /></View> : null}
        {items.map(t => <Pressable key={t.key} onPress={t.onPress} accessibilityRole="tab" accessibilityState={{ selected: t.focused }} accessibilityLabel={t.badge ? `${t.label}, ${t.badge}` : t.label} style={[st.ownItem, { borderRadius: radius.hero - 6 }, t.focused ? { backgroundColor: c.accent } : null]}>
          <Text maxFontSizeMultiplier={1.2} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={{ fontSize: vfs(14), fontWeight: '800', fontFamily: font.body, color: t.focused ? c.onAccent : c.ink }}>{t.label}</Text>
          {t.badge ? <View style={[st.badge, { top: 2, right: 2, backgroundColor: c.accent2 }]}><Text style={[st.badgeT, { color: c.onAccent }]}>{t.badge > 99 ? '99+' : t.badge}</Text></View> : null}</Pressable>)}
      </View>
      <Pressable onPress={make.onPress} accessibilityRole="button" accessibilityLabel={make.label}><LinearGradient colors={c.gradient as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={[st.ownMake, { borderRadius: radius.hero - 4 }, sky.mode === 'light' ? shadow.cta : null]}>
        <Text maxFontSizeMultiplier={1.2} numberOfLines={1} style={{ fontSize: vfs(14), fontWeight: '800', fontFamily: font.body, color: c.onAccent }}>{make.label}</Text></LinearGradient></Pressable>
    </View>
  </>);
}

export function SkylineTabBar({ sky, items }: { sky: Sky; items: SkyTab[] }) {
  const [make, setMake] = React.useState(0);      // glow.make_button
  const str = useStrings(); const say = (l: string) => { const n = skyName(l); return str[`name.${n}`] ?? n; };   // plain name, translated when the pack has it
  const ins = useSafeAreaInsets(); const { c, glass, radius, shadow, font } = sky;
  const panel = glass ? { backgroundColor: glass.fill, borderWidth: 1, borderColor: glass.line } : { backgroundColor: c.surface, ...(sky.mode === 'light' ? shadow.card : { borderWidth: 1, borderColor: c.line }) };
  // Android with the three system buttons (seen on a Galaxy S23, 14 Dec): the page scrolled on under the floating bar and its chips showed
  // behind the phone's own buttons. A strip of the page colour covers that band; with swipe navigation the band is thin and stays as it was.
  const band = ins.bottom > 20 ? ins.bottom : 0;
  return (<>
    {band ? <View pointerEvents="none" style={{ position: 'absolute', left: 0, right: 0, bottom: 0, height: band, backgroundColor: c.bg }} /> : null}
    <View pointerEvents="box-none" style={[st.wrap, { bottom: Math.max(ins.bottom, 14) }]}>
      <View style={[st.bar, { borderRadius: radius.hero }, panel, glass && Platform.OS === 'web' ? ({ backdropFilter: `blur(${glass.blur}px)` } as any) : null]} accessibilityRole="tablist">
        {/* Glass on phones: a blur of the page behind the bar, over a veil of the base colour, so a row scrolling under it never reads through the labels (a build without expo-blur keeps the veil). The layer clips itself; the bar does not, so the centre button can rise above it. */}
        {glass && Platform.OS !== 'web' ? <View pointerEvents="none" style={[StyleSheet.absoluteFill, { borderRadius: radius.hero, overflow: 'hidden' }]}><View style={[StyleSheet.absoluteFill, { backgroundColor: c.bg, opacity: 0.78 }]} /><GlassBlur blur={glass.blur} /><View style={[StyleSheet.absoluteFill, { backgroundColor: glass.fill }]} /></View> : null}
        {items.map(t => { const tint = !t.focused ? c.inkSoft : glass ? c.onAccent : c.accent; /* glass: the chosen tab is a filled pill like a chosen chip; two light tints on frost looked the same */ return t.centre ? (
          <Pressable key={t.key} onPress={() => { setMake(n => n + 1); t.onPress(); }} accessibilityRole="button" accessibilityLabel={say(t.label)} style={st.centreWrap}>
            <Ev motionKey="glow.make_button" kind="pop" when={make > 0} trigger={make}><LinearGradient colors={c.gradient as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={[st.centre, { borderRadius: radius.tile }, sky.mode === 'light' ? shadow.cta : null]}>
              <Icon name="plus" size={24} color={c.onAccent} stroke={2.2} />
            </LinearGradient></Ev>
          </Pressable>
        ) : (
          <Pressable key={t.key} onPress={t.onPress} accessibilityRole="tab" accessibilityState={{ selected: t.focused }} accessibilityLabel={say(t.label)} style={st.item}>
            <View style={[st.pill, t.focused ? { backgroundColor: glass ? c.accent : c.surface2, borderColor: 'transparent' } : null]}>
              {t.iconEl ? t.iconEl(tint, 22) : <Icon name={t.icon} size={22} color={tint} stroke={2} />}
              {t.badge ? <View style={[st.badge, { backgroundColor: c.accent2 }]}><Text style={[st.badgeT, { color: c.onAccent }]}>{t.badge > 99 ? '99+' : t.badge}</Text></View> : null}
            </View>
            <Text maxFontSizeMultiplier={1.3} numberOfLines={1} style={[st.lbl, { color: t.focused ? c.accent : c.inkSoft, fontFamily: font.body }, t.focused ? st.lblOn : null]}>{say(t.label)}</Text>
          </Pressable>
        ); })}
      </View>
    </View>
  </>);
}

const st = liveSheet(() => StyleSheet.create({
  wrap: { position: 'absolute', left: 14, right: 14 },
  bar: { flexDirection: 'row', justifyContent: 'space-around', alignItems: 'center', paddingVertical: vsp(10), paddingHorizontal: vsp(6), width: '100%', maxWidth: 692, alignSelf: 'center' },
  own: { flex: 1, maxWidth: 420, flexDirection: 'row', alignItems: 'center', padding: vsp(5) }, ownItem: { flex: 1, minHeight: 46, paddingHorizontal: vsp(6), alignItems: 'center', justifyContent: 'center' }, ownMake: { minWidth: 84, maxWidth: 130, height: 56, paddingHorizontal: vsp(18), alignItems: 'center', justifyContent: 'center' },
  item: { alignItems: 'center', gap: 3, minWidth: 48, minHeight: 44, justifyContent: 'center' },
  lbl: { fontSize: vfs(10), fontWeight: '600' }, lblOn: { fontWeight: '800' },
  pill: { paddingHorizontal: vsp(14), paddingVertical: vsp(4), borderRadius: 14, borderWidth: 1, borderColor: 'transparent' },
  centreWrap: { marginTop: -18, minWidth: 50, alignItems: 'center' },
  badge: { position: 'absolute', top: -4, right: -10, minWidth: 16, height: 16, borderRadius: 8, paddingHorizontal: vsp(4), alignItems: 'center', justifyContent: 'center' },
  badgeT: { fontSize: vfs(10), fontWeight: '800' },
  centre: { width: 50, height: 50, alignItems: 'center', justifyContent: 'center' },
}));
