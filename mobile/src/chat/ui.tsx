import { picture } from '../lib/picture';
import { useStyles } from '../theme/useStyles';
import { useSkyline } from '../theme/skylineHooks';
import { glassCard } from '../theme/skylineGlass';
import { GlassBlur } from '../theme/GlassBlur';
import { inkOn } from '../lib/contrast';
import { tall } from '../lib/tall';
import { t as $t, useConfig } from '../lib/config';
import { remarkFor } from '../lib/remarks';
import { useScrollHost, ScrollHostCtx, BackToTop, TopEdge } from '../components/ScrollHost';
import { useMotion } from '../lib/motion';
import { Ev } from '../lib/motionEvent';
import { tabAlias } from '../lib/tabs';
import { BottomTabBarHeightContext } from '@react-navigation/bottom-tabs';
import { design, partOf } from '../theme/designs';
import { controls, sideRoom, headerLook } from '../theme/designLook';
import { ELEVEN, headFont, isEleven } from '../theme/eleven';
import React from 'react';
import { HOLDS } from '../lib/holds';
import { PressScale } from '../lib/motion';
import { isRtl } from '../lib/rtl';
import { PixelRatio, View, Text, Pressable, ScrollView, StyleSheet, ViewStyle, TextInput, TextInputProps, Image, KeyboardAvoidingView, RefreshControl } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useNavigation } from '@react-navigation/native';
import { CC, AQUA } from './theme';
import { ChatIcon, ChatIconName } from './ChatIcon';
import { DSwitch } from '../components/ModuleSwitch';
import { useSession, online } from '../lib/api';
import { pullScreen } from '../lib/pulled';
import { useScreenKey } from '../lib/usePulled';
import { useLexTitle, lexText, Lx } from '../lib/lexicon';

export const ct = {
  h1: { fontSize: 26, fontWeight: '700' as const, letterSpacing: -0.4, color: CC.ink }, h3: { fontSize: 16, fontWeight: '600' as const, color: CC.ink },
  small: { fontSize: 13, fontWeight: '400' as const, color: CC.inkSoft }, tiny: { fontSize: 11, fontWeight: '600' as const, color: CC.inkSoft, letterSpacing: 0.4 },
};
export const hue = (h: number, s = 70, l = 55) => `hsl(${h}, ${s}%, ${l}%)`;

