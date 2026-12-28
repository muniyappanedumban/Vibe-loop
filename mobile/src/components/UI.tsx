import { tileOf } from '../theme/loopRules';
import { usePageWindow } from '../lib/pageWidth';
import { Sections } from './OwnSections';
import { useHeldTip } from './ButtonTips';
import { num } from '../lib/locale';
import { FirstLine } from './Glyph';
import { linkInk } from '../lib/linkInk';
import { vfs, vsp, TAP44 } from '../theme/tokens';
import { PageRules } from './RulesButton';
import { picture } from '../lib/picture';
import { PAGE_COL, PAGE_MAX } from '../lib/sheetRoom';
import { titleLines } from '../lib/titleLines';
import { liveSheet } from '../theme/liveSheet';
import { useSkyline } from '../theme/skylineHooks';
import { skyHue, onSpark, skylineOn, sparkOnHero, skyTint } from '../theme/skylineTheme';
import { boxOf, mainOf, pickOf, skyWords, SKY_RADIUS } from '../theme/skyline';
import { LoopSwitch } from './LoopSwitch';
import { SkyGlassGround } from './SkyGlassGround';
import { inkOn, readOn } from '../lib/contrast';
import { tellPress } from '../lib/tellPress';
import { tall } from '../lib/tall';
import { remarkFor } from '../lib/remarks';
import { oneTimer } from '../lib/smallRules';
import { pullScreen } from '../lib/pulled';
import { useScreenKey } from '../lib/usePulled';
import { markEdited, clearEdited } from '../lib/unsaved';
import { usePageMotion } from '../lib/pageMotion';
import { cardLook, ambientFor, headerLook, avatarLook, sideRoom, controls } from '../theme/designLook';
import { design, partOf } from '../theme/designs';
import { isDark, pageSide } from '../theme/appearance';
import { t as $t, useSwitch as useSwitchUI } from '../lib/config';
import { useScrollHost, ScrollHostCtx, BackToTop, TopEdge } from './ScrollHost';
import React from 'react';
import { useBtnSize } from '../lib/topFit';
import { HOLDS, tapsInside } from '../lib/holds';
import { CountText } from '../lib/motionKit';
import { PressScale, CountUp, Fx, SkeletonCard, useMotion } from '../lib/motion';
import { buzz, usePlain } from '../lib/comfort';
import { isRtl } from '../lib/rtl';
import { PixelRatio, View, Text, Pressable, ScrollView, StyleSheet, ViewStyle, TextStyle, TextInput, TextInputProps, Platform, Image, KeyboardAvoidingView, ActivityIndicator, Keyboard, RefreshControl } from 'react-native';
import { tabRows } from '../lib/tabRows';
import { LinearGradient } from 'expo-linear-gradient';
import { StatusVeil } from './StatusVeil';
import Svg, { Circle, Defs, LinearGradient as SG, Stop, Path, Rect } from 'react-native-svg';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useBarRoom } from '../lib/barRoom';
import { useNavigation, useRoute } from '@react-navigation/native';
import { useTagline, Tagline } from './Tagline';
import { moduleOfRoute } from '../lib/tourRoutes';
import { BottomTabBarHeightContext } from '@react-navigation/bottom-tabs';
import { C, PRISM, R, S, T } from '../theme/tokens';
import { Icon, IconName } from './Icon';
import { useConfig } from '../lib/config';
import { useLexTitle, lexText, Lx, skyName } from '../lib/lexicon';
const skyText = (x: string) => skyName(lexText(x));   // Skyline notes: the Lexicon's coined words go back to plain ones

export const hsl = (h: number, s = 80, l = 62) => `hsl(${h}, ${s}%, ${l}%)`;

