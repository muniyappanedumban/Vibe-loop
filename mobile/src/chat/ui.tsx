import { tileOf } from '../theme/loopRules';
import { useBarRoom } from '../lib/barRoom';
import { usePageWindow } from '../lib/pageWidth';
import { Sections } from '../components/OwnSections';
import { useHeldTip } from '../components/ButtonTips';
import { vfs, vsp } from '../theme/tokens';
import { NightBand, OnBand, useNight } from './night/NightKit'; import { InPill, LoopHead } from './night/LoopHead';
import { tellPress } from '../lib/tellPress';
import { PAGE_COL } from '../lib/sheetRoom';
import { clockTime, date } from '../lib/locale';
import { Fx } from '../lib/motion';
import { usePageMotion } from '../lib/pageMotion';
import { useSimple } from '../lib/simple';
import { picture } from '../lib/picture';
import { titleLines } from '../lib/titleLines';
import { useStyles } from '../theme/useStyles';
import { StatusVeil } from '../components/StatusVeil';
import { useSkyline } from '../theme/skylineHooks';
import { glassCard } from '../theme/skylineGlass';
import { boxOf, loopWorn, mainOf, pickOf } from '../theme/skyline';
import { LoopSwitch } from '../components/LoopSwitch';
import { SkyGlassGround } from '../components/SkyGlassGround';
import { skyHue, noGreen } from '../theme/skylineTheme';
import { GlassBlur } from '../theme/GlassBlur';
import { inkOn, readOn } from '../lib/contrast';
import { tall } from '../lib/tall';
import { t as $t, useConfig, useFeature, useSwitch } from '../lib/config';
import { remarkFor } from '../lib/remarks';
import { useScrollHost, ScrollHostCtx, BackToTop, TopEdge } from '../components/ScrollHost';
import { useMotion } from '../lib/motion';
import { Ev } from '../lib/motionEvent';
import { tabAlias } from '../lib/tabs';
import { BottomTabBarHeightContext } from '@react-navigation/bottom-tabs';
import { design, partOf } from '../theme/designs';
import { controls, sideRoom, headerLook } from '../theme/designLook';
import { pageSide } from '../theme/appearance';
import { ELEVEN, headFont, isEleven } from '../theme/eleven';
import React from 'react';
import { topFit, TopBtnCap, useBtnSize } from '../lib/topFit';
import { HOLDS, tapsInside } from '../lib/holds';
import { PressScale } from '../lib/motion';
import { isRtl } from '../lib/rtl';
import { PixelRatio, View, Text, Pressable, ScrollView, StyleSheet, ViewStyle, TextInput, TextInputProps, Image, KeyboardAvoidingView, RefreshControl } from 'react-native';
import { tabRows } from '../lib/tabRows';
import { LinearGradient } from 'expo-linear-gradient';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useNavigation } from '@react-navigation/native';
import { CC, AQUA } from './theme';
import { ActingAsChip } from '../components/ActingAsChip';
import { ChatIcon, ChatIconName } from './ChatIcon';
import { DSwitch } from '../components/ModuleSwitch';
import { useSession, online } from '../lib/api';
import { pullScreen } from '../lib/pulled';
import { useScreenKey } from '../lib/usePulled';
import { FestBack } from '../components/FestivalDay';
import { useLexTitle, lexText, Lx } from '../lib/lexicon';

export const ct = {
  h1: { fontSize: vfs(26), fontWeight: '700' as const, letterSpacing: -0.4, color: CC.ink }, h3: { fontSize: vfs(16), fontWeight: '600' as const, color: CC.ink },
  small: { fontSize: vfs(13), fontWeight: '400' as const, color: CC.inkSoft }, tiny: { fontSize: vfs(11), fontWeight: '600' as const, color: CC.inkSoft, letterSpacing: 0.4 },
};
export const hue = (h: number, s = 70, l = 55) => `hsl(${h}, ${s}%, ${l}%)`;

