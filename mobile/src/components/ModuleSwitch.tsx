// D-Switch (tap) + Swipe Worlds (swipe the track) + Dual Pulse (separate badges) + Chat Bubble (floating shortcut).
import { along } from '../lib/rtl';
import { vfs, vsp } from '../theme/tokens';
import { ROUTE_ALIAS } from '../lib/pushOpen';
import { landing, pageFor } from '../lib/pushOpen';
import { sideOpen } from '../lib/sides';
import { flash } from '../lib/flash';
import { liveSheet } from '../theme/liveSheet';
import { navItems, t as $t } from '../lib/config';
import { useSkyline } from '../theme/skylineHooks';
import React, { useEffect, useRef, useState } from 'react';
import { useBubbleUp } from '../lib/rajiSide';
import { View, Text, Pressable, PanResponder, StyleSheet } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { mainOf } from '../theme/skyline';
import { getFocusedRouteNameFromRoute, useNavigation, useNavigationState } from '@react-navigation/native';
import { useSession } from '../lib/api';
import { useStore } from '../store/useStore';
import { useChat } from '../chat/useChat';
import { useVaultForCounts, vaultNow } from '../chat/vault';
import { spotHidden } from '../lib/vaultRules';
import { chatOfMessage } from './VaultGate';
import { glowUnread, hushBadge } from '../lib/counts';
import { useConfig } from '../lib/config';
import { inInbox } from '../chat/inbox';
import { useInboxUnread } from '../chat/useInboxUnread';
import { Icon } from './Icon';
import { ChatIcon } from '../chat/ChatIcon';
import { C, VIVID } from '../theme/tokens';
import { loopWorn } from '../theme/skyline';
import { AQUA } from '../chat/theme';
import { useT } from '../lib/config';
import { Fx, useMotion } from '../lib/motion';
import { SWITCH_FONT_MAX } from '../lib/topFit';
import { ModuleSheet } from './ModuleSheet';

// Hop Back: each module remembers the screen you were on (e.g. an open chat), so one tap brings you right back.
const lastSpot: Record<'social' | 'chat', { screen: string; params?: any } | undefined> = { social: undefined, chat: undefined };
const CHAT_STACK = new Set(['ChatRoom', 'ChatMedia', 'NewChat', 'ChatSearch', 'Starred', 'MyCode', 'StatusCompose', 'StatusView', 'MoodSettings', 'OldMoods', 'CreateTown', 'TownRoom', 'ChangeHandle', 'ChatSecurity', 'BubbleMojiGallery']);
export { ROUTE_ALIAS };   // old notice routes → current screen names
const TAB_NAMES = new Set(['Chats', 'Friends', 'Vibes', 'Towns', 'ChatMe', 'Home', 'Explore', 'Create', 'Motion', 'Profile']);
/** A tap on a notice in a list: the same landing as a tap on the phone's own notification, so a Hush tab (Towns, Friends…) opens on the Hush side whoever sent it. */
export function openNotice(nav: any, n: { route?: string | null; params?: any; module?: string | null; kind?: string }) {
  require('../handy/store').noticeOpened(n.kind);      // Handy answers (OFF): which kinds are opened at all, on this phone only
  if (!n.route) { if (n.module === 'chat') switchModule(nav, 'chat'); return; }
  let root = nav; try { while (root?.getParent?.()) root = root.getParent(); } catch {}
  const to = landing(n.route, root?.getState?.()?.routeNames ?? [], n.params); const p = n.params ?? undefined;
  if (n.module === 'chat' || to.tab === 'chat') switchModule(nav, 'chat', { screen: to.screen, params: p });
  else if (to.tab) nav.navigate('Main', { screen: to.screen, params: p }); else nav.navigate(to.screen, p);
}
export function switchModule(nav0: any, m: 'social' | 'chat', then?: { screen: string; params?: any }) {
  if (!sideOpen(useConfig.getState().cfg.modules, m)) { flash($t('app.components.Gate.this_section_is_turned_off_right_now', 'This section is turned off right now'), 'err'); return; }   // a side the admin switched off can't be opened from anywhere
  try { if (useSession.getState().module !== m) require('../lib/telemetry').trackModuleSwitch(m); } catch {}
  // Always act on the ROOT stack: tab screens hand us their tab navigator, whose reset() can't reach Main/ChatMain.
  let nav = nav0; try { while (nav?.getParent?.()) nav = nav.getParent(); } catch {}
  try { const st = nav.getState?.(); const top = st?.routes?.[st.index ?? 0]; const from = useSession.getState().module;
    if (top && !['Main', 'ChatMain'].includes(top.name)) lastSpot[CHAT_STACK.has(top.name) ? 'chat' : from] = { screen: top.name, params: top.params }; } catch {}
  useSession.getState().setModule(m);
  const root = m === 'chat' ? 'ChatMain' : 'Main'; const target = then ?? (require('../lib/config').feature('hopBack') && !spotHidden(vaultNow(), lastSpot[m], chatOfMessage) ? lastSpot[m] : undefined);
  // notices may name a tab of the module (Friends, Chats…) or an old route alias: tabs open inside the tab navigator, not as a stack screen
  const scr = target ? (ROUTE_ALIAS[target.screen] ?? target.screen) : null;
  const page = scr && m === 'chat' ? pageFor(scr, navItems(useConfig.getState().cfg, 'chat').map(i => i.key)) : null;
  if (page) return nav.reset({ index: 1, routes: [{ name: root }, { name: page, params: target?.params }] });
  if (target && scr && TAB_NAMES.has(scr)) return nav.reset({ index: 0, routes: [{ name: root, params: { screen: scr, params: target.params } }] });
  nav.reset({ index: target ? 1 : 0, routes: target ? [{ name: root }, { name: scr!, params: target.params }] : [{ name: root }] });
}
export const hopBackTarget = (m: 'social' | 'chat') => lastSpot[m];
export function usePulse() {
  const socialUnread = useStore(s => glowUnread(s.notices as any));
  const vault = useVaultForCounts(); const glowOn = useConfig(s => (s.cfg.features as any)?.glowMessages === true); const glowChats = useInboxUnread('glow');   // a Glow chat counts on Glow, never on Hush
  const chatPulse = useChat(s => hushBadge({ convs: s.convs, loaded: s.ready, vault, pulse: s.pulse, only: c => inInbox(c, 'hush', glowOn), glowApart: glowOn })); const focus = useChat(s => s.profile?.focus_social_muted);
  return { social: focus ? 0 : socialUnread + glowChats, chat: chatPulse };
}