/** UX lane 1 kept place: a small "Reset" beside a screen's filters, shown only while what was kept differs from how the screen starts. */
export function KeptReset({ show, onPress, style }: { show: boolean; onPress: () => void; style?: any }) {
  if (!show) return null;
  return <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={$t('app.components.UI.reset_view_label', 'Reset filters and search')} hitSlop={8} style={[{ minHeight: 44, justifyContent: 'center', alignSelf: 'flex-end' }, style]}>
    <Text style={{ color: linkInk(), fontWeight: '700', fontSize: vfs(13) }}>{$t('app.components.UI.reset_view', 'Reset')}</Text></Pressable>;
}
export function Screen({ children, scroll = true, pad = true, bottom = 120, style, onEndReached, onScrollY, onRefresh, background, glassUnder, noTop = false, keep }: { /** UX lane 1 kept place (keptPlace, OFF): this screen's name, to open where it was scrolled to */ keep?: string; /** R187: no back-to-top button (a form whose controls it would cover) */ noTop?: boolean; /** R190 glass: paint the glows under this screen's own background too (a wallpaper that may be empty) */ glassUnder?: boolean; children: React.ReactNode; scroll?: boolean; pad?: boolean; bottom?: number; style?: ViewStyle;
  /** Optional full-bleed layer drawn behind the content (e.g. the Glow home wallpaper). */ background?: React.ReactNode;
  /** Pull to refresh (both.pull_to_refresh: brand-coloured ring). */ onRefresh?: () => Promise<any> | void;
  /** Infinite scroll: called (at most once per 800 ms) when the user is within ~1.5 screens of the end. */ onEndReached?: () => void;
  /** Scroll position + viewport height, for screens that track what's on screen (view pings). */ onScrollY?: (y: number, viewportH: number, contentH: number) => void }) {
  const ins = useSafeAreaInsets(); const lastEnd = React.useRef(0);
  const sky = useSkyline('glow'); const glass = sky?.glass ? sky : null;   // R190 Skyline glass: the glowing ground behind the page
  const moPull = useMotion('both.pull_to_refresh'); const [refreshing, setRefreshing] = React.useState(false); const [pullErr, setPullErr] = React.useState(false);
  // R90: pull-to-refresh everywhere. A screen without its own refresh pulls the account's data from the server (the same sync the app
  // runs on open) and runs the loaders it named with usePulled; onRefresh replaces both. Signed out / demo: nothing to pull, so no refresh ring.
  const key = useScreenKey();
  const doRefresh = onRefresh ?? (require('../lib/api').online() ? () => Promise.all([require('../lib/sync').pullSync(), pullScreen(key)]) : undefined);
  const pull = doRefresh ? async () => { setRefreshing(true); setPullErr(false); try { await doRefresh(); } catch { setPullErr(true); } finally { setRefreshing(false); } } : undefined;
  const extra = (onEndReached || onScrollY) ? (e: any) => {
    const { contentOffset, contentSize, layoutMeasurement } = e.nativeEvent;
    onScrollY?.(contentOffset.y, layoutMeasurement.height, contentSize.height);
    if (onEndReached && contentOffset.y + layoutMeasurement.height > contentSize.height - layoutMeasurement.height * 1.5 && Date.now() - lastEnd.current > 800) { lastEnd.current = Date.now(); onEndReached(); }
  } : undefined;
  const sh = useScrollHost(extra, keep);
  const dsg = design(); const room = sideRoom(partOf('bar')); const inTabs = React.useContext(BottomTabBarHeightContext) !== undefined;   // R110: Tiles keeps the right edge free for its side bar, only on screens that have the bar
  const inner = <View ref={sh.inner} collapsable={false} style={[{ paddingTop: ins.top + 8, paddingHorizontal: pad ? pageSide(S.lg + 4) : 0, paddingBottom: Math.max(bottom, 58 + Math.max(ins.bottom, 14) + 28) }, inTabs && room.right > 0 && { paddingRight: (pad ? pageSide(S.lg + 4) : 0) + room.right }, inTabs && room.left > 0 && { paddingLeft: (pad ? pageSide(S.lg + 4) : 0) + room.left }, PAGE_COL, style]}><Sections>{children}</Sections></View>;   /* PAGE_COL: a readable width on tablets, in every design */
  // KeyboardAvoidingView: Android is edge-to-edge, so the keyboard would otherwise cover fields low on the page.
  const plain = usePlain();   // curated #048: no decorative backgrounds
  const outerKav = React.useContext(FooterHostCtx);  // inside FooterHost the outer KAV handles the keyboard (no double padding)
  return <KeyboardAvoidingView behavior="padding" enabled={!outerKav} style={{ flex: 1, backgroundColor: glass ? glass.c.bg : C.bg }}>{glass && (!background || glassUnder) ? <SkyGlassGround glass={glass.glass!} base={glass.c.bg} /> : null}{!plain && ambientFor(dsg, isDark()) ? <LinearGradient pointerEvents="none" colors={ambientFor(dsg, isDark())! as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={StyleSheet.absoluteFill} /> : null}{plain ? null : <FestBack page={key} />}{plain ? null : background}{scroll ? <ScrollHostCtx.Provider value={sh.host}><ScrollView ref={sh.scroll} scrollEnabled={!sh.held} showsVerticalScrollIndicator={false} keyboardShouldPersistTaps="handled" onScroll={sh.onScroll} onScrollBeginDrag={keep ? () => { sh.mine.current = true; } : undefined} scrollEventThrottle={100} refreshControl={pull ? <RefreshControl refreshing={refreshing} onRefresh={pull} colors={moPull ? [C.violet, C.pink, C.mint] : [C.violet]} tintColor={moPull ? C.violet : undefined} progressBackgroundColor={C.surface} /> : undefined}>{inner}</ScrollView><TopEdge show={sh.moved} color={C.bg} /><BackToTop glow show={sh.far && !noTop} onPress={sh.toTop} tint={C.violet} /></ScrollHostCtx.Provider> : inner}
    <StatusVeil top={ins.top} color={C.bg} side="glow" />{/* L1793: scrolled content no longer runs under the phone clock and icons */}
    {pullErr ? <Text accessibilityRole="alert" style={{ position: 'absolute', top: ins.top + 4, alignSelf: 'center', color: inkOn(C.danger), backgroundColor: C.danger, borderRadius: 12, overflow: 'hidden', paddingHorizontal: vsp(12), paddingVertical: vsp(5), fontWeight: '700' }}>{$t("app.components.UI.couldn_t_refresh_pull_to_try_again", "Couldn’t refresh. Pull to try again.")}</Text> : null}</KeyboardAvoidingView>;
}

function useModuleLine(): string | null { let r: string | null = null; try { r = useRoute().name; } catch { /* outside a screen */ } return useTagline('m.' + (moduleOfRoute(r) ?? 'none')); }

type HeaderProps = { /** back to a view inside this page, not the page before it */ onBack?: () => void; title: string; sub?: string; right?: React.ReactNode; back?: boolean };
/** The page's header, and room for the live-location bar while it lies there: it covered the first lines and buttons of a page. */
export function Header(p: HeaderProps) { const room = useBarRoom(s => s.h); return <><PageHeader {...p} />{room ? <View style={{ height: room }} /> : null}</>; }
function PageHeader({ title, sub: given, right, back = true, onBack }: HeaderProps) {
  const nav = useNavigation<any>(); const ml = useModuleLine(); const sub = given ?? ml ?? undefined; /* 19 Dec taglines: the part's own line when the page has none (features.taglines OFF) */ const shown = useLexTitle(title); const rise = usePageMotion();
  const lone = (() => { try { const st = nav.getState?.(); return st?.type === 'stack' && !nav.canGoBack() && !/^(Main|ChatMain)$/.test(st.routes?.[st.index ?? 0]?.name ?? 'Main'); } catch { return false; } })();   // vl2 20 Dec: a page opened from a link is the first page; Back takes the person home
  const showBack = !!onBack || (back && nav.canGoBack()); const backHere = showBack || (back && lone); const goBack = onBack ?? (() => (nav.canGoBack() ? nav.goBack() : nav.reset({ index: 0, routes: [{ name: 'Main' }] })));
  // EM-04 #360 header variant: plain (today), large (bigger title) or centered (title always centred)
  const hv = (() => { try { return require('../theme/applyTheme').TOKENS.social?.variants?.header ?? 'plain'; } catch { return 'plain'; } })();
  const hl = headerLook(design(), isDark());   // R110 (vibeloop4): Saffron / Clean / Midnight titles; null = as before
  const center = hl?.align ? hl.align === 'center' : hv === 'centered' || !showBack;
  const sky = useSkyline('glow');
  // R190 full rebuild: the preview's header. Title on the left in the heading face, a round quiet back button, the note under it.
  if (sky) return (
    <View style={{ marginBottom: sky.space.l }}><View style={[st.header, { gap: sky.space.md, marginBottom: 0, minHeight: 48 }]}>
      {backHere ? <Pressable onPress={goBack} accessibilityRole="button" accessibilityLabel={$t("app.components.UI.back", "Back")} hitSlop={4}
        style={({ pressed }) => ({ width: 44, height: 44, borderRadius: sky.radius.pill, alignItems: 'center', justifyContent: 'center', backgroundColor: sky.c.surface2, opacity: pressed ? 0.7 : 1 })}><Icon name="back" size={18} color={sky.c.ink} /></Pressable> : null}
      <Fx on={rise} kind="rise" style={{ flex: 1, minWidth: 0 }}>
        <Text style={[sky.type.title, { color: sky.c.ink, fontFamily: sky.font.heading, textAlign: 'left' }, right && shown.length > 10 ? { fontSize: vfs(19), lineHeight: 28 } : null, Platform.OS === 'web' ? ({ overflowWrap: 'normal', wordBreak: 'normal' } as any) : null]} numberOfLines={3} adjustsFontSizeToFit minimumFontScale={0.7} accessibilityRole="header">{shown}</Text>{/* two lines: a long title is never cut (the web ignores adjustsFontSizeToFit) */}
        {sub && !right ? <Text style={[sky.type.small, { color: sky.c.inkSoft, fontFamily: sky.font.body, textAlign: 'left' }]}>{skyWords(skyText(sub)).text}</Text> : null}
      </Fx>
      <PageRules />{right}
    </View>
      {/* with buttons on the right the note gets its own full line, so they never squeeze it into a column */}
      {sub && right ? <Text style={[sky.type.small, { color: sky.c.inkSoft, fontFamily: sky.font.body, textAlign: 'left', marginTop: sky.space.xs }]}>{skyWords(skyText(sub)).text}</Text> : null}
    </View>
  );
  return (
    <View style={st.header}>
      {backHere ? <IconBtn name="back" onPress={goBack} label={$t("app.components.UI.back", "Back")} /> : right ? <View style={{ width: 44 }} /> : null}
      <Fx on={rise} kind="rise" style={{ flex: 1, alignItems: center ? 'center' : 'flex-start' }}>
        <Text style={[hv === 'large' ? T.h1 : T.h2, hl?.title]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.7} accessibilityRole="header">{shown}</Text>
        {hl?.bar ? <View style={{ width: 28, height: 3, backgroundColor: hl.bar, marginTop: 4 }} /> : null}
        {sub ? <Text style={[T.small, { marginTop: 2, textAlign: center ? 'center' : 'left' }]}>{lexText(sub)}</Text> : null}
      </Fx>
      <PageRules />{right}
    </View>
  );
}

export function IconBtn({ name, onPress, label, dark, badge, size = 44 }: { name: IconName; onPress?: () => void; label: string; dark?: boolean; badge?: number; size?: number }) {
  const held = useHeldTip(label), sz = useBtnSize(size); const glass = useSkyline('glow')?.glass;   // glass: a frosted circle, not the solid navy of dark
  return (
    <Pressable accessibilityRole="button" accessibilityLabel={badge ? `${label}, ${badge} new` : label} onPress={onPress} onLongPress={held} hitSlop={sz < 44 ? (44 - sz) / 2 : undefined} style={({ pressed }) => [{ width: sz, height: sz, borderRadius: sz / 2, alignItems: 'center', justifyContent: 'center', backgroundColor: dark ? 'rgba(255,255,255,0.12)' : glass ? glass.fill : C.surface, borderWidth: dark ? 0 : 1, borderColor: glass ? glass.line : C.line, opacity: pressed ? 0.7 : 1 }]}>
      <Icon name={name} size={20} color={dark ? '#fff' : C.ink} />
      {badge ? <View style={st.badge}><Text maxFontSizeMultiplier={1.4} style={{ color: inkOn(C.pink), fontSize: vfs(10), fontWeight: '700' }}>{badge}</Text></View> : null}
    </Pressable>
  );
}

/** holds: the card has its own buttons inside (lib/holds.ts). */
export function Card({ children, style, dark, onPress, holds }: { holds?: boolean; children: React.ReactNode; style?: ViewStyle | ViewStyle[]; dark?: boolean; onPress?: () => void }) {
  const sky = useSkyline('glow'); const frost = sky?.glass ? { backgroundColor: sky.glass.fill, borderColor: sky.glass.line, borderWidth: 1, ...(Platform.OS === 'web' ? ({ backdropFilter: `blur(${sky.glass.blur}px)`, WebkitBackdropFilter: `blur(${sky.glass.blur}px)` } as any) : null) } : null;   // R190 glass: a frosted card
  const shape = sky ? { ...(dark ? null : { backgroundColor: sky.c.surface, borderColor: sky.c.line }), borderRadius: sky.radius.card, padding: sky.space.l, ...(sky.mode === 'light' ? sky.shadow.card : { shadowOpacity: 0, elevation: 0 }) } : null;   // R190 full rebuild: the preview's card (solid modes; glass frosts over it)
  const base = [st.card, cardLook(design(), isDark()), React.isValidElement(children) && children.type === Row && st.lone, dark && { backgroundColor: C.night, borderColor: C.ink }, shape, frost, style];   // R108: the design's card shape
  return onPress ? <PressScale {...(holds || tapsInside(children) ? HOLDS : { accessibilityRole: 'button' as const })} onPress={oneTap(onPress)} scaleTo={0.98} style={base}>{children}</PressScale> : <View style={base}>{children}</View>;
}

/** The design's own buttons and chips (the eleven); null = as before. */
export const ctl = () => controls(design(), { main: C.violet, ink: C.ink, line: C.line, surface: C.surface });
export function Btn({ title, onPress, kind = 'prism', icon, disabled, style, small, iconOnly, hint }: { /** R187: the icon alone (narrow headers); the title stays the screen-reader label */ iconOnly?: boolean; /** what the press does, for a screen reader, when the title alone doesn't say */ hint?: string; title: string; onPress?: () => void; kind?: 'prism' | 'ink' | 'ghost' | 'lime' | 'danger'; icon?: IconName; disabled?: boolean; style?: ViewStyle; small?: boolean }) {
  // owner 22 Dec (simple): one tap = one action. While the press is still working (a promise) or within 250 ms (a bounce), more taps do nothing; steppers still count every deliberate tap.
  const busy = React.useRef(0);
  const bk = useScreenKey(); const once = onPress ? () => { const now = Date.now(); if (busy.current > now) return; busy.current = now + 250; if (kind !== 'ghost') clearEdited(bk); let r: any; try { r = (onPress as any)(); } catch (e) { busy.current = 0; throw e; }
    if (r && typeof r.then === 'function') { busy.current = Infinity; r.then(() => { busy.current = Date.now() + 300; }, (e: any) => { busy.current = 0; tellPress(e); }); } } : undefined;
  const tap = once && kind !== 'ghost' ? () => { buzz(); once(); } : once;      // owner polish 19 Dec: a light tap on book, pay, send, confirm (hapticControls + the person's choice; off: nothing)
  const sky = useSkyline('glow'); const w = sky ? skyWords(title) : null; if (w?.icon && !icon) icon = w.icon;   // R190: a leading tick/cross/star in the words becomes the icon
  const h = sky ? (small ? 44 : 50) : small ? 44 : 54, lines = titleLines(w?.text ?? title); const k = ctl();   // 44: the touch rule (conform check, 13 Dec)
  const off = !!sky && !!disabled && kind === 'prism';   // conform check 13 Dec: a main button that can't be pressed is a quiet flat pill, so its words stay readable in dark and glass
  const fg = sky ? (off ? sky.c.inkSoft : kind === 'ghost' ? sky.c.ink : kind === 'ink' ? readOn(sky.c.accent, sky.c.surface2) : kind === 'prism' ? mainOf(sky.c).ink : kind === 'danger' ? inkOn(sky.c.danger) : sky.c.onAccent) : kind === 'ghost' ? C.ink : kind === 'lime' ? C.ink : '#fff';
  const content = (
    <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 8, minHeight: h, paddingVertical: sky && lines === 2 ? 4 : 0, paddingHorizontal: iconOnly && icon ? 12 : small ? 14 : 20 }}>
      {icon ? <Icon name={icon} size={small ? 16 : 19} color={fg} /> : null}
      {iconOnly && icon ? null : <Text maxFontSizeMultiplier={1.4} numberOfLines={sky ? lines : undefined} adjustsFontSizeToFit={!!sky} minimumFontScale={0.7} style={{ color: fg, fontWeight: '700', fontSize: sky ? (small ? 13 : 15) : small ? 14 : 16, letterSpacing: 0, fontFamily: sky?.font.body, flexShrink: 1, textAlign: lines === 2 ? 'center' : undefined }}><Lx s={w?.text ?? title} /></Text>}
    </View>
  );
  const bg = kind === 'ink' ? C.night : kind === 'ghost' ? C.surface : kind === 'lime' ? C.lime : kind === 'danger' ? C.danger : undefined;
  // R190 full rebuild: pills. Main = the brand gradient with its glow; ghost = outline; ink = quiet accent fill; lime = accent 2; danger = red.
  if (sky) {
    const fill = off ? sky.c.surface2 : kind === 'ghost' ? 'transparent' : kind === 'ink' ? sky.c.surface2 : kind === 'lime' ? sky.c.accent2 : kind === 'danger' ? sky.c.danger : undefined;
    return (
      <PressScale accessibilityRole="button" accessibilityLabel={title} accessibilityHint={hint} disabled={disabled} onPress={tap} style={[{ maxWidth: '100%', borderRadius: sky.radius.pill, opacity: disabled && !off ? 0.45 : 1, backgroundColor: fill, borderWidth: kind === 'ghost' || off ? 1 : 0, borderColor: sky.c.line }, kind === 'prism' && !small && sky.mode === 'light' && !disabled && sky.shadow.cta, style]}>
        {kind === 'prism' && !off ? <LinearGradient colors={mainOf(sky.c).grad as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={{ borderRadius: sky.radius.pill }}>{content}</LinearGradient> : content}
      </PressScale>
    );
  }
  return (
    <PressScale accessibilityRole="button" accessibilityLabel={title} accessibilityHint={hint} disabled={disabled} onPress={tap} style={[{ borderRadius: k ? k.r : small ? 14 : 18, overflow: 'hidden', opacity: disabled ? 0.4 : 1, backgroundColor: bg, borderWidth: kind === 'ghost' ? 1 : 0, borderColor: C.line }, style]}>
      {kind === 'prism' ? <LinearGradient colors={PRISM as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }}>{content}</LinearGradient> : content}
    </PressScale>
  );
}