const ctl = () => controls(design(), { main: CC.teal, ink: CC.ink, line: CC.line, surface: CC.surface });
const eleven = () => { const d = design(); return isEleven(d) ? ELEVEN[d] : null; };
/** R110 Tiles: room for its side bar, only on screens that have the bar. */
export const useSideRoom = () => (React.useContext(BottomTabBarHeightContext) !== undefined && design() === 'tiles' ? 64 : 0);
const useLeftRoom = () => (React.useContext(BottomTabBarHeightContext) !== undefined ? sideRoom(partOf('bar')).left : 0);
export function CScreen({ children, scroll = true, grow, bottom = 120, onRefresh, onNearEnd, ground = CC.bg }: { children: React.ReactNode; scroll?: boolean; /** with scroll={false}: the page fills the screen, for a list of its own */ grow?: boolean; bottom?: number; onRefresh?: () => Promise<any> | void; onNearEnd?: () => void; /** page colour; 'transparent' shows the screen's own */ ground?: string }) {
  const ins = useSafeAreaInsets(); const sh = useScrollHost(onNearEnd ? e => { const { contentOffset: o, contentSize: c, layoutMeasurement: l } = e.nativeEvent; if (o.y + l.height * 2.5 > c.height) onNearEnd(); } : undefined); const moPull = useMotion('both.pull_to_refresh'); const [refreshing, setRefreshing] = React.useState(false); const [pullErr, setPullErr] = React.useState(false);
  const key = useScreenKey(); const skyG = useSkyline('hush'); const glass = skyG?.glass ? skyG : null;   // R190 Skyline glass: Hush's glowing ground, as Glow's Screen
  const doRefresh = onRefresh ?? (online() ? () => Promise.all([require('./useChat').chat.refreshConvs(), pullScreen(key)]) : undefined);   // as Glow's Screen
  const pull = doRefresh ? async () => { setRefreshing(true); setPullErr(false); try { await doRefresh(); } catch { setPullErr(true); } finally { setRefreshing(false); } } : undefined;
  const side = useSideRoom(); const left = useLeftRoom();
  const inner = <View ref={sh.inner} collapsable={false} style={[{ paddingTop: ins.top + 8, paddingLeft: pageSide(vsp(18)) + left, paddingRight: pageSide(vsp(18)) + side, paddingBottom: bottom }, grow && { flex: 1 }, PAGE_COL]/* readable width on tablets and the web, as Glow's Screen */}><Sections hush>{children}</Sections></View>;
  return <KeyboardAvoidingView behavior="padding" style={{ flex: 1, backgroundColor: glass && ground === CC.bg ? glass.c.bg : ground }}>{glass && ground === CC.bg ? <SkyGlassGround glass={glass.glass!} base={glass.c.bg} /> : null}{ground === CC.bg ? <FestBack side="hush" page={key} /> : null}{scroll ? <ScrollHostCtx.Provider value={sh.host}><ScrollView ref={sh.scroll} keyboardShouldPersistTaps="handled" showsVerticalScrollIndicator={false} onScroll={sh.onScroll} scrollEventThrottle={100} refreshControl={pull ? <RefreshControl refreshing={refreshing} onRefresh={pull} colors={moPull ? [CC.teal, CC.aqua] : [CC.teal]} tintColor={moPull ? CC.teal : undefined} /> : undefined}>{inner}</ScrollView><TopEdge show={sh.moved} color={ground} /><BackToTop show={sh.far} onPress={sh.toTop} tint={CC.teal} /></ScrollHostCtx.Provider> : inner}
    <StatusVeil top={ins.top} color={CC.bg} side="hush" />{/* L1793: scrolled content no longer runs under the phone clock and icons */}
    {pullErr ? <Text accessibilityRole="alert" style={{ position: 'absolute', top: ins.top + 4, alignSelf: 'center', color: inkOn(CC.coral), backgroundColor: CC.coral, borderRadius: 12, overflow: 'hidden', paddingHorizontal: vsp(12), paddingVertical: vsp(5), fontWeight: '700' }}>{$t("app.chat.ui.couldn_t_refresh_pull_to_try_again", "Couldn’t refresh. Pull to try again.")}</Text> : null}</KeyboardAvoidingView>;
}
// Module switch on its own row; the screen title shares the next row with the action icons, so nothing spills off 320dp phones.
/** v7 Hush home header (every Hush tab): one calm floating card — Me · Glow⇄Hush · tab actions — then the big title. */
type TopProps = { title: string; sub?: string; right?: React.ReactNode; onTitleLongPress?: () => void };
export function CTop(p: TopProps) { const night = useNight(); const nav = useNavigation<any>(); return <>{loopWorn() ? <LoopHead title={p.title} sub={p.sub} right={<><View style={{ width: 176, flexShrink: 1, minWidth: 96 }}><DSwitch active="chat" /></View>{p.right}</>} logo onLongPress={p.onTitleLongPress} /> : night ? <NightBand title={p.title} sub={p.sub} right={<><View style={{ width: 176, flexShrink: 1, minWidth: 96 }}><DSwitch active="chat" dark /></View>{p.right}</>} logo onLongPress={p.onTitleLongPress} /> : <CTopClassic {...p} />}<BarGap /><ActingAsChip navigation={nav} side="hush" /></>; }      // UX gap 9: who you are, under every Hush tab's bar (actingAsChip, OFF)
function CTopClassic({ title, sub, right, onTitleLongPress }: TopProps) {
  const s = useStyles(makeS, 'chat.ui');      // R190: built from the live tokens (Skyline switch, no restart)
  const nav = useNavigation<any>(); const me = useSession(x => x.accounts.find(a => a.id === x.activeId));
  const simple = useSimple();
  const winW = usePageWindow().width;
  const kids = (el: any): number => !el ? 0 : Array.isArray(el) ? el.reduce((a: number, e: any) => a + kids(e), 0) : el.props?.children ? Math.max(1, React.Children.toArray(el.props.children).filter(Boolean).length) : 1;
  const fit = topFit(winW, 18, kids(right) + (simple ? 1 : 0));
  const skyT = useSkyline('hush');   // vl9 iOS: the big title was dark-on-dark in dark and glass; Skyline ink follows the live mode
  return (
    <View style={{ marginBottom: 14 }}>
      <View style={[s.topCard, { marginRight: -useSideRoom(), gap: fit.gap, paddingHorizontal: fit.pad }, ctl()?.bar, skyT?.glass ? { backgroundColor: skyT.glass.fill, borderColor: skyT.glass.line, borderWidth: 1, shadowOpacity: 0, elevation: 0 } : null]}>
        <Pressable onPress={() => nav.navigate(tabAlias('ChatMe'))} accessibilityRole="button" accessibilityLabel={$t("app.chat.ui.your_hush_profile", "Your Hush profile")}><CAvatar name={me?.name ?? 'Me'} h={me?.hue ?? 190} size={38} /></Pressable>
        <View style={{ flex: 1, minWidth: 0, alignItems: 'center' }}><DSwitch active="chat" /></View>
        <TopBtnCap.Provider value={fit.size}>{right}
        {simple ? <CIconBtn name="bell" label={$t("app.chat.ui.alerts", "Notifications")} onPress={() => nav.navigate('Notifications')} /> : null}{/* Simple LoopVib: alerts sit under the bell, in Glow and in Hush */}</TopBtnCap.Provider>
      </View>
      <Text style={[ct.h1, { marginTop: 16 }, eleven() && { ...headerLook(design(), false)!.title, textAlign: headerLook(design(), false)!.align ?? undefined, fontFamily: headFont(design()), fontSize: vfs(34), lineHeight: 50 }, skyT && { color: skyT.c.ink }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.7} onLongPress={onTitleLongPress} suppressHighlighting accessibilityRole="header">{title}</Text>
      {sub ? <Text style={[ct.small, { marginTop: 2 }, eleven() && { textAlign: headerLook(design(), false)!.align ?? undefined }, skyT && { color: skyT.c.inkSoft }]}>{sub}</Text> : null}
    </View>
  );
}
/** Room for the live-location bar under a header of the older looks; LoopHead makes its own. */
function BarGap() { const room = useBarRoom(x => x.h); return room && !loopWorn() ? <View style={{ height: room }} /> : null; }
export function CHeader(p: React.ComponentProps<typeof ChatHead>) { return <><ChatHead {...p} /><BarGap /></>; }
function ChatHead({ title, sub, right, mark, onBack, face }: { /** the top of one chat: with the face, a floating pill in the LoopVib look */ face?: React.ReactNode; /** back to a view inside this page, not the page before it */ onBack?: () => void; title: string; sub?: string; right?: React.ReactNode; mark?: React.ReactNode }) {
  const nav = useNavigation<any>(); const shown = useLexTitle(title); const rise = usePageMotion(); const sky = useSkyline('hush'); const night = useNight();
  // Approved C/D look (owner 19 Dec): the header is a band of sky with white words.
  if (loopWorn()) return <LoopHead title={shown} sub={sub ? lexText(sub) : undefined} mark={mark} right={right} face={face} onBack={onBack || nav.canGoBack() ? (onBack ?? (() => nav.goBack())) : undefined} />;
  if (night) return <NightBand title={shown} sub={sub ? lexText(sub) : undefined} mark={mark} right={right} onBack={onBack || nav.canGoBack() ? (onBack ?? (() => nav.goBack())) : undefined} />;
  // R190 full rebuild (Hush): the kit's header shape. Round quiet back button, title left in the heading face, note under it.
  if (sky) return (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: sky.space.md, marginBottom: sky.space.l, minHeight: 48 }}>
      {onBack || nav.canGoBack() ? <Pressable onPress={onBack ?? (() => nav.goBack())} accessibilityRole="button" accessibilityLabel={$t("app.chat.ui.back", "Back")} hitSlop={4}
        style={({ pressed }) => ({ width: 44, height: 44, borderRadius: sky.radius.pill, alignItems: 'center', justifyContent: 'center', backgroundColor: sky.c.surface2, opacity: pressed ? 0.7 : 1 })}><ChatIcon name="back" size={18} color={sky.c.ink} /></Pressable> : null}
      <Fx on={rise} kind="rise" style={{ flex: 1, minWidth: 0 }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 5 }}><Text style={[sky.type.title, { color: sky.c.ink, fontFamily: sky.font.heading, textAlign: 'left', flexShrink: 1 }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.7} accessibilityRole="header">{shown}</Text>{mark}</View>
        {sub ? <Text style={[sky.type.small, { color: sky.c.inkSoft, fontFamily: sky.font.body, textAlign: 'left' }]} numberOfLines={2}>{lexText(sub)}</Text> : null}
      </Fx>
      {right}
    </View>
  );
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, marginBottom: 14 }}>
      {onBack || nav.canGoBack() ? <CIconBtn name="back" label={$t("app.chat.ui.back", "Back")} onPress={onBack ?? (() => nav.goBack())} /> : null}
      <Fx on={rise} kind="rise" style={{ flex: 1 }}><View style={{ flexDirection: 'row', alignItems: 'center', gap: 5 }}><Text style={[ct.h3, { fontSize: vfs(20), flexShrink: 1 }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} accessibilityRole="header">{shown}</Text>{mark}</View>{sub ? <Text style={ct.small} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{lexText(sub)}</Text> : null}</Fx>
      {right}
    </View>
  );
}
export function CIconBtn({ name, onPress, label, badge, tint = CC.ink, size: size0 = 42 }: { name: ChatIconName; onPress?: () => void; label: string; badge?: number; tint?: string; size?: number }) {
  const held = useHeldTip(label), size = useBtnSize(size0); const band = React.useContext(OnBand), pill = React.useContext(InPill), loop = loopWorn(), glassC = useSkyline('hush')?.glass;
  const s = useStyles(makeS, 'chat.ui');      // R190: built from the live tokens (Skyline switch, no restart)
  return (
    <Pressable onPress={onPress} onLongPress={held} accessibilityRole="button" accessibilityLabel={label} hitSlop={size < 44 ? (44 - size) / 2 : undefined} style={({ pressed }) => [{ width: size, height: size, borderRadius: ctl() ? Math.min(size / 2, ctl()!.r) : 14, backgroundColor: CC.surface, borderWidth: 1, borderColor: CC.line, alignItems: 'center', justifyContent: 'center', opacity: pressed ? 0.7 : 1 }, loop && { borderRadius: size / 2 }, loop && glassC && { backgroundColor: glassC.fill, borderColor: glassC.line }, loop && pill && { backgroundColor: 'transparent', borderColor: 'transparent' }, band && { borderRadius: size / 2, backgroundColor: '#ffffff2e', borderColor: '#ffffff47' }]}>
      <ChatIcon name={name} size={20} color={band ? '#fff' : tint} />
      {badge ? <View style={s.badge}><Text style={s.badgeT}>{badge}</Text></View> : null}
    </Pressable>
  );
}
/** The corner of a person's picture in this design. */
export const faceR = (size: number) => size * (loopWorn() ? 0.5 : eleven()?.face ?? (eleven() ? 0.5 : 0.36));
export function CAvatar({ name, h = 180, size = 44, ring, online: on, uri }: { name: string; h?: number; size?: number; ring?: boolean; online?: boolean; uri?: string | null }) {
  const s = useStyles(makeS, 'chat.ui');      // R190: built from the live tokens (Skyline switch, no restart)
  const skyDot = useSkyline('hush')?.c.accent;   // no green under Skyline (vibeloop6 sweep): the online dot takes the Hush accent
  const r = faceR(size);
  if (uri) return <View style={{ width: size, height: size }}><Image source={{ uri: picture(require('../lib/showUrl').showUrl(uri), size) }} style={{ flex: 1, borderRadius: r, borderWidth: ring ? 2.5 : 0, borderColor: CC.teal }} accessibilityLabel={`${name} photo`} />{on ? <Ev motionKey="hush.online_dot" kind="pop" style={[s.dot, { backgroundColor: skyDot ?? noGreen('#2BD9A8') }] as any}><View /></Ev> : null}</View>;
  return (
    <View style={{ width: size, height: size }}>
      <LinearGradient colors={[hue(skyHue(h), 40, 58), hue(skyHue(h + 30), 36, 42)]} style={{ flex: 1, borderRadius: r, alignItems: 'center', justifyContent: 'center', borderWidth: ring ? 2.5 : 0, borderColor: CC.teal }}>
        <Text aria-hidden style={{ color: '#fff', fontWeight: '700', fontSize: size * 0.4 }}>{(name || '?').replace('@', '').slice(0, 1).toUpperCase()}</Text>
      </LinearGradient>
      {on ? <Ev motionKey="hush.online_dot" kind="pop" style={[s.dot, { backgroundColor: skyDot ?? noGreen('#2BD9A8') }] as any}><View /></Ev> : null}
    </View>
  );
}
/** onLongPress goes to the card's own button: a Pressable around the card never gets the touch. */
export function CCard({ children, style, onPress, onLongPress, hint, holds, dim, label }: { /** said by a screen reader: the whole card is one button */ label?: string; dim?: boolean; holds?: boolean; children: React.ReactNode; style?: ViewStyle | ViewStyle[]; onPress?: () => void; onLongPress?: () => void; hint?: string }) {
  const s = useStyles(makeS, 'chat.ui');      // R190: built from the live tokens (Skyline switch, no restart)
  const lone = React.isValidElement(children) && children.type === CRow;   // one row brings its own space above and below
  const sky = useSkyline('hush'); const glass = sky?.glass ? glassCard(sky.glass) : null;
  const shape = sky ? { backgroundColor: sky.c.surface, borderColor: sky.c.line, borderRadius: sky.radius.card, padding: sky.space.l, ...(sky.mode === 'light' ? sky.shadow.card : { shadowOpacity: 0, elevation: 0 }) } : null;   // R190 full rebuild (Hush): the kit's card      // R190 glass: frosted panel (blur on web; native waits for a blur package)
  const body = sky?.glass ? <><GlassBlur blur={sky.glass.blur} />{children}</> : children;
  return onPress ? <PressScale onPress={onPress} onLongPress={onLongPress} delayLongPress={450} accessibilityHint={hint} {...(label ? { accessibilityRole: 'button' as const, accessibilityLabel: label } : null)} {...(holds || tapsInside(children) ? HOLDS : null)} scaleTo={0.98} dim={dim} style={[s.card, shape, glass, lone && s.lone, style]}>{body}</PressScale> : <View style={[s.card, shape, glass, lone && s.lone, style]}>{body}</View>;
}
export function CBtn({ title, onPress, icon, kind = 'aqua', disabled, small, style }: { title: string; onPress?: () => void; icon?: ChatIconName; kind?: 'aqua' | 'ink' | 'ghost' | 'coral'; disabled?: boolean; small?: boolean; style?: ViewStyle }) {
  const sky = useSkyline('hush');
  // as Glow's Btn (owner 22 Dec, one tap = one action): while the press is still working (a promise) or within 250 ms, more taps do nothing
  const busy = React.useRef(0); const given = onPress;
  onPress = given ? () => { const now = Date.now(); if (busy.current > now) return; busy.current = now + 250; let r: any; try { r = (given as any)(); } catch (e) { busy.current = 0; throw e; }
    if (r && typeof r.then === 'function') { busy.current = Infinity; r.then(() => { busy.current = Date.now() + 300; }, (e: any) => { busy.current = 0; tellPress(e); }); } } : undefined;      // a failure its screen didn't mention is said here
  const slop = small ? { top: 2, bottom: 2 } : undefined;   // a small button is 40 tall: 2 more above and below makes the 44 pt touch target
  // R190 full rebuild (Hush): pills, one line. aqua = the brand gradient; ink = quiet accent fill; ghost = outline; coral = danger.
  if (sky) {
    const off = !!disabled && kind === 'aqua';   // as Glow's Btn: a switched-off main button is a quiet flat pill with readable words
    const sfg = off ? sky.c.inkSoft : kind === 'ghost' ? sky.c.ink : kind === 'ink' ? readOn(sky.c.accent, sky.c.surface2) : kind === 'aqua' ? mainOf(sky.c).ink : sky.c.onAccent; const sh = small ? 40 : 50;
    const fill = kind === 'ghost' ? 'transparent' : kind === 'ink' || off ? sky.c.surface2 : kind === 'coral' ? sky.c.danger : undefined;
    const lines = titleLines(title); const content = <View style={{ minHeight: sh, paddingVertical: lines === 2 ? 4 : 0, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: sky.space.s, paddingHorizontal: small ? sky.space.l : sky.space.xl }}>{icon ? <ChatIcon name={icon} size={small ? 16 : 18} color={sfg} /> : null}<Text maxFontSizeMultiplier={1.4} numberOfLines={lines} adjustsFontSizeToFit minimumFontScale={0.7} style={{ color: sfg, fontWeight: '700', fontSize: small ? 13 : 15, fontFamily: sky.font.body, flexShrink: 1, textAlign: lines === 2 ? 'center' : undefined }}>{title}</Text></View>;
    return (
      <PressScale onPress={onPress} hitSlop={slop} disabled={disabled} accessibilityRole="button" accessibilityLabel={title} style={[{ borderRadius: sky.radius.pill, overflow: 'hidden', maxHeight: lines === 2 ? undefined : sh + (kind === 'ghost' ? 2 : 0)/* beside a taller field the button stretched and its gradient stopped short, which looked cut off */, opacity: disabled && !off ? 0.45 : 1, backgroundColor: fill, borderWidth: kind === 'ghost' ? 1 : 0, borderColor: sky.c.line }, style]}>
        {kind === 'aqua' && !off ? <LinearGradient colors={mainOf(sky.c).grad as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }}>{content}</LinearGradient> : content}
      </PressScale>
    );
  }
  const fg = kind === 'ghost' ? CC.ink : '#fff'; const h = small ? 40 : 52;
  const inner = <View style={{ height: h, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 7, paddingHorizontal: small ? 14 : 18 }}>{icon ? <ChatIcon name={icon} size={small ? 16 : 18} color={fg} fill="rgba(255,255,255,.25)" /> : null}<Text maxFontSizeMultiplier={1.4} style={{ flexShrink: 1, color: fg, fontWeight: '700', fontSize: small ? 13 : 15 }}><Lx s={title} /></Text></View>;
  return (
    <PressScale onPress={onPress} hitSlop={slop} disabled={disabled} accessibilityRole="button" accessibilityLabel={title} style={[{ borderRadius: ctl()?.r ?? 16, overflow: 'hidden', opacity: disabled ? 0.4 : 1, backgroundColor: kind === 'ink' ? CC.ink : kind === 'coral' ? CC.coral : kind === 'ghost' ? CC.surface : undefined, borderWidth: kind === 'ghost' ? 1 : 0, borderColor: CC.line }, style]}>
      {kind === 'aqua' ? <LinearGradient colors={AQUA as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }}>{inner}</LinearGradient> : inner}
    </PressScale>
  );
}
const PRESSED = { opacity: 0.7 };
export function CChip({ label, active, onPress, icon, count }: { label: string; active?: boolean; onPress?: () => void; icon?: ChatIconName; count?: number }) {
  const s = useStyles(makeS, 'chat.ui');      // R190: built from the live tokens (Skyline switch, no restart)
  const k = ctl(); const onC = k?.onInk ? CC.ink : inkOn(CC.teal); const sky = useSkyline('hush');
  const lc = useFeature('lookCompact');      // 19 Dec compact look: small pill tabs (lookCompact OFF = today)
  // R190 full rebuild (Hush): quiet filled pills; the chosen one takes the accent.
  if (sky) return (
    <Pressable onPress={onPress} hitSlop={lc ? { top: 6, bottom: 6 } : { top: 2, bottom: 2 }} accessibilityRole="button" accessibilityState={{ selected: !!active }} style={({ pressed }) => [s.chip, lc && { height: tall(32, 1.4), paddingHorizontal: vsp(12), borderRadius: 16 }, { borderWidth: 0, paddingHorizontal: lc ? vsp(12) : sky.space.l, backgroundColor: active ? mainOf(sky.c).fill : sky.c.surface2 }, pressed && PRESSED]}>
      {icon ? <ChatIcon name={icon} size={14} color={active ? mainOf(sky.c).ink : sky.c.inkSoft} /> : null}
      <Text maxFontSizeMultiplier={1.4} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={[sky.type.label, { flexShrink: 1, fontWeight: active ? '700' : '600', color: active ? mainOf(sky.c).ink : sky.c.ink, fontFamily: sky.font.body }]}><Lx s={label} /></Text>
      {count ? <View style={[s.cnt, { backgroundColor: active ? mainOf(sky.c).ink : mainOf(sky.c).fill }]}><Text maxFontSizeMultiplier={1.4} style={{ color: active ? mainOf(sky.c).fill : mainOf(sky.c).ink, fontSize: vfs(10), fontWeight: '700' }}>{count}</Text></View> : null}
    </Pressable>
  );
  return (
    <Pressable onPress={onPress} accessibilityRole="button" accessibilityState={{ selected: !!active }} style={({ pressed }) => [s.chip, k?.chip, active && (k?.on ?? { backgroundColor: CC.teal, borderColor: CC.teal }), pressed && PRESSED]}>
      {icon ? <ChatIcon name={icon} size={14} color={active ? onC : CC.teal} fill={active ? 'rgba(255,255,255,.25)' : undefined} /> : null}
      <Text maxFontSizeMultiplier={1.4} style={{ flexShrink: 1, fontWeight: active ? '700' : '500', fontSize: vfs(14), color: active ? onC : CC.ink }}><Lx s={label} /></Text>
      {count ? <View style={[s.cnt, active && { backgroundColor: CC.teal }]}><Text maxFontSizeMultiplier={1.4} style={{ color: inkOn(active ? CC.teal : CC.coral), fontSize: vfs(10), fontWeight: '700' }}>{count}</Text></View> : null}
    </Pressable>
  );
}
export function CRow({ icon, lead, title, sub, right, onPress, tint = CC.teal }: { icon?: ChatIconName; /** a picture in place of the icon tile */ lead?: React.ReactNode; title: string; sub?: string; right?: React.ReactNode; onPress?: () => void; tint?: string }) {
  const s = useStyles(makeS, 'chat.ui');      // R190: built from the live tokens (Skyline switch, no restart)
  const sky = useSkyline('hush'); const rowTitle = useLexTitle(title); const loop = useSwitch('loopLook') && tint === CC.teal;      // LoopVib look: the same full colours as the lines on Glow (components/UI.tsx)
  // R190 full rebuild (Hush): the kit's list line. Soft square icon tile, title and note on the left, chevron on the right.
  if (sky) {
    const line = (<>
      {lead}{icon ? <View style={{ width: 40, height: 40, borderRadius: sky.radius.chip, alignItems: 'center', justifyContent: 'center', backgroundColor: loop ? tileOf(icon) : tint + '1F' }}><ChatIcon name={icon} size={19} color={loop ? '#0A0F1E' : tint} /></View> : null}
      <View style={{ flex: 1, minWidth: 0 }}>
        <Text style={[sky.type.body, { fontWeight: '600', color: sky.c.ink, fontFamily: sky.font.body, textAlign: 'left' }]}>{rowTitle}</Text>
        {sub ? <Text style={[sky.type.small, { color: sky.c.inkSoft, fontFamily: sky.font.body, textAlign: 'left' }]} numberOfLines={PixelRatio.getFontScale() > 1.2 ? undefined : right ? 10 : 4}>{lexText(sub)}</Text> : null}
      </View>
      {right ?? (onPress ? <View style={{ transform: [{ scaleX: -1 }] }} accessibilityElementsHidden importantForAccessibility="no"><ChatIcon name="back" size={16} color={sky.c.inkSoft} /></View> : null)}
    </>);
    const box = { flexDirection: 'row' as const, alignItems: 'center' as const, gap: sky.space.md, minHeight: 56, paddingVertical: sky.space.sm };
    return onPress ? <Pressable {...(tapsInside(right) ? HOLDS : null)} onPress={onPress} accessibilityRole="button" accessibilityLabel={sub ? `${rowTitle}, ${lexText(sub)}` : rowTitle} style={({ pressed }) => [box, pressed && { opacity: 0.7 }]}>{line}</Pressable> : <View style={box}>{line}</View>;
  }
  const inner = (<>
    {lead}{icon ? <View style={[s.rowIcon, { backgroundColor: tint + '14', borderColor: tint + '2E' }]}><ChatIcon name={icon} size={19} color={tint} /></View> : null}
    <View style={{ flex: 1 }}><Text style={{ fontWeight: '700', fontSize: vfs(15), color: CC.ink }}>{rowTitle}</Text>{sub ? <Text style={[ct.small, { marginTop: 2 }]} numberOfLines={PixelRatio.getFontScale() > 1.2 ? undefined : right ? 10 : 4}>{lexText(sub)}</Text> : null}</View>
    {right ?? (onPress ? <View style={{ transform: [{ scaleX: -1 }] }} accessibilityElementsHidden importantForAccessibility="no"><ChatIcon name="back" size={16} color={CC.inkSoft} /></View> : null)}
  </>);
  return onPress ? <Pressable {...(tapsInside(right) ? HOLDS : null)} onPress={onPress} accessibilityRole="button" style={({ pressed }) => [s.row, pressed && { opacity: 0.7 }]}><View style={{ flexDirection: 'row', alignItems: 'center', gap: 12, flex: 1 }}>{inner}</View></Pressable> : <View style={s.row}>{inner}</View>;
}
export function CToggle({ value, onChange, label }: { value: boolean; onChange: (v: boolean) => void; label: string }) {
  const sky = useSkyline('hush');
  // R190 full rebuild (Hush): the kit's switch: accent track when on, a soft track when off, round thumb.
  if (sky?.c.main) return <LoopSwitch c={sky.c} value={value} label={label} onPress={() => onChange(!value)} />;
  if (sky) return (
    <Pressable accessibilityRole="switch" accessibilityLabel={label} accessibilityState={{ checked: value }} aria-checked={value} onPress={() => onChange(!value)} hitSlop={8} style={{ width: 48, height: 28, borderRadius: sky.radius.pill, padding: sky.space.xxs, backgroundColor: value ? sky.c.accent : sky.c.line }}>
      <Ev motionKey="hush.r72_hush_settings_toggle_thumb_soft" kind="slide" trigger={value}><View style={{ width: 22, height: 22, borderRadius: sky.radius.pill, backgroundColor: value && sky.mode !== 'light' ? sky.c.onAccent : '#fff', transform: [{ translateX: value ? (isRtl() ? -20 : 20) : 0 }] }} /></Ev>
    </Pressable>
  );
  return (
    <Pressable accessibilityRole="switch" accessibilityLabel={label} accessibilityState={{ checked: value }} aria-checked={value} onPress={() => onChange(!value)} hitSlop={8} style={{ width: 48, height: 28, borderRadius: 10, padding: vsp(3), backgroundColor: value ? CC.teal : CC.line }}>
      <Ev motionKey="hush.r72_hush_settings_toggle_thumb_soft" kind="slide" trigger={value}><View style={{ width: 22, height: 22, borderRadius: 7, backgroundColor: '#fff', transform: [{ translateX: value ? (isRtl() ? -20 : 20) : 0 }] }} /></Ev>
    </Pressable>
  );
}
/** A switch with its words on the screen (see ToggleRow in components/UI). */
export function CToggleRow({ value, onChange, label }: { value: boolean; onChange: (v: boolean) => void; label: string }) {
  const sky = useSkyline('hush');
  if (sky) return <View style={{ flexDirection: 'row', alignItems: 'center', gap: sky.space.md, minHeight: 48, paddingVertical: sky.space.s }}>
    <Pressable accessible={false} onPress={() => onChange(!value)} style={{ flex: 1, minWidth: 0 }}><Text style={[sky.type.body, { color: sky.c.ink, fontWeight: '600', fontFamily: sky.font.body, textAlign: 'left' }]}>{label}</Text></Pressable><CToggle value={value} onChange={onChange} label={label} /></View>;
  return <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 44, marginVertical: 2 }}>
    <Pressable accessible={false} onPress={() => onChange(!value)} style={{ flex: 1, minWidth: 0 }}><Text style={{ color: CC.ink, fontWeight: '600' }}>{label}</Text></Pressable><CToggle value={value} onChange={onChange} label={label} /></View>;
}
export function CInput(p: TextInputProps & { label?: string }) {
  const s = useStyles(makeS, 'chat.ui');      // R190: built from the live tokens (Skyline switch, no restart)
  const sky = useSkyline('hush'); const [focus, setFocus] = React.useState(false);
  // R190 full rebuild (Hush): sentence-case label above a soft filled box; the border takes the accent while typing.
  if (sky) return (
    <View style={{ marginBottom: sky.space.md }}>
      {p.label ? <Text style={[sky.type.label, { color: sky.c.main ? sky.c.ink : sky.c.inkSoft, marginBottom: sky.space.s, fontFamily: sky.font.body, textAlign: 'left' }]}>{p.label}</Text> : null}
      <TextInput placeholderTextColor={sky.c.inkSoft} accessibilityLabel={p.label ?? p.placeholder} {...p} onFocus={e => { setFocus(true); p.onFocus?.(e); }} onBlur={e => { setFocus(false); p.onBlur?.(e); }}
        style={[s.input, { borderRadius: sky.radius.input, backgroundColor: sky.c.surface2, borderColor: focus ? sky.c.accent : sky.c.line, color: sky.c.ink, fontFamily: sky.font.body }, boxOf(sky.c, focus), p.multiline && { height: 96, paddingTop: vsp(12), textAlignVertical: 'top' }, p.style as any]} />
    </View>
  );
  return (
    <View style={{ marginBottom: 12 }}>
      {p.label ? <Text style={[ct.tiny, { marginBottom: 6 }]}>{p.label.toUpperCase()}</Text> : null}
      <TextInput placeholderTextColor={CC.inkSoft} accessibilityLabel={p.label ?? p.placeholder} {...p} style={[s.input, p.multiline && { height: 90, paddingTop: vsp(12), textAlignVertical: 'top' }, p.style as any]} />
    </View>
  );
}
CInput.isBox = true;   // components/FieldRow puts the buttons beside it on its middle
export function CNotReady({ what, why, featureKey }: { what: string; why: string; /** R114: the switch key whose admin remark to show */ featureKey?: string }) {
  const s = useStyles(makeS, 'chat.ui');      // R190: built from the live tokens (Skyline switch, no restart)
  const remark = useConfig(c => (featureKey ? remarkFor(c.cfg.features as any, (c.cfg as any).remarks, { feature: featureKey }) : null));
  return <View style={s.nr}><ChatIcon name="clock" size={18} color="#C98A00" /><View style={{ flex: 1 }}><Text style={{ fontWeight: '700', color: CC.ink }}>{what}</Text><Text style={ct.small}>{why}</Text>{remark ? <Text style={[ct.small, { color: CC.ink, marginTop: 4 }]}>{remark}</Text> : null}</View></View>;
}
export function useCToast(bottom?: number) {   // bottom: keep the notice above something (the chat composer), never on top of it
  const s = useStyles(makeS, 'chat.ui');      // R190: built from the live tokens (Skyline switch, no restart)
  const [t, setT] = React.useState<{ m: string; err?: boolean; undo?: () => void } | null>(null); const tm = React.useRef<any>(null);
  /** EM-14-017 Vibe Undo: pass `undo` to offer a 5-second Undo button. */
  const show = (m: string, err?: boolean, undo?: () => void) => { clearTimeout(tm.current); setT({ m, err, undo }); tm.current = setTimeout(() => setT(null), undo ? 5000 : err ? 4500 : 2600); };
  const toast = t ? <View style={[s.toast, { backgroundColor: t.err ? CC.coral : CC.ink }, bottom != null ? { bottom: bottom + 12 } : null]} accessibilityLiveRegion="polite"><ChatIcon name={t.err ? 'close' : 'check'} size={16} color={inkOn(t.err ? CC.coral : CC.ink)} /><Text style={{ color: inkOn(t.err ? CC.coral : CC.ink), fontWeight: '700', flex: 1 }}>{t.m}</Text>
    {t.undo ? <Text onPress={() => { const u = t.undo; clearTimeout(tm.current); setT(null); u?.(); }} accessibilityRole="button" style={{ color: inkOn(t.err ? CC.coral : CC.ink), textDecorationLine: 'underline', fontWeight: '800', paddingHorizontal: vsp(8) }}>{$t("app.chat.ui.undo", "Undo")}</Text> : null}</View> : null;
  return { toast, show };
}
/** v6 pill segmented control for Hush (grey-sea track, white raised selection). */
export function CSegmented<K extends string>({ options, value, onChange, style }: { options: { key: K; label: string; count?: number }[]; value: K; onChange: (k: K) => void; style?: ViewStyle }) {
  const sky = useSkyline('hush'); const { width, fontScale } = usePageWindow(), rows = tabRows(options.map(o => o.label), width, fontScale);
  // R190 full rebuild (Hush): a quiet pill track; the chosen tab is the brand gradient (as the kit's Segmented).
  if (sky) return (
    <View style={[{ flexDirection: 'row', flexWrap: rows ? 'wrap' : 'nowrap', borderRadius: rows ? 24 : sky.radius.pill, backgroundColor: sky.c.surface2, padding: sky.space.xs }, style]} accessibilityRole="tablist">
      {options.map(o => { const on = o.key === value; const words = <Text style={[sky.type.label, { color: on ? pickOf(sky.c, sky.mode).ink : sky.c.inkSoft, fontWeight: on ? '700' : '600', fontFamily: sky.font.body, textAlign: 'center' }]} numberOfLines={titleLines(o.label, 10)} adjustsFontSizeToFit minimumFontScale={0.7}><Lx s={o.label} />{o.count ? ` · ${o.count}` : ''}</Text>; return (
        <Pressable key={o.key} onPress={() => onChange(o.key)} accessibilityRole="tab" accessibilityState={{ selected: on }} aria-selected={on} accessibilityLabel={o.label} style={{ ...(rows ? { flexGrow: 1, flexBasis: '46%' as const } : { flex: 1 }), minHeight: 44, borderRadius: sky.radius.pill, overflow: 'hidden' }}>
          {on ? <LinearGradient colors={pickOf(sky.c, sky.mode).grad as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={{ flex: 1, alignItems: 'center', justifyContent: 'center', paddingHorizontal: sky.space.sm }}>{words}</LinearGradient>
            : <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', paddingHorizontal: sky.space.sm }}>{words}</View>}
        </Pressable>); })}
    </View>
  );
  return (
    <View style={[{ flexDirection: 'row', backgroundColor: CC.track, borderRadius: 999, padding: vsp(4) }, style]} accessibilityRole="tablist">
      {options.map(o => { const on = o.key === value; return (
        <Pressable key={o.key} onPress={() => onChange(o.key)} accessibilityRole="tab" accessibilityState={{ selected: on }} aria-selected={on} accessibilityLabel={o.label}
          style={[{ flex: 1, minHeight: 44, borderRadius: 999, alignItems: 'center', justifyContent: 'center', paddingHorizontal: vsp(10) }, on && { backgroundColor: CC.surface, shadowColor: CC.ink, shadowOpacity: 0.08, shadowRadius: 8, shadowOffset: { width: 0, height: 2 }, elevation: 2 }]}>
          <Text style={{ fontSize: vfs(14), fontWeight: on ? '700' : '600', color: on ? CC.ink : CC.inkSoft }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.7}><Lx s={o.label} />{o.count ? ` · ${o.count}` : ''}</Text>
        </Pressable>); })}
    </View>
  );
}
export const when = (t: number) => (date(t) === date(Date.now()) ? clockTime(t) : date(t, { day: 'numeric', month: 'short' }));
const makeS = () => StyleSheet.create({
  topCard: { flexDirection: 'row', alignItems: 'center', gap: 8, backgroundColor: CC.surface, borderRadius: 28, paddingHorizontal: vsp(10), paddingVertical: vsp(8), borderWidth: 1, borderColor: CC.line, shadowColor: '#0C1E28', shadowOpacity: 0.05, shadowRadius: 14, shadowOffset: { width: 0, height: 6 }, elevation: 2 },
  lone: { paddingVertical: vsp(5) },
  card: { backgroundColor: CC.surface, borderRadius: 22, padding: vsp(16), borderWidth: 1, borderColor: CC.line, shadowColor: '#0C1E28', shadowOpacity: 0.05, shadowRadius: 14, shadowOffset: { width: 0, height: 6 }, elevation: 2 },
  chip: { flexDirection: 'row', alignItems: 'center', gap: 6, paddingHorizontal: vsp(16), maxWidth: '100%', height: tall(40, 1.4), borderRadius: 20, backgroundColor: CC.surface, borderWidth: 1, borderColor: CC.line },
  cnt: { minWidth: 18, minHeight: 18, borderRadius: 6, backgroundColor: CC.coral, alignItems: 'center', justifyContent: 'center', paddingHorizontal: vsp(4) },
  row: { flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: vsp(11) }, rowIcon: { width: 42, height: 42, borderRadius: 15, borderWidth: 1, alignItems: 'center', justifyContent: 'center' },
  input: { height: tall(50), borderRadius: 14, backgroundColor: CC.surface, borderWidth: 1, borderColor: CC.line, paddingHorizontal: vsp(14), fontSize: vfs(15), color: CC.ink, fontWeight: '600' },
  badge: { position: 'absolute', top: -4, right: -4, minWidth: 18, minHeight: 18, borderRadius: 9, backgroundColor: CC.coral, alignItems: 'center', justifyContent: 'center', paddingHorizontal: vsp(4) }, badgeT: { color: inkOn(CC.coral), fontSize: vfs(10), fontWeight: '700' },
  dot: { position: 'absolute', right: -1, bottom: -1, width: 12, height: 12, borderRadius: 6, backgroundColor: '#2F6BFF', borderWidth: 2, borderColor: CC.bg },
  nr: { flexDirection: 'row', gap: 10, padding: vsp(12), borderRadius: 16, backgroundColor: CC.sunSoft, marginVertical: 8 },
  toast: { position: 'absolute', left: 18, right: 18, bottom: 100, flexDirection: 'row', alignItems: 'center', gap: 10, padding: vsp(14), borderRadius: 16, zIndex: 99 },
});