/** The Glow/Hush switch: only while both sides are on (one side off: there is nothing to switch to). */
export function DSwitch(p: { dark?: boolean; active?: 'social' | 'chat' }) { const both = useConfig(x => sideOpen(x.cfg.modules, 'social') && sideOpen(x.cfg.modules, 'chat')); return both ? <TwoSides {...p} /> : null; }
function TwoSides({ dark: band, active }: { dark?: boolean; active?: 'social' | 'chat' }) {
  const nav = useNavigation<any>(); const stored = useSession(s => s.module); const module = active ?? stored; const tr = useT(); const p = usePulse(); const moSw = useMotion('both.glow_hush_switch'); const skG = useSkyline('glow'), skH = useSkyline('hush');   /* APK215 fault 4: Skyline's own pair on each side, no pink or green */
  const go = (m: 'social' | 'chat') => { if (m !== module) switchModule(nav, m); };
  const goRef = useRef(go); goRef.current = go; const swipeOn = useConfig(x => (x.cfg.features as any)?.swipeWorlds === true), swipe = useRef(swipeOn); swipe.current = swipeOn;      // the admin's switch (ON as shipped); off: only a tap changes sides
  const pan = useRef(PanResponder.create({
    onMoveShouldSetPanResponder: (_, g) => swipe.current && Math.abs(g.dx) > 8,
    onPanResponderRelease: (_, g) => { if (along(g.dx) > 24) goRef.current('chat'); else if (along(g.dx) < -24) goRef.current('social'); },
  })).current;
  const [sheet, setSheet] = useState(false);   // round D: hold the switch for every side
  const [wide, setWide] = useState(true);   // in a narrow bar (more buttons beside it) the words stay and the small icon goes; the switch never lies over its neighbours
  const dark = !!band && !loopWorn(), pick = '#fff';      // LoopVib look: no coloured band under it any more, so it is drawn as on a page
  const Side = ({ m, label, badge }: { m: 'social' | 'chat'; label: string; badge: number }) => {
    const on = module === m;
    return (
      <Pressable hitSlop={{ top: 6, bottom: 6 }} onPress={() => go(m)} onLongPress={() => setSheet(true)} delayLongPress={400} accessibilityRole="tab" accessibilityState={{ selected: on }} aria-selected={on} accessibilityLabel={`${label}${badge ? ` ${badge > 99 ? '99+' : badge} new` : ''}`} style={{ flex: 1, minHeight: 44, justifyContent: 'center', paddingVertical: 6 /* the chosen side stays inside the track; the touch place is 44 */ }}>
        {on ? <Fx on={moSw} kind="pop" trigger={module} changesOnly /* the bar is new on each side: without this it popped a second time after every switch */ style={{ flex: 1 }}><LinearGradient colors={(m === 'social' ? (skG ? mainOf(skG.c).grad : VIVID) : (skH ? mainOf(skH.c).grad : AQUA)) as any} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={s.on}>
          {m === 'social' ? <Icon name="spark" size={18} color={pick} /> : <ChatIcon name="chats" size={18} color={pick} fill="rgba(255,255,255,.3)" />}{/* owner 19 Dec: icons only; the word is the accessibility name */}</LinearGradient></Fx>
          : <View style={s.off}>{(() => { const col = (skG ?? skH) ? (skG?.glass ? skG.c.ink : (skG ?? skH)!.c.inkSoft) : dark ? 'rgba(255,255,255,.7)' : '#5B6690'; return m === 'social' ? <Icon name="spark" size={18} color={col} /> : <ChatIcon name="chats" size={18} color={col} />; })()}</View>}
        {badge ? <View style={[s.badge, { backgroundColor: loopWorn() ? '#B3202E' : skG ? skG.c.danger : m === 'social' ? '#2F6BFF' : '#6A4DFF' }]}><Text maxFontSizeMultiplier={SWITCH_FONT_MAX} style={s.badgeT}>{' '}{badge > 99 ? '99+' : badge}</Text></View> : null}
      </Pressable>
    );
  };
  return (
    <View {...pan.panHandlers} onLayout={e => setWide(e.nativeEvent.layout.width >= 160)} style={[s.track, skG && { borderColor: skG.c.line }, skG?.glass && { backgroundColor: skG.glass.fill }, dark && { backgroundColor: 'rgba(255,255,255,.12)', borderColor: 'transparent' }]} accessibilityRole="tablist" accessibilityHint={$t("app.components.ModuleSwitch.tap_or_swipe_to_switch_between_social_an", "Tap or swipe to switch between Social and Chat")}>
      <Side m="social" label={tr('module.social', 'Glow')} badge={p.social} /><Side m="chat" label={tr('module.chat', 'Hush')} badge={p.chat} />
      <ModuleSheet open={sheet} here={module} onClose={() => setSheet(false)} onPick={x => { setSheet(false); if (x.key === 'social' || x.key === 'chat') go(x.key); else if (x.route) nav.navigate(x.route); }} />
    </View>
  );
}