/** R187 §27: a chip is 40 tall, so 2 more above and below makes a 44pt touch target; a long (Indic) label stays on one line inside it. */
const PRESSED = { opacity: 0.7 };
const CHIP_SLOP = { top: 2, bottom: 2 };
export function Chip({ label, active, onPress, onLongPress, color = C.violet, icon, says }: { label: string; active?: boolean; onPress?: () => void; /** a long press, for a second action such as remove (28 Dec) */ onLongPress?: () => void; color?: string; icon?: IconName; /** read out instead of the label */ says?: string }) {
  const k = ctl(); const onC = k?.onInk ? C.ink : inkOn(C.pink); const sky = useSkyline('glow');
  // R190 full rebuild: quiet filled pills; the chosen one takes the accent.
  if (sky) return (
    <Pressable onPress={onPress} onLongPress={onLongPress} accessibilityRole="button" accessibilityLabel={says} accessibilityState={{ selected: !!active }} hitSlop={CHIP_SLOP} style={({ pressed }) => [st.chip, { height: tall(44, 1.4), borderWidth: 0, paddingHorizontal: sky.space.l, backgroundColor: active ? mainOf(sky.c).fill : sky.c.surface2 }, pressed && PRESSED]}>
      {(icon ?? skyWords(label).icon) ? <Icon name={(icon ?? skyWords(label).icon)!} size={14} color={active ? mainOf(sky.c).ink : sky.c.inkSoft} /> : null}
      <Text maxFontSizeMultiplier={1.4} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={[sky.type.label, { flexShrink: 1, fontWeight: active ? '700' : '600', color: active ? mainOf(sky.c).ink : sky.c.ink, fontFamily: sky.font.body }]}><Lx s={skyWords(label).text} /></Text>
    </Pressable>
  );
  return (
    <Pressable onPress={onPress} onLongPress={onLongPress} accessibilityRole="button" accessibilityLabel={says} accessibilityState={{ selected: !!active }} hitSlop={CHIP_SLOP} style={({ pressed }) => [st.chip, k?.chip, active && (k?.on ?? { backgroundColor: C.pink, borderColor: C.pink }), pressed && PRESSED]}>
      {icon ? <Icon name={icon} size={14} color={active ? onC : color} /> : null}
      <Text maxFontSizeMultiplier={1.4} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={{ flexShrink: 1, fontSize: vfs(14), fontWeight: active ? '700' : '500', color: active ? onC : C.ink }}><Lx s={label} /></Text>
    </Pressable>
  );
}