const ctl = () => controls(design(), { main: CC.teal, ink: CC.ink, line: CC.line, surface: CC.surface });
const eleven = () => { const d = design(); return isEleven(d) ? ELEVEN[d] : null; };
/** R110 Tiles: room for its side bar, only on screens that have the bar. */
export const useSideRoom = () => (React.useContext(BottomTabBarHeightContext) !== undefined && design() === 'tiles' ? 64 : 0);
const useLeftRoom = () => (React.useContext(BottomTabBarHeightContext) !== undefined ? sideRoom(partOf('bar')).left : 0);
export function CScreen({ children, scroll = true, bottom = 120, onRefresh, onNearEnd, ground = CC.bg }: { children: React.ReactNode; scroll?: boolean; bottom?: number; onRefresh?: () => Promise<any> | void; onNearEnd?: () => void; /** page colour; 'transparent' shows the screen's own */ ground?: string }) {
  const ins = useSafeAreaInsets(); const sh = useScrollHost(onNearEnd ? e => { const { contentOffset: o, contentSize: c, layoutMeasurement: l } = e.nativeEvent; if (o.y + l.height * 2.5 > c.height) onNearEnd(); } : undefined); const moPull = useMotion('both.pull_to_refresh'); const [refreshing, setRefreshing] = React.useState(false); const [pullErr, setPullErr] = React.useState(false);
  const key = useScreenKey();
  const doRefresh = onRefresh ?? (online() ? () => Promise.all([require('./useChat').chat.refreshConvs(), pullScreen(key)]) : undefined);   // as Glow's Screen
  const pull = doRefresh ? async () => { setRefreshing(true); setPullErr(false); try { await doRefresh(); } catch { setPullErr(true); } finally { setRefreshing(false); } } : undefined;
  const side = useSideRoom(); const left = useLeftRoom();
  const inner = <View ref={sh.inner} collapsable={false} style={{ paddingTop: ins.top + 8, paddingLeft: 18 + left, paddingRight: 18 + side, paddingBottom: bottom }}>{children}</View>;
  return <KeyboardAvoidingView behavior="padding" style={{ flex: 1, backgroundColor: ground }}>{scroll ? <ScrollHostCtx.Provider value={sh.host}><ScrollView ref={sh.scroll} keyboardShouldPersistTaps="handled" showsVerticalScrollIndicator={false} onScroll={sh.onScroll} scrollEventThrottle={100} refreshControl={pull ? <RefreshControl refreshing={refreshing} onRefresh={pull} colors={moPull ? [CC.teal, CC.aqua] : undefined} tintColor={moPull ? CC.teal : undefined} /> : undefined}>{inner}</ScrollView><TopEdge show={sh.moved} color={ground} /><BackToTop show={sh.far} onPress={sh.toTop} tint={CC.teal} /></ScrollHostCtx.Provider> : inner}
    {ins.top > 0 ? <View pointerEvents="none" style={{ position: 'absolute', left: 0, right: 0, top: 0, height: ins.top, backgroundColor: CC.bg }} /> : null}{/* L1793: scrolled content no longer runs under the phone clock and icons */}
    {pullErr ? <Text accessibilityRole="alert" style={{ position: 'absolute', top: ins.top + 4, alignSelf: 'center', color: '#fff', backgroundColor: CC.coral, borderRadius: 12, overflow: 'hidden', paddingHorizontal: 12, paddingVertical: 5, fontWeight: '700' }}>{$t("app.chat.ui.couldn_t_refresh_pull_to_try_again", "Couldn’t refresh. Pull to try again.")}</Text> : null}</KeyboardAvoidingView>;
}
// Module switch on its own row; the screen title shares the next row with the action icons, so nothing spills off 320dp phones.
/** v7 Hush home header (every Hush tab): one calm floating card — Me · Glow⇄Hush · tab actions — then the big title. */
export function CTop({ title, sub, right, onTitleLongPress }: { title: string; sub?: string; right?: React.ReactNode; onTitleLongPress?: () => void }) {
  const s = useStyles(makeS, 'chat.ui');      // R190: built from the live tokens (Skyline switch, no restart)
  const nav = useNavigation<any>(); const me = useSession(x => x.accounts.find(a => a.id === x.activeId));
  return (
    <View style={{ marginBottom: 14 }}>
      <View style={[s.topCard, { marginRight: -useSideRoom() }, ctl()?.bar]}>
        <Pressable onPress={() => nav.navigate(tabAlias('ChatMe'))} accessibilityRole="button" accessibilityLabel={$t("app.chat.ui.your_hush_profile", "Your Hush profile")}><CAvatar name={me?.name ?? 'Me'} h={me?.hue ?? 190} size={38} /></Pressable>
        <View style={{ flex: 1, alignItems: 'center' }}><DSwitch active="chat" /></View>
        {right}
      </View>
      <Text style={[ct.h1, { marginTop: 16 }, eleven() && { ...headerLook(design(), false)!.title, textAlign: headerLook(design(), false)!.align ?? undefined, fontFamily: headFont(design()), fontSize: 34, lineHeight: 40 }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.7} onLongPress={onTitleLongPress} suppressHighlighting accessibilityRole="header">{title}</Text>
      {sub ? <Text style={[ct.small, { marginTop: 2 }, eleven() && { textAlign: headerLook(design(), false)!.align ?? undefined }]}>{sub}</Text> : null}
    </View>
  );
}
export function CHeader({ title, sub, right, mark }: { title: string; sub?: string; right?: React.ReactNode; mark?: React.ReactNode }) {
  const nav = useNavigation<any>(); const shown = useLexTitle(title);
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, marginBottom: 14 }}>
      {nav.canGoBack() ? <CIconBtn name="back" label={$t("app.chat.ui.back", "Back")} onPress={() => nav.goBack()} /> : null}
      <View style={{ flex: 1 }}><View style={{ flexDirection: 'row', alignItems: 'center', gap: 5 }}><Text style={[ct.h3, { fontSize: 20, flexShrink: 1 }]} numberOfLines={1} accessibilityRole="header">{shown}</Text>{mark}</View>{sub ? <Text style={ct.small} numberOfLines={1}>{lexText(sub)}</Text> : null}</View>
      {right}
    </View>
  );
}
export function CIconBtn({ name, onPress, label, badge, tint = CC.ink, size = 42 }: { name: ChatIconName; onPress?: () => void; label: string; badge?: number; tint?: string; size?: number }) {
  const s = useStyles(makeS, 'chat.ui');      // R190: built from the live tokens (Skyline switch, no restart)
  return (
    <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={label} style={({ pressed }) => [{ width: size, height: size, borderRadius: ctl() ? Math.min(size / 2, ctl()!.r) : 14, backgroundColor: CC.surface, borderWidth: 1, borderColor: CC.line, alignItems: 'center', justifyContent: 'center', opacity: pressed ? 0.7 : 1 }]}>
      <ChatIcon name={name} size={20} color={tint} />
      {badge ? <View style={s.badge}><Text style={s.badgeT}>{badge}</Text></View> : null}
    </Pressable>
  );
}
/** The corner of a person's picture in this design. */
export const faceR = (size: number) => size * (eleven()?.face ?? (eleven() ? 0.5 : 0.36));
export function CAvatar({ name, h = 180, size = 44, ring, online: on, uri }: { name: string; h?: number; size?: number; ring?: boolean; online?: boolean; uri?: string | null }) {
  const s = useStyles(makeS, 'chat.ui');      // R190: built from the live tokens (Skyline switch, no restart)
  const r = faceR(size);
  if (uri) return <View style={{ width: size, height: size }}><Image source={{ uri: picture(require('../lib/showUrl').showUrl(uri), size) }} style={{ flex: 1, borderRadius: r, borderWidth: ring ? 2.5 : 0, borderColor: CC.teal }} accessibilityLabel={`${name} photo`} />{on ? <View style={s.dot} /> : null}</View>;
  return (
    <View style={{ width: size, height: size }}>
      <LinearGradient colors={[hue(h, 40, 58), hue(h + 30, 36, 42)]} style={{ flex: 1, borderRadius: r, alignItems: 'center', justifyContent: 'center', borderWidth: ring ? 2.5 : 0, borderColor: CC.teal }}>
        <Text aria-hidden style={{ color: '#fff', fontWeight: '700', fontSize: size * 0.4 }}>{(name || '?').replace('@', '').slice(0, 1).toUpperCase()}</Text>
      </LinearGradient>
      {on ? <View style={s.dot} /> : null}
    </View>
  );
}
/** onLongPress goes to the card's own button: a Pressable around the card never gets the touch. */
export function CCard({ children, style, onPress, onLongPress, hint, holds, dim }: { dim?: boolean; holds?: boolean; children: React.ReactNode; style?: ViewStyle | ViewStyle[]; onPress?: () => void; onLongPress?: () => void; hint?: string }) {
  const s = useStyles(makeS, 'chat.ui');      // R190: built from the live tokens (Skyline switch, no restart)
  const lone = React.isValidElement(children) && children.type === CRow;   // one row brings its own space above and below
  const sky = useSkyline('hush'); const glass = sky?.glass ? glassCard(sky.glass) : null;      // R190 glass: frosted panel (CSS blur on web, BlurView on phones)
  const body = sky?.glass ? <><GlassBlur blur={sky.glass.blur} />{children}</> : children;
  return onPress ? <PressScale onPress={onPress} onLongPress={onLongPress} delayLongPress={450} accessibilityHint={hint} {...(holds ? HOLDS : null)} scaleTo={0.98} dim={dim} style={[s.card, glass, lone && s.lone, style]}>{body}</PressScale> : <View style={[s.card, glass, lone && s.lone, style]}>{body}</View>;
}
export function CBtn({ title, onPress, icon, kind = 'aqua', disabled, small, style }: { title: string; onPress?: () => void; icon?: ChatIconName; kind?: 'aqua' | 'ink' | 'ghost' | 'coral'; disabled?: boolean; small?: boolean; style?: ViewStyle }) {
  const fg = kind === 'ghost' ? CC.ink : '#fff'; const h = small ? 40 : 52;
  const inner = <View style={{ height: h, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 7, paddingHorizontal: small ? 14 : 18 }}>{icon ? <ChatIcon name={icon} size={small ? 16 : 18} color={fg} fill="rgba(255,255,255,.25)" /> : null}<Text maxFontSizeMultiplier={1.4} style={{ color: fg, fontWeight: '700', fontSize: small ? 13 : 15 }}><Lx s={title} /></Text></View>;
  return (
    <PressScale onPress={onPress} disabled={disabled} accessibilityRole="button" accessibilityLabel={title} style={[{ borderRadius: ctl()?.r ?? 16, overflow: 'hidden', opacity: disabled ? 0.4 : 1, backgroundColor: kind === 'ink' ? CC.ink : kind === 'coral' ? CC.coral : kind === 'ghost' ? CC.surface : undefined, borderWidth: kind === 'ghost' ? 1 : 0, borderColor: CC.line }, style]}>
      {kind === 'aqua' ? <LinearGradient colors={AQUA as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }}>{inner}</LinearGradient> : inner}
    </PressScale>
  );
}
export function CChip({ label, active, onPress, icon, count }: { label: string; active?: boolean; onPress?: () => void; icon?: ChatIconName; count?: number }) {
  const s = useStyles(makeS, 'chat.ui');      // R190: built from the live tokens (Skyline switch, no restart)
  const k = ctl(); const onC = k?.onInk ? CC.ink : inkOn(CC.teal);
  return (
    <Pressable onPress={onPress} accessibilityRole="button" accessibilityState={{ selected: !!active }} style={[s.chip, k?.chip, active && (k?.on ?? { backgroundColor: CC.teal, borderColor: CC.teal })]}>
      {icon ? <ChatIcon name={icon} size={14} color={active ? onC : CC.teal} fill={active ? 'rgba(255,255,255,.25)' : undefined} /> : null}
      <Text maxFontSizeMultiplier={1.4} style={{ fontWeight: active ? '700' : '500', fontSize: 14, color: active ? onC : CC.ink }}><Lx s={label} /></Text>
      {count ? <View style={[s.cnt, active && { backgroundColor: CC.teal }]}><Text maxFontSizeMultiplier={1.4} style={{ color: inkOn(active ? CC.teal : CC.coral), fontSize: 10, fontWeight: '700' }}>{count}</Text></View> : null}
    </Pressable>
  );
}
export function CRow({ icon, title, sub, right, onPress, tint = CC.teal }: { icon?: ChatIconName; title: string; sub?: string; right?: React.ReactNode; onPress?: () => void; tint?: string }) {
  const s = useStyles(makeS, 'chat.ui');      // R190: built from the live tokens (Skyline switch, no restart)
  const inner = (<>
    {icon ? <View style={[s.rowIcon, { backgroundColor: tint + '14', borderColor: tint + '2E' }]}><ChatIcon name={icon} size={19} color={tint} /></View> : null}
    <View style={{ flex: 1 }}><Text style={{ fontWeight: '700', fontSize: 15, color: CC.ink }}>{useLexTitle(title)}</Text>{sub ? <Text style={[ct.small, { marginTop: 2 }]} numberOfLines={PixelRatio.getFontScale() > 1.2 ? undefined : 2}>{lexText(sub)}</Text> : null}</View>
    {right ?? (onPress ? <View style={{ transform: [{ scaleX: -1 }] }} accessibilityElementsHidden importantForAccessibility="no"><ChatIcon name="back" size={16} color={CC.inkSoft} /></View> : null)}
  </>);
  return onPress ? <Pressable onPress={onPress} accessibilityRole="button" style={({ pressed }) => [s.row, pressed && { opacity: 0.7 }]}><View style={{ flexDirection: 'row', alignItems: 'center', gap: 12, flex: 1 }}>{inner}</View></Pressable> : <View style={s.row}>{inner}</View>;
}
export function CToggle({ value, onChange, label }: { value: boolean; onChange: (v: boolean) => void; label: string }) {
  return (
    <Pressable accessibilityRole="switch" accessibilityLabel={label} accessibilityState={{ checked: value }} aria-checked={value} onPress={() => onChange(!value)} hitSlop={8} style={{ width: 48, height: 28, borderRadius: 10, padding: 3, backgroundColor: value ? CC.teal : CC.line }}>
      <Ev motionKey="hush.r72_hush_settings_toggle_thumb_soft" kind="slide" trigger={value}><View style={{ width: 22, height: 22, borderRadius: 7, backgroundColor: '#fff', transform: [{ translateX: value ? (isRtl() ? -20 : 20) : 0 }] }} /></Ev>
    </Pressable>
  );
}
/** A switch with its words on the screen (see ToggleRow in components/UI). */
export function CToggleRow({ value, onChange, label }: { value: boolean; onChange: (v: boolean) => void; label: string }) {
  return <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 44, marginVertical: 2 }}>
    <Pressable accessible={false} onPress={() => onChange(!value)} style={{ flex: 1, minWidth: 0 }}><Text style={{ color: CC.ink, fontWeight: '600' }}>{label}</Text></Pressable><CToggle value={value} onChange={onChange} label={label} /></View>;
}
export function CInput(p: TextInputProps & { label?: string }) {
  const s = useStyles(makeS, 'chat.ui');      // R190: built from the live tokens (Skyline switch, no restart)
  return (
    <View style={{ marginBottom: 12 }}>
      {p.label ? <Text style={[ct.tiny, { marginBottom: 6 }]}>{p.label.toUpperCase()}</Text> : null}
      <TextInput placeholderTextColor={CC.inkSoft} accessibilityLabel={p.label ?? p.placeholder} {...p} style={[s.input, p.multiline && { height: 90, paddingTop: 12, textAlignVertical: 'top' }, p.style as any]} />
    </View>
  );
}
export function CNotReady({ what, why, featureKey }: { what: string; why: string; /** R114: the switch key whose admin remark to show */ featureKey?: string }) {
  const s = useStyles(makeS, 'chat.ui');      // R190: built from the live tokens (Skyline switch, no restart)
  const remark = useConfig(c => (featureKey ? remarkFor(c.cfg.features as any, (c.cfg as any).remarks, { feature: featureKey }) : null));
  return <View style={s.nr}><ChatIcon name="clock" size={18} color="#C98A00" /><View style={{ flex: 1 }}><Text style={{ fontWeight: '700', color: CC.ink }}>{what}</Text><Text style={ct.small}>{why}</Text>{remark ? <Text style={[ct.small, { color: CC.ink, marginTop: 4 }]}>{remark}</Text> : null}</View></View>;
}
export function useCToast() {
  const s = useStyles(makeS, 'chat.ui');      // R190: built from the live tokens (Skyline switch, no restart)
  const [t, setT] = React.useState<{ m: string; err?: boolean; undo?: () => void } | null>(null); const tm = React.useRef<any>(null);
  /** EM-14-017 Vibe Undo: pass `undo` to offer a 5-second Undo button. */
  const show = (m: string, err?: boolean, undo?: () => void) => { clearTimeout(tm.current); setT({ m, err, undo }); tm.current = setTimeout(() => setT(null), undo ? 5000 : 2600); };
  const toast = t ? <View style={[s.toast, { backgroundColor: t.err ? CC.coral : CC.ink }]} accessibilityLiveRegion="polite"><ChatIcon name={t.err ? 'close' : 'check'} size={16} color={t.err ? '#fff' : CC.sun} /><Text style={{ color: '#fff', fontWeight: '700', flex: 1 }}>{t.m}</Text>
    {t.undo ? <Text onPress={() => { const u = t.undo; clearTimeout(tm.current); setT(null); u?.(); }} accessibilityRole="button" style={{ color: CC.sun, fontWeight: '800', paddingHorizontal: 8 }}>Undo</Text> : null}</View> : null;
  return { toast, show };
}
/** v6 pill segmented control for Hush (grey-sea track, white raised selection). */
export function CSegmented<K extends string>({ options, value, onChange, style }: { options: { key: K; label: string; count?: number }[]; value: K; onChange: (k: K) => void; style?: ViewStyle }) {
  return (
    <View style={[{ flexDirection: 'row', backgroundColor: CC.track, borderRadius: 999, padding: 4 }, style]} accessibilityRole="tablist">
      {options.map(o => { const on = o.key === value; return (
        <Pressable key={o.key} onPress={() => onChange(o.key)} accessibilityRole="tab" accessibilityState={{ selected: on }} aria-selected={on} accessibilityLabel={o.label}
          style={[{ flex: 1, minHeight: 40, borderRadius: 999, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 10 }, on && { backgroundColor: CC.surface, shadowColor: CC.ink, shadowOpacity: 0.08, shadowRadius: 8, shadowOffset: { width: 0, height: 2 }, elevation: 2 }]}>
          <Text style={{ fontSize: 14, fontWeight: on ? '700' : '600', color: on ? CC.ink : CC.inkSoft }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.7}><Lx s={o.label} />{o.count ? ` · ${o.count}` : ''}</Text>
        </Pressable>); })}
    </View>
  );
}
export const when = (t: number) => { const d = new Date(t); const now = new Date(); return d.toDateString() === now.toDateString() ? d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : d.toLocaleDateString([], { day: 'numeric', month: 'short' }); };
const makeS = () => StyleSheet.create({
  topCard: { flexDirection: 'row', alignItems: 'center', gap: 8, backgroundColor: CC.surface, borderRadius: 28, paddingHorizontal: 10, paddingVertical: 8, borderWidth: 1, borderColor: CC.line, shadowColor: '#0C1E28', shadowOpacity: 0.05, shadowRadius: 14, shadowOffset: { width: 0, height: 6 }, elevation: 2 },
  lone: { paddingVertical: 5 },
  card: { backgroundColor: CC.surface, borderRadius: 22, padding: 16, borderWidth: 1, borderColor: CC.line, shadowColor: '#0C1E28', shadowOpacity: 0.05, shadowRadius: 14, shadowOffset: { width: 0, height: 6 }, elevation: 2 },
  chip: { flexDirection: 'row', alignItems: 'center', gap: 6, paddingHorizontal: 16, height: tall(40, 1.4), borderRadius: 20, backgroundColor: CC.surface, borderWidth: 1, borderColor: CC.line },
  cnt: { minWidth: 18, height: 18, borderRadius: 6, backgroundColor: CC.coral, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 4 },
  row: { flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 11 }, rowIcon: { width: 42, height: 42, borderRadius: 15, borderWidth: 1, alignItems: 'center', justifyContent: 'center' },
  input: { height: tall(50), borderRadius: 14, backgroundColor: CC.surface, borderWidth: 1, borderColor: CC.line, paddingHorizontal: 14, fontSize: 15, color: CC.ink, fontWeight: '600' },
  badge: { position: 'absolute', top: -4, right: -4, minWidth: 18, height: 18, borderRadius: 9, backgroundColor: CC.coral, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 4 }, badgeT: { color: '#fff', fontSize: 10, fontWeight: '700' },
  dot: { position: 'absolute', right: -1, bottom: -1, width: 12, height: 12, borderRadius: 6, backgroundColor: '#2BD9A8', borderWidth: 2, borderColor: CC.bg },
  nr: { flexDirection: 'row', gap: 10, padding: 12, borderRadius: 16, backgroundColor: CC.sunSoft, marginVertical: 8 },
  toast: { position: 'absolute', left: 18, right: 18, bottom: 100, flexDirection: 'row', alignItems: 'center', gap: 10, padding: 14, borderRadius: 16, zIndex: 99 },
});