/** start: the tab the app opened on; the navigator doesn't say until the first tab change. */
const BUBBLE_FREE = new Set(['Home', 'Today', 'Profile', 'Me']);
export function ChatBubble({ start }: { start?: string }) {
  const nav = useNavigation<any>(); const p = usePulse(); const mode = useSession(s => s.mode); const skH = useSkyline('hush');
  const tab = useNavigationState(x => { const r: any = x?.routes?.[x.index ?? 0]; return r ? getFocusedRouteNameFromRoute(r) : undefined; }) ?? start;
  const up = mode === 'online' && tab !== 'Create' && !BUBBLE_FREE.has(tab ?? 'Home'); useEffect(() => { useBubbleUp.setState({ up }); return () => useBubbleUp.setState({ up: false }); }, [up]);
  if (mode !== 'online' || tab === 'Create') return null;   // on Create it lay over Publish and over the message that says why a post can't go
  if (BUBBLE_FREE.has(tab ?? 'Home')) return null;   // home has the Glow/Hush switch and the profile its own chat button, so it no longer lies over a post or a card
  return (
    <Pressable onPress={() => switchModule(nav, 'chat')} style={s.bubble} accessibilityRole="button" accessibilityLabel={`Open Hush chat${p.chat ? `, ${p.chat} new` : ''}`}>
      <LinearGradient colors={(skH ? mainOf(skH.c).grad : AQUA) as any} style={[s.bubbleIn, skH && { shadowColor: skH.c.accent }]}><ChatIcon name="chats" size={24} color="#fff" fill="rgba(255,255,255,.3)" /></LinearGradient>
      {p.chat ? <View style={[s.badge, { top: -2, right: -2, backgroundColor: skH ? skH.c.danger : '#FF6B5A' }]}><Text style={s.badgeT}>{p.chat}</Text></View> : null}
    </Pressable>
  );
}
const s = liveSheet(() => StyleSheet.create({
  track: { flexDirection: 'row', width: '100%', maxWidth: 176, minWidth: 96, height: 40, borderRadius: 20, padding: vsp(3), alignItems: 'center', backgroundColor: C.surface, borderWidth: 1, borderColor: '#E3E0EE' },
  on: { flex: 1, borderRadius: 17, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 5, paddingHorizontal: vsp(4) }, onT: { color: '#fff', fontWeight: '700', fontSize: vfs(13) },
  off: { flex: 1, alignItems: 'center', justifyContent: 'center', paddingHorizontal: vsp(4) }, offT: { fontWeight: '700', fontSize: vfs(13), color: '#6B6785' },
  badge: { position: 'absolute', top: -6, right: 2, minWidth: 20, height: 20, borderRadius: 10, paddingHorizontal: vsp(4), alignItems: 'center', justifyContent: 'center', borderWidth: 2, borderColor: '#fff' }, badgeT: { color: '#fff', fontSize: Math.max(11, vfs(11)), fontWeight: '700' }      /* 27 Dec design check: never under 11 points (was 9 on small phones) */,
  bubble: { position: 'absolute', right: 18, bottom: 112, zIndex: 50 }, bubbleIn: { width: 56, height: 56, borderRadius: 20, alignItems: 'center', justifyContent: 'center', shadowColor: '#00B39B', shadowOpacity: 0.4, shadowRadius: 12, elevation: 8 },
}));