export function Tag({ label, color: given = C.violet, bg = C.violetSoft }: { label: string; color?: string; bg?: string }) {
  const color = bg === C.lime && given === C.ink ? onSpark(given) : bg === C.danger && given === '#fff' ? inkOn(bg) : readOn(given, bg);   // the spark is accent blue in Skyline: dark ink on it was hard to read
  const sky = useSkyline('glow'); const w = sky ? skyWords(label) : null;   // R190: a tick/cross/star in the label is drawn as an icon
  // The outer box follows the place it is put in: beside a title it is centred (pinned to the top in 70 rows before, 26 Dec), under a title it stays left; the pill itself never stretches.
  return <View style={{ flexDirection: 'row', alignItems: 'center', maxWidth: '100%' }}><View style={{ flexShrink: 1, flexDirection: 'row', alignItems: 'center', gap: 4, paddingHorizontal: vsp(9), paddingVertical: vsp(4), borderRadius: R.pill, backgroundColor: bg }}>{w?.icon ? <Icon name={w.icon} size={11} color={color} /> : null}<Text maxFontSizeMultiplier={1.4} style={{ flexShrink: 1, fontSize: vfs(11), fontWeight: '700', color, letterSpacing: 0.2 }}>{w?.text ?? label}</Text></View></View>;
}
export const DemoTag = () => <Tag label={$t("app.components.UI.demo_data", "DEMO DATA")} color={C.inkSoft} bg={skyTint('#ECE9F5')} />;
export const SyntheticTag = () => { const sky = useSkyline('glow'); return <Tag label={sky ? $t("app.components.UI.ai_generated_plain", "AI-generated") : $t("app.components.UI.ai_generated", "AI-GENERATED")} color={C.pink} bg={C.pinkSoft} />; };

/** A load that failed (network/server): the message plus a way to try again. Not the "not ready" notice. */
export function LoadError({ msg, onRetry, style }: { msg: string; onRetry?: () => void; style?: ViewStyle }) {
  return <Card style={style}><Text style={T.small}>{msg}</Text>{onRetry ? <Btn small kind="ghost" title={$t("app.components.UI.try_again", "Try again")} icon="undo" onPress={onRetry} style={{ marginTop: 8, alignSelf: 'flex-start' }} /> : null}</Card>;
}

/** R114: the admin's remark for a feature switch, as plain text; nothing when remarks are off or no note is set. */
export function Remark({ feature, style }: { feature: string; style?: any }) {
  const r = useConfig(c => remarkFor(c.cfg.features as any, (c.cfg as any).remarks, { feature }));
  return r ? <Text style={[T.small, { color: C.ink, marginTop: 6, textAlign: 'center' }, style]}>{r}</Text> : null;
}
/** "Not ready" notice for features that need servers not connected yet. Hidden from users unless the admin switch
 *  features.showNotReady is on (for testers). `always` keeps real warnings/errors visible. */
export function NotReady({ feature, why, fallback, always, featureKey }: { feature: string; why: string; fallback?: string; always?: boolean; /** R114: the switch key whose admin remark to show */ featureKey?: string }) {
  const show = useConfig(c => (c.cfg.features as any)?.showNotReady === true);
  const remark = useConfig(c => (featureKey ? remarkFor(c.cfg.features as any, (c.cfg as any).remarks, { feature: featureKey }) : null));
  const sky = useSkyline('glow');   // R190: a quiet Skyline note (soft fill, no yellow edge) for a part of a screen that is off
  if (!always && !show) return null;
  return (
    <View style={[st.notReady, sky && { backgroundColor: sky.c.surface2, borderWidth: 0, borderRadius: sky.radius.input, alignItems: 'flex-start' }]}>
      <FirstLine of={vfs(13)}><Icon name="flag" size={18} color={sky ? sky.c.inkSoft : C.tangerine} /></FirstLine>
      <View style={{ flex: 1 }}>
        <Text style={{ fontWeight: '700', color: C.ink, fontSize: vfs(13) }}>{always ? feature : `${feature} — not ready yet`}</Text>
        <Text style={[T.small, { marginTop: 2 }]}>{why}{fallback ? ` Manual path: ${fallback}` : ''}</Text>
        {remark ? <Text style={[T.small, { marginTop: 4, color: C.ink }]}>{remark}</Text> : null}
      </View>
    </View>
  );
}

export function ScoreRing({ score, size = 120, stroke = 12, dark, label = 'Loop Score', target }: { score: number | null; size?: number; stroke?: number; dark?: boolean; label?: string; target?: number }) {
  const gid = 'ring' + React.useId().replace(/[^a-zA-Z0-9]/g, '');
  const r = (size - stroke) / 2, c = 2 * Math.PI * r, pct = score === null ? 0 : score / 100; const ringC = (x: string) => dark ? sparkOnHero(x) : x;   // on a Skyline hero the ring was blue on blue
  return (
    <View style={{ width: size, height: size, alignItems: 'center', justifyContent: 'center' }}>
      <Svg width={size} height={size} style={{ position: 'absolute', transform: [{ rotate: '-90deg' }] }}>
        <Defs><SG id={gid} x1="0" y1="0" x2="1" y2="1"><Stop offset="0" stopColor={ringC(PRISM[0])} /><Stop offset="0.6" stopColor={ringC(PRISM[1])} /><Stop offset="1" stopColor={ringC(PRISM[2])} /></SG></Defs>
        <Circle cx={size / 2} cy={size / 2} r={r} stroke={dark ? 'rgba(255,255,255,0.12)' : C.line} strokeWidth={stroke} fill="none" />
        <Circle cx={size / 2} cy={size / 2} r={r} stroke={`url(#${gid})`} strokeWidth={stroke} fill="none" strokeDasharray={`${c * pct} ${c}`} strokeLinecap="round" />
        {target ? <Circle cx={size / 2 + r * Math.cos(2 * Math.PI * target / 100)} cy={size / 2 + r * Math.sin(2 * Math.PI * target / 100)} r={stroke / 2.6} fill={dark && skylineOn() ? C.violet : C.lime} /> : null}
      </Svg>
      <Text style={{ fontSize: size * 0.27, fontWeight: '700', color: dark ? '#fff' : C.ink, letterSpacing: -1 }}>{score === null ? '—' : score}</Text>
      <Text style={{ fontSize: Math.max(11, size * 0.08), fontWeight: '700', color: dark ? '#fff' : C.inkSoft }}>{score === null ? 'Need 3+ reactions' : label}</Text>
    </View>
  );
}

export function Avatar({ name, hue = 260, size = 36, ring, uri, radius }: { name: string; hue?: number; size?: number; ring?: boolean; uri?: string | null; radius?: number }) {
  const al = avatarLook(design(), size); const rad = radius ?? (al ? al.radius : size / 2); const ringC = al?.ring ?? C.lime;   // R110 (vibeloop4): Saffron squares; null = today. radius: a screen's own shape (R190 Skyline profile)
  const [broken, setBroken] = React.useState<string | null>(null);      // UX gap 15 (avatarFallback, OFF): a picture that fails to load shows the letter, not an empty circle
  if (uri && broken !== uri) return <View style={{ width: size, height: size, borderRadius: rad, padding: ring ? 2 : 0, backgroundColor: ring ? ringC : 'transparent' }}><Image source={{ uri: picture(require('../lib/showUrl').showUrl(uri), size) }} onError={() => { if (useConfig.getState().cfg.features?.avatarFallback === true) setBroken(uri); }} style={{ flex: 1, borderRadius: al || radius !== undefined ? rad : size, borderWidth: ring ? 2 : 0, borderColor: C.bg }} accessibilityLabel={`${name} photo`} /></View>;
  return (
    <View style={{ width: size, height: size, borderRadius: rad, padding: ring ? 2 : 0, backgroundColor: ring ? ringC : 'transparent' }}>
      <LinearGradient colors={[hsl(skyHue(hue), 45, 62), hsl(skyHue(hue + 30), 40, 46)]} style={{ flex: 1, borderRadius: al || radius !== undefined ? rad : size, alignItems: 'center', justifyContent: 'center', borderWidth: ring ? 2 : 0, borderColor: C.bg }}>
        <Text aria-hidden style={{ color: '#fff', fontWeight: '700', fontSize: size * 0.38 }}>{name.slice(0, 1)}</Text>
      </LinearGradient>
    </View>
  );
}

/** Generated cover art for a draft — abstract shapes, no stock imagery. */
export function Thumb({ hue, w = 120, h = 180, label, children, radius = R.md }: { hue: number; w?: number | string; h?: number; label?: string; children?: React.ReactNode; radius?: number }) {
  return (
    <View style={{ width: w as any, height: h, borderRadius: radius, overflow: 'hidden', backgroundColor: C.night }}>
      <LinearGradient colors={[hsl(hue, 42, 56), hsl(hue + 30, 38, 38), '#0E1838']} locations={[0, 0.55, 1]} start={{ x: 0, y: 0 }} end={{ x: 0.8, y: 1 }} style={StyleSheet.absoluteFill} />
      <Svg width="100%" height="100%" viewBox="0 0 100 150" preserveAspectRatio="xMidYMid slice" style={StyleSheet.absoluteFill}>
        <Circle cx="78" cy="30" r="26" fill="rgba(255,255,255,0.16)" />
        <Circle cx="20" cy="95" r="34" fill="rgba(255,255,255,0.08)" />
        <Path d="M0 120 Q30 100 55 118 T100 110 V150 H0z" fill="rgba(18,15,36,0.35)" />
      </Svg>
      {label ? <Text numberOfLines={2} style={{ position: 'absolute', left: 10, right: 10, bottom: 10, color: '#fff', fontWeight: '700', fontSize: vfs(13), letterSpacing: -0.2 }}>{label}</Text> : null}
      {children}
    </View>
  );
}

export function Section({ title, action, onAction, children }: { title: string; action?: string; onAction?: () => void; children: React.ReactNode }) {
  const sky = useSkyline('glow');
  // R190 full rebuild: section title in the heading face, its action as an accent link on the same baseline.
  if (sky) return (
    <View style={{ marginTop: sky.space.xxl }}>
      <View style={{ flexDirection: 'row', alignItems: 'baseline', gap: sky.space.md, marginBottom: sky.space.md }}>
        <Text style={[sky.type.h3, { flex: 1, color: sky.c.ink, fontFamily: sky.font.heading, textAlign: 'left' }]}>{typeof title === "string" ? lexText(title) : title}</Text>
        {action ? <Pressable accessibilityRole="button" onPress={onAction} hitSlop={10} style={TAP44}><Text style={[sky.type.label, { color: readOn(sky.c.accent, sky.c.bg), fontWeight: '700', fontFamily: sky.font.body }]}>{action}</Text></Pressable> : null}
      </View>
      {children}
    </View>
  );
  return (
    <View style={{ marginTop: S.xl }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', marginBottom: S.md }}>
        <Text style={[T.h3, { flex: 1 }]}>{typeof title === "string" ? lexText(title) : title}</Text>
        {action ? <Pressable accessibilityRole="button" onPress={onAction} style={TAP44}><Text style={{ color: linkInk(), fontWeight: '700', fontSize: vfs(13) }}>{action}</Text></Pressable> : null}
      </View>
      {children}
    </View>
  );
}

export function Bar({ pct, color = C.violet, h = 8, bg = C.line }: { pct: number; color?: string; h?: number; bg?: string }) {
  return <View style={{ height: h, borderRadius: h, backgroundColor: bg, overflow: 'hidden' }}><View style={{ width: `${Math.max(0, Math.min(100, pct))}%`, height: h, borderRadius: h, backgroundColor: color }} /></View>;
}

export function Toggle({ value, onChange, label }: { value: boolean; onChange: (v: boolean) => void; label: string }) {
  const sky = useSkyline('glow');
  // R190 full rebuild: the preview's switch: accent track when on, a soft track when off. In dark and glass the accent is a
  // light tint, so the knob of a switch that is on is the dark on-accent ink (a white knob vanished on it).
  if (sky?.c.main) return <LoopSwitch c={sky.c} value={value} label={label} onPress={() => { buzz(); onChange(!value); }} />;
  if (sky) return (
    <Pressable accessibilityRole="switch" accessibilityLabel={label} accessibilityState={{ checked: value }} aria-checked={value} onPress={() => { buzz(); onChange(!value); }} hitSlop={8} style={{ width: 48, height: 28, borderRadius: sky.radius.pill, padding: sky.space.xxs, backgroundColor: value ? sky.c.accent : sky.c.line, justifyContent: 'center' }}>
      <View style={{ width: 22, height: 22, borderRadius: sky.radius.pill, backgroundColor: value && sky.mode !== 'light' ? sky.c.onAccent : '#fff', transform: [{ translateX: value ? (isRtl() ? -20 : 20) : 0 }] }} />
    </Pressable>
  );
  return (
    <Pressable accessibilityRole="switch" accessibilityLabel={label} accessibilityState={{ checked: value }} aria-checked={value} onPress={() => { buzz(); onChange(!value); }} hitSlop={8} style={{ width: 50, height: 30, borderRadius: 15, padding: vsp(3), backgroundColor: value ? C.violet : C.line, justifyContent: 'center' }}>
      <View style={{ width: 24, height: 24, borderRadius: 12, backgroundColor: '#fff', transform: [{ translateX: value ? (isRtl() ? -20 : 20) : 0 }], shadowColor: '#000', shadowOpacity: 0.15, shadowRadius: 3, shadowOffset: { width: 0, height: 1 } }} />
    </Pressable>
  );
}

/** A switch with its words on the screen. Toggle alone has them for screen readers only: use it where a Row beside it says what it is. */
export function ToggleRow({ value, onChange, label }: { value: boolean; onChange: (v: boolean) => void; label: string }) {
  const sky = useSkyline('glow');
  if (sky) return <View style={{ flexDirection: 'row', alignItems: 'center', gap: sky.space.md, minHeight: 48 }}>
    <Pressable accessible={false} onPress={() => onChange(!value)} style={{ flex: 1, minWidth: 0 }}><Text style={[sky.type.body, { color: sky.c.ink, fontWeight: '600', fontFamily: sky.font.body, textAlign: 'left' }]}>{label}</Text></Pressable><Toggle value={value} onChange={onChange} label={label} /></View>;
  return <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, minHeight: 44, marginVertical: 2 }}>
    <Pressable accessible={false} onPress={() => onChange(!value)} style={{ flex: 1, minWidth: 0 }}><Text style={{ color: C.ink, fontWeight: '600' }}>{label}</Text></Pressable><Toggle value={value} onChange={onChange} label={label} /></View>;
}

export function Field(p: TextInputProps & { label?: string; labelPlain?: boolean; labelStyle?: TextStyle }) {      // labelPlain/labelStyle: a screen's own label (R190 Skyline); none = today
  const ek = useScreenKey(); if (p.onChangeText) { const own = p.onChangeText; p = { ...p, onChangeText: (v: string) => { markEdited(ek); own(v); } }; }   // 26 Dec: leave-without-saving guard (lib/unsaved)
  const sky = useSkyline('glow'); const [focus, setFocus] = React.useState(false); const host = React.useContext(ScrollHostCtx); const box = React.useRef<any>(null);      // keyboard: the box comes above it
  const lid = 'fld' + React.useId().replace(/[^a-zA-Z0-9]/g, '');     // A11Y-1: the visible label names its box (screen readers, getByLabel)
  const link = p.label ? { 'aria-labelledby': lid, accessibilityLabelledBy: lid } as any : null;
  // R190 full rebuild: a sentence-case label above a soft filled box; the border takes the accent while typing.
  // 13 Dec conform: a long example sentence wraps onto a second line instead of being cut (Enter still sends; not for passwords)
  const wrap = !!sky && !p.multiline && !p.secureTextEntry && (p.placeholder?.length ?? 0) > 34;
  if (sky) return (
    <View ref={box} collapsable={false} style={{ marginBottom: sky.space.md }}>
      {p.label ? <Text nativeID={lid} style={[sky.type.label, { color: sky.c.main ? sky.c.ink : sky.c.inkSoft, marginBottom: sky.space.s, fontFamily: sky.font.body, textAlign: 'left' }, p.labelStyle]}>{p.label}</Text> : null}
      <TextInput placeholderTextColor={sky.c.inkSoft} accessibilityLabel={p.label ?? p.placeholder} {...link} {...p} onFocus={e => { setFocus(true); host?.focus?.(box.current); p.onFocus?.(e); }} onBlur={e => { setFocus(false); p.onBlur?.(e); }}
        style={[st.input, { height: tall(50), borderRadius: sky.radius.input, backgroundColor: sky.c.surface2, borderColor: focus ? sky.c.accent : sky.c.line, color: sky.c.ink, fontWeight: '500', fontFamily: sky.font.body }, boxOf(sky.c, focus), p.multiline && { height: 96, textAlignVertical: 'top', paddingTop: vsp(14) }, wrap && { height: undefined, minHeight: tall(50), paddingVertical: vsp(12) }, p.style as any]}
        {...(wrap ? { multiline: true, blurOnSubmit: p.blurOnSubmit ?? true, returnKeyType: p.returnKeyType ?? 'done' } : null)} />
    </View>
  );
  return (
    <View ref={box} collapsable={false} style={{ marginBottom: S.md }}>
      {p.label ? <Text nativeID={lid} style={[T.tiny, { marginBottom: 6 }, p.labelStyle]}>{p.labelPlain ? p.label : p.label.toUpperCase()}</Text> : null}
      <TextInput placeholderTextColor={C.inkSoft} accessibilityLabel={p.label ?? p.placeholder} {...link} {...p} onFocus={e => { host?.focus?.(box.current); p.onFocus?.(e); }} style={[st.input, ctl() && { borderRadius: Math.min(24, ctl()!.r) }, p.multiline && { height: 96, textAlignVertical: 'top', paddingTop: vsp(14) }, p.style as any]} />
    </View>
  );
}
Field.isBox = true;   // components/FieldRow puts the buttons beside it on its middle

export function Row({ icon, title, sub, right, onPress, tint = C.violet }: { icon?: IconName; title: string; sub?: string; right?: React.ReactNode; onPress?: () => void; tint?: string }) {
  const sky = useSkyline('glow'); const skyTitle = useLexTitle(title); const loop = useSwitchUI('loopLook') && tint === C.violet;      // LoopVib look: a full colour made from the sign, so a line keeps its colour everywhere; a warning keeps its own
  // R190 full rebuild: a list line. Soft square icon tile, title and note on the left edge, the control or chevron centred on the right.
  if (sky) {
    const line = (<>
      {icon ? <View style={{ width: 40, height: 40, borderRadius: sky.radius.chip, alignItems: 'center', justifyContent: 'center', backgroundColor: loop ? tileOf(icon) : tint + '1F' }}><Icon name={icon} size={19} color={loop ? '#0A0F1E' : tint} /></View> : null}
      <View style={{ flex: 1, minWidth: 0 }}>
        <Text style={[sky.type.body, { fontWeight: '600', color: sky.c.ink, fontFamily: sky.font.body, textAlign: 'left' }]}>{skyWords(skyTitle).text}</Text>
        {sub ? <Text style={[sky.type.small, { color: sky.c.inkSoft, fontFamily: sky.font.body, textAlign: 'left' }]} numberOfLines={PixelRatio.getFontScale() > 1.2 ? undefined : 10}>{skyWords(skyText(sub)).text}</Text> : null}
      </View>
      {right ?? (onPress ? <Icon name="chevron" size={18} color={sky.c.inkSoft} /> : null)}
    </>);
    // The line's own words are its name for a screen reader (no accessibilityLabel): a label repeating them with a comma between failed the WCAG name check on 33 rows (vibeloop5, 27 Dec).
    const box = { flexDirection: 'row' as const, alignItems: 'center' as const, gap: sky.space.md, minHeight: 56, paddingVertical: sky.space.sm };
    return onPress ? <Pressable {...(tapsInside(right) ? HOLDS : null)} onPress={oneTap(onPress)} accessibilityRole="button" style={({ pressed }) => [box, pressed && { opacity: 0.7 }]}>{line}</Pressable> : <View style={box}>{line}</View>;
  }
  const inner = (<>
      {icon ? <View style={[st.rowIcon, { backgroundColor: tint + '14', borderColor: tint + '2E' }]}><Icon name={icon} size={20} color={tint} /></View> : null}
      <View style={{ flex: 1 }}>
        <Text style={{ fontWeight: '700', fontSize: vfs(15), color: C.ink }}>{skyTitle}</Text>
        {sub ? <Text style={[T.small, { marginTop: 2 }]} numberOfLines={PixelRatio.getFontScale() > 1.2 ? undefined : 2}>{lexText(sub)}</Text> : null}
      </View>
      {right ?? (onPress ? <Icon name="chevron" size={18} color={C.inkSoft} /> : null)}
  </>);
  // Rows without an action are plain Views, so controls inside them (toggles, chips) stay interactive on every platform.
  return onPress ? <Pressable {...(tapsInside(right) ? HOLDS : null)} onPress={onPress} accessibilityRole="button" style={({ pressed }) => [st.row, pressed && { opacity: 0.7 }]}>{inner}</Pressable> : <View style={st.row}>{inner}</View>;
}

export function Toast({ msg, kind = 'ok' }: { msg: string | null; kind?: 'ok' | 'err' }) {
  const mo = useMotion('both.toasts'); const logo = useSwitchUI('notifyLook');
  if (!msg) return null;
  return (
    <Fx on={mo} kind="rise" trigger={msg} style={[st.toast, { backgroundColor: kind === 'ok' ? C.ink : C.danger }]}>
      {logo ? <Image source={require('../../assets/icon.png')} style={{ width: 18, height: 18, borderRadius: SKY_RADIUS.chip / 2 }} accessibilityLabel={$t("app.components.UI.loopvib", "LoopVib")} /> : null /* owner GO 15 Dec: LoopVib logo on toasts (features.notifyLook, OFF) */}
      <Icon name={kind === 'ok' ? 'check' : 'close'} size={16} color={inkOn(kind === 'ok' ? C.ink : C.danger)} />
      <Text accessibilityLiveRegion="polite" style={{ color: inkOn(kind === 'ok' ? C.ink : C.danger)/* dark: the bar is light, white words vanished on it */, fontWeight: '700', flex: 1 }}>{msg}</Text>
    </Fx>
  );
}
export function useToast() {
  const [t, setT] = React.useState<{ msg: string; kind: 'ok' | 'err' } | null>(null);
  const later = React.useRef(oneTimer()).current;   // a second message stays its full time
  const show = (msg: string, kind: 'ok' | 'err' = 'ok') => { setT({ msg, kind }); later(() => setT(null), 2600); };
  return { toast: <Toast msg={t?.msg ?? null} kind={t?.kind} />, show };
}

/** Shared list state: a spinner while loading, an error card with Try again, or the empty text — only after a successful empty load. */
/** R166: a state's VibeMark, only when staff published art for it while VibeMarks is on; otherwise nothing at all (today's look). */
const FestBack = ({ page }: { page?: string }) => { const { FestBack: B } = require('./FestivalDay'); return <B side="glow" page={page} />; };
const FestMark = ({ children, size }: { children: React.ReactNode; size?: number }) => { const { FestMark: M } = require('./FestivalDay'); return <M size={size}>{children}</M>; };
const StateMark = ({ id }: { id: string }) => { const { MarkOr } = require('./Mark'); return <MarkOr id={id} size={40}>{null}</MarkOr>; };
export function LoadState({ loading, err, onRetry, empty, offline, mark, action, onAction }: { loading?: boolean; err?: string | null; onRetry?: () => void; empty?: string | null; offline?: boolean;
  /** R166: the VL_STATE_* mark for this screen's empty state (e.g. VL_STATE_NO_MESSAGES) */ mark?: string;
  /** What to do next when the list is truly empty: the words on the button and where it leads (same names as EmptyNote). */ action?: string; onAction?: () => void }) {
  const moSkel = useMotion('both.loading_lists'); const moErr = useMotion('both.error_card'); const moEmpty = useMotion('both.empty_states');
  const sky = useSkyline('glow');
  // R190 #37: Skyline's empty state is a centred icon tile over the words (staff art for the state still wins when published).
  const next = empty && action && onAction ? <Btn small kind="ghost" title={action} onPress={onAction} style={{ marginTop: S.sm, alignSelf: sky ? 'center' : 'flex-start' }} /> : null;
  const emptyBody = empty ? (sky
    ? <View style={{ alignItems: 'center', paddingVertical: sky.space.xl, paddingHorizontal: sky.space.l }}>
        {mark ? <StateMark id={mark} /> : null}
        <View style={{ width: 56, height: 56, borderRadius: sky.radius.tile, backgroundColor: sky.c.surface2, alignItems: 'center', justifyContent: 'center', marginBottom: sky.space.m }}><FestMark size={44}><Icon name="spark" size={24} color={sky.c.inkSoft} /></FestMark></View>
        <Text style={[T.small, { textAlign: 'center' }]}>{empty}</Text>
        <Tagline place="empty" style={{ textAlign: 'center', marginTop: sky.space.s }} />
        {next}
      </View>
    : <>{mark ? <StateMark id={mark} /> : null}<Text style={T.small}>{empty}</Text>{next}</>) : null;
  const emptyLine = empty && !sky ? <Tagline place="empty" /> : null;   // 19 Dec taglines (OFF)
  if (loading && moSkel) return <View accessibilityLabel={$t("app.components.UI.loading", "Loading")}><SkeletonCard media={false} /><SkeletonCard media={false} /><Tagline place="loading" style={{ textAlign: 'center' }} /></View>;
  if (err && !offline && moErr) return <Fx on kind="wobble" trigger={err}><Card style={{ marginVertical: S.sm }}><StateMark id="VL_SYSTEM_ERROR" /><Text style={[T.small, { color: sky ? sky.c.danger : C.danger }]} accessibilityLiveRegion="polite">{err}</Text>{onRetry ? <Btn small kind="ghost" title={$t("app.components.UI.try_again", "Try again")} onPress={onRetry} style={{ marginTop: 8 }} /> : null}</Card></Fx>;
  if (!loading && !err && !offline && empty && moEmpty && emptyLine) return <Fx on kind="rise">{emptyBody}{emptyLine}</Fx>;
  if (!loading && !err && !offline && empty && moEmpty) return <Fx on kind="rise">{emptyBody}</Fx>;
  if (offline) return <Card style={{ marginVertical: S.sm }}><StateMark id="VL_STATE_NO_INTERNET_CONNECTION" /><Text style={T.small}>{$t("app.components.UI.you_re_offline_connect_to_load_this", "You're offline — connect to load this.")}</Text>{onRetry ? <Btn small kind="ghost" title={$t("app.components.UI.try_again", "Try again")} onPress={onRetry} style={{ marginTop: 8 }} /> : null}</Card>;
  if (loading) return <View style={{ paddingVertical: S.lg, alignItems: 'center' }} accessibilityLabel={$t("app.components.UI.loading", "Loading")}><ActivityIndicator color={C.violet} /></View>;
  if (err) return <Card style={{ marginVertical: S.sm }}><StateMark id="VL_SYSTEM_ERROR" /><Text style={[T.small, { color: sky ? sky.c.danger : C.danger }]} accessibilityLiveRegion="polite">{err}</Text>{onRetry ? <Btn small kind="ghost" title={$t("app.components.UI.try_again", "Try again")} onPress={onRetry} style={{ marginTop: 8 }} /> : null}</Card>;
  return emptyLine ? <>{emptyBody}{emptyLine}</> : emptyBody;
}

/** v6 pill segmented control (grey track, white raised selection) — status filters like Live / Completed / Cancelled. */
export function Segmented<K extends string>({ options, value, onChange, style }: { options: { key: K; label: string; count?: number }[]; value: K; onChange: (k: K) => void; style?: ViewStyle }) {
  const sky = useSkyline('glow'); const { width, fontScale } = usePageWindow(), rows = tabRows(options.map(o => o.label), width, fontScale);
  // R190 full rebuild: a quiet pill track; the chosen tab is the brand gradient.
  if (sky) return (
    <View style={[seg.track, { flexWrap: rows ? 'wrap' : 'nowrap', borderRadius: rows ? 24 : sky.radius.pill, backgroundColor: sky.c.surface2, borderWidth: 0, padding: sky.space.xs }, style]} accessibilityRole="tablist">
      {options.map(o => { const on = o.key === value; const words = <Text style={[sky.type.label, { color: on ? pickOf(sky.c, sky.mode).ink : sky.c.inkSoft, fontWeight: on ? '700' : '600', fontFamily: sky.font.body, textAlign: 'center' }]} numberOfLines={titleLines(o.label, 10)} adjustsFontSizeToFit minimumFontScale={0.7}><Lx s={o.label} />{o.count ? ` · ${o.count}` : ''}</Text>; return (
        <Pressable key={o.key} onPress={() => onChange(o.key)} accessibilityRole="tab" accessibilityState={{ selected: on }} aria-selected={on} accessibilityLabel={o.label} style={{ ...(rows ? { flexGrow: 1, flexBasis: '46%' as const } : { flex: 1 }), minHeight: 44, borderRadius: sky.radius.pill, overflow: 'hidden' }}>
          {on ? <LinearGradient colors={pickOf(sky.c, sky.mode).grad as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={{ flex: 1, alignItems: 'center', justifyContent: 'center', paddingHorizontal: sky.space.sm }}>{words}</LinearGradient>
            : <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', paddingHorizontal: sky.space.sm }}>{words}</View>}
        </Pressable>); })}
    </View>
  );
  return (
    <View style={[seg.track, ctl() && { borderRadius: ctl()!.r }, style]} accessibilityRole="tablist">
      {options.map(o => { const on = o.key === value; return (
        <Pressable key={o.key} onPress={() => onChange(o.key)} accessibilityRole="tab" accessibilityState={{ selected: on }} aria-selected={on} accessibilityLabel={o.label} style={[seg.item, on && seg.on, on && shadow, ctl() && { borderRadius: Math.max(0, ctl()!.r - 3) }]}>
          <Text style={[seg.t, on && seg.tOn]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.7}><Lx s={o.label} />{o.count ? ` · ${o.count}` : ''}</Text>
        </Pressable>); })}
    </View>
  );
}
/** One choice out of several, as chips on as many lines as they need: for more or longer names than a Segmented row can show on a phone. */
export function Choices<K extends string>({ options, value, onChange }: { options: { key: K; label: string }[]; value: K; onChange: (k: K) => void }) {
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{options.map(o => <Chip key={o.key} label={o.label} active={o.key === value} onPress={() => onChange(o.key)} />)}</View>;
}
/** v6 stat strip: one white card, values split by hairlines (Today's earnings · Trips · …). `money` values render green. */
export function StatStrip({ items, style, motionKey, wrap }: { items: { label: string; value: string; money?: boolean }[]; style?: ViewStyle; motionKey?: string; wrap?: boolean }) {
  // wrap: a label may take two lines instead of being cut (narrow phones; adjustsFontSizeToFit does nothing on web)
  // motionKey (266-place plan): when given, the count-up follows that place's admin switch + Reduce Motion
  const sky = useSkyline('glow'); const frost = sky?.glass ? { backgroundColor: sky.glass.fill, borderColor: sky.glass.line, borderWidth: 1, ...NO_SHADOW } : null;   // glass: the numbers sit on a frosted panel like the cards below them
  const tiles = useSwitchUI('loopLook') ? { flexGrow: 1, flexBasis: '46%' as const, borderRadius: 22, borderWidth: 1, borderColor: C.line, borderLeftWidth: 1, borderLeftColor: C.line, backgroundColor: C.surface, paddingHorizontal: vsp(14), paddingVertical: vsp(14) } : null;      // the LoopVib look: each number is a tile of its own, two in a row
  return (
    <View style={[seg.strip, ctl() ? { borderRadius: Math.min(24, ctl()!.r) } : shadow, style, frost, tiles && { flexWrap: 'wrap', gap: S.sm, backgroundColor: 'transparent', borderWidth: 0, paddingVertical: 0, ...NO_SHADOW }]}>
      {items.map((it, i) => (
        <View key={it.label} style={[seg.stat, i > 0 && seg.statDiv, items.length > 3 && { paddingHorizontal: vsp(6) }, tiles]} accessible accessibilityLabel={`${it.label}: ${it.value}`}>
          <Text style={[seg.statL, items.length > 3 && { fontSize: vfs(12) }, Platform.OS === 'web' ? ({ overflowWrap: 'normal', wordBreak: 'normal' } as any) : null]} numberOfLines={wrap ? 2 : 1} adjustsFontSizeToFit minimumFontScale={0.75}>{/* four in a row at 360: a word is never split ("Reques/ted") */}{lexText(it.label)}</Text>
          {(() => { const mm = /^([₹+]?)([\d,]+)$/.exec(it.value); const webFit = Platform.OS === 'web' && it.value.length > 5 ? { fontSize: it.value.length > 9 || items.length > 3 ? 13 : 15 } : null;      // the browser doesn't shrink a number to fit: "₹45,0…"
            return mm
            ? (motionKey ? <CountText fit motionKey={motionKey} value={Number(mm[2].replace(/,/g, ''))} format={n => mm[1] + num(Math.round(n))} style={[seg.statV, it.money && { color: C.money }, webFit]} />
              : <CountUp fit value={Number(mm[2].replace(/,/g, ''))} format={n => mm[1] + num(Math.round(n))} style={[seg.statV, it.money && { color: C.money }, webFit]} />)
            : <Text style={[seg.statV, it.money && { color: C.money }, Platform.OS === 'web' && it.value.length > 7 ? { fontSize: vfs(15) } : null]} numberOfLines={Platform.OS === 'web' ? 2 : 1} adjustsFontSizeToFit>{it.value}</Text>; })()}
        </View>))}
    </View>
  );
}
const seg = liveSheet(() => StyleSheet.create({
  track: { flexDirection: 'row', backgroundColor: C.track, borderRadius: 999, padding: vsp(4) },
  item: { flex: 1, minHeight: 44, borderRadius: 999, alignItems: 'center', justifyContent: 'center', paddingHorizontal: vsp(10) },
  on: { backgroundColor: C.surface },
  t: { fontSize: vfs(14), fontWeight: '600', color: C.inkSoft }, tOn: { color: C.ink, fontWeight: '700' },
  strip: { flexDirection: 'row', backgroundColor: C.surface, borderRadius: 22, borderWidth: 1, borderColor: C.line, paddingVertical: vsp(14) },
  stat: { flex: 1, paddingHorizontal: vsp(14), gap: 4 }, statDiv: { borderLeftWidth: 1, borderLeftColor: C.line },
  statL: { fontSize: vfs(13), color: C.inkSoft, fontWeight: '500' }, statV: { fontSize: vfs(22), fontWeight: '700', color: C.ink, letterSpacing: -0.3 },
}));

/** Glass panels are see-through: on Android a shadow shows INSIDE them as a grey frame (owner's phone, 15 Dec), so they have none. */
export const NO_SHADOW: ViewStyle = Platform.OS === 'web' ? ({ boxShadow: 'none' } as any) : { shadowOpacity: 0, elevation: 0 };
export const shadow = Platform.select<ViewStyle>({ web: { boxShadow: '0 6px 20px rgba(14,24,56,0.06)' } as any, default: { shadowColor: '#0E1838', shadowOpacity: 0.06, shadowRadius: 14, shadowOffset: { width: 0, height: 6 }, elevation: 2 } });

const st = liveSheet(() => StyleSheet.create({
  header: { flexDirection: 'row', alignItems: 'center', gap: 12, marginBottom: S.lg },
  lone: { paddingVertical: vsp(6) },   // one row brings its own space above and below
  card: { backgroundColor: C.surface, borderRadius: R.lg, padding: S.md + 2, borderWidth: 1, borderColor: C.line, ...(shadow as object) },   // owner 29 Dec: 14, was 18 (every card type)
  chip: { flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 6, paddingHorizontal: vsp(16), minWidth: 44, maxWidth: '100%', height: tall(40, 1.4), borderRadius: R.pill, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line },
  badge: { position: 'absolute', top: 6, right: 6, minWidth: 16, minHeight: 16, borderRadius: 8, backgroundColor: C.pink, alignItems: 'center', justifyContent: 'center', paddingHorizontal: vsp(3) },
  notReady: { flexDirection: 'row', gap: 10, padding: vsp(14), borderRadius: R.md, backgroundColor: C.surface, borderWidth: 1, borderColor: C.amber, marginVertical: S.sm },
  input: { height: tall(52), borderRadius: 16, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line, paddingHorizontal: vsp(16), fontSize: vfs(15), color: C.ink, fontWeight: '600' },
  row: { flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: vsp(12), minHeight: 44 },
  rowIcon: { width: 42, height: 42, borderRadius: 15, borderWidth: 1, alignItems: 'center', justifyContent: 'center' },
  toast: { position: 'absolute', left: 20, right: 20, bottom: 110, flexDirection: 'row', alignItems: 'center', gap: 10, padding: vsp(14), borderRadius: 18, zIndex: 99 },
}));
/** A screen's main action, fixed at the bottom above the safe-area inset (owner 30 Nov). Put it after </Screen>, inside
 *  the screen's flex:1 View, so it never scrolls away; Screen keeps its bottom padding so nothing hides under it. */
export function FixedFooter({ children, bg = C.bg }: { children: React.ReactNode; bg?: string }) {
  const ins = useSafeAreaInsets(); const [kb, setKb] = React.useState(false);
  // On a tab page Skyline's bar floats over the foot of the page: without its height here it lay on top of Publish and took the tap (13 Dec)
  const floats = React.useContext(BottomTabBarHeightContext) !== undefined && skylineOn();
  // While the keyboard is up the home-indicator inset isn't needed: keep the button flush above the keyboard
  React.useEffect(() => { const a = Keyboard.addListener('keyboardWillShow', () => setKb(true)); const b = Keyboard.addListener('keyboardWillHide', () => setKb(false));
    const c = Keyboard.addListener('keyboardDidShow', () => setKb(true)); const d = Keyboard.addListener('keyboardDidHide', () => setKb(false)); return () => { a.remove(); b.remove(); c.remove(); d.remove(); }; }, []);
  return <View style={{ paddingHorizontal: pageSide(S.lg + 4), paddingTop: vsp(10), paddingBottom: kb ? 10 : floats ? Math.max(ins.bottom, 14) + 66 + 28 : Math.max(ins.bottom, 10), backgroundColor: bg, borderTopWidth: 1, borderTopColor: C.line }}><View style={[{ flexDirection: 'row', gap: 8 }, { ...PAGE_COL, maxWidth: PAGE_MAX - 2 * (S.lg + 4) }]/* in line with the page above it on wide screens */}>{children}</View></View>;
}
/** Wraps a screen that has a FixedFooter: the keyboard pushes the footer up instead of covering it (vibeloop3 L1); the inner Screen then skips its own KAV.
 *  Use in place of the screen's outer <View style={{ flex: 1 }}>. */
export function FooterHost({ children, lifted }: { children: React.ReactNode; lifted?: boolean /* a sheet that rises with the keyboard itself */ }) {
  return <FooterHostCtx.Provider value={true}><KeyboardAvoidingView enabled={!lifted} behavior="padding" style={{ flex: 1 }}>{children}</KeyboardAvoidingView></FooterHostCtx.Provider>;
}
const FooterHostCtx = React.createContext(false);

/** Redesign 19 Dec (bug: double taps opened a page twice): a row or card that opens something ignores a second tap
 *  within 600 ms. Buttons are left alone, as some of them count taps (plus/minus). */
let lastTapAt = 0;   // one clock for all rows and cards: the handler is a new function each render, so it cannot be the key
export function oneTap(fn?: () => void) {
  if (!fn) return fn;
  return () => { const now = Date.now(); if (now - lastTapAt < 600) return; lastTapAt = now; fn(); };
}
