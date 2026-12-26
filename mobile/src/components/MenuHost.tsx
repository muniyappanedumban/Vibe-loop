// EM-05 server-driven menus (vibeloop3 #354, config key `menus`): the floating action button and the quick-action menu.
// Items open app screens (unknown names fall back safely via RouteGuard) or https links on the admin's allowed domains.
// Absent config → nothing rendered, so today's app is unchanged until an admin turns these on.
import { inkOn } from '../lib/contrast';
import { vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { MoModal } from '../lib/motion';
import React, { useState } from 'react';
import { keepInRow } from '../lib/topFit';
import { HOLDS } from '../lib/holds';
import { View, Text, Pressable, Linking, ScrollView } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Icon } from './Icon';
import { useConfig, useStrings } from '../lib/config';
import { Lx } from '../lib/lexicon';   // a menu line has the same name as the page it opens
import { useRoute as useAppRoute, SENSITIVE } from '../lib/guard';

type Item = { key: string; label: string; icon?: string; route?: string; url?: string; enabled?: boolean; order?: number; module?: string };
const label = (strings: Record<string, string> | undefined, list: string, it: Item) => strings?.[`menu.${list}.${it.key}`] ?? it.label;

export function safeUrl(url: string, allowed: string[] | undefined): boolean {
  try { const u = new URL(url); return u.protocol === 'https:' && !!allowed?.some(d => u.hostname === d || u.hostname.endsWith('.' + d)); } catch { return false; }
}

export function MenuHost({ navigate }: { navigate: (route: string) => void }) {
  const menus = useConfig(s => (s.cfg as any).menus) as { floating?: { enabled?: boolean; label?: string; icon?: string; route?: string }; quick?: Item[]; allowedDomains?: string[] } | undefined;
  const strings = useStrings();
  const route = useAppRoute(s => s.name); const module = useAppRoute(s => s.module);
  const [open, setOpen] = useState(false);
  const f = menus?.floating; const quick = (menus?.quick ?? []).filter(i => i.enabled !== false && (!i.module || i.module === (module === 'chat' ? 'hush' : 'glow'))).sort((a, b) => (a.order ?? 0) - (b.order ?? 0));
  if (!f?.enabled || (route && SENSITIVE.has(route))) return null;  // never over calls, sign-in, payments, security
  const go = (it: Item) => { setOpen(false); if (it.url) { if (safeUrl(it.url, menus?.allowedDomains)) Linking.openURL(it.url).catch(() => {}); } else if (it.route) navigate(it.route); };
  return (
    <>
      <Pressable onPress={() => (quick.length ? setOpen(true) : f.route && navigate(f.route))} accessibilityRole="button" accessibilityLabel={f.label ?? 'Quick actions'}
        style={{ position: 'absolute', right: 18, bottom: 100, width: 56, height: 56, borderRadius: 28, backgroundColor: C.violet, alignItems: 'center', justifyContent: 'center', elevation: 6 }}>
        <Icon name={(f.icon as any) ?? 'plus'} size={24} color={inkOn(C.violet)} />
      </Pressable>
      <MoModal low transparent visible={open} animationType="fade" onRequestClose={() => setOpen(false)}>
        <Pressable {...HOLDS} onAccessibilityEscape={() => setOpen(false)} style={{ flex: 1, backgroundColor: 'rgba(0,0,0,.35)', justifyContent: 'flex-end' }} onPress={() => setOpen(false)}>
          <View style={{ backgroundColor: C.surface, borderTopLeftRadius: 22, borderTopRightRadius: 22, padding: S.lg }}>
            <Text style={[T.h3, { marginBottom: 8 }]}>{f.label ?? 'Quick actions'}</Text>
            {quick.map(it => <Pressable key={it.key} onPress={() => go(it)} accessibilityRole="button" style={{ flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: vsp(12) }}>
              <Icon name={(it.icon as any) ?? 'spark'} size={20} color={C.violet} /><Text style={T.body}><Lx s={label(strings, 'quick', it)} /></Text></Pressable>)}
          </View>
        </Pressable>
      </MoModal>
    </>
  );
}

// EM-05-003/004: the top bar items (menus.top) and an optional side drawer (menus.drawer) on Glow home.
// Without config the bar shows today's Search + Pings exactly; the drawer button only appears when the drawer has items.
type Nav = { navigate: (r: string, p?: any) => void };
const pick = (items: Item[] | undefined, module: string | null) =>
  (items ?? []).filter(i => i.enabled !== false && (!i.module || i.module === 'both' || i.module === (module === 'chat' ? 'chat' : 'social') || i.module === (module === 'chat' ? 'hush' : 'glow')))
    .sort((a, b) => (a.order ?? 0) - (b.order ?? 0));
const DEFAULT_TOP: Item[] = [{ key: 'search', label: 'Search', icon: 'search', route: 'Search' }, { key: 'notifications', label: 'Notifications', icon: 'bell', route: 'Notifications' }];

/** How many round buttons the bar's menu wants: its items, and "more" when the drawer has something. */
export function useTopCount() {
  const menus = useConfig(s => (s.cfg as any).menus) as { top?: Item[]; drawer?: Item[] } | undefined; const module = useAppRoute(s => s.module);
  const askOn = useConfig(s => (s.cfg.features as any).rji === true && (s.cfg.features as any).rjiEverywhere === true);
  const top = menus?.top ? pick(menus.top, module).slice(0, 4).length : DEFAULT_TOP.length;
  return top + (pick(menus?.drawer, module).length || askOn ? 1 : 0);
}
export function TopMenu({ navigation, unread, IconBtn, max }: { navigation: Nav; unread?: number; IconBtn: React.ComponentType<any>; /** buttons that fit in the bar; the rest go under "more" */ max?: number }) {
  const menus = useConfig(s => (s.cfg as any).menus) as { top?: Item[]; drawer?: Item[]; allowedDomains?: string[] } | undefined;
  const strings = useStrings();
  const module = useAppRoute(s => s.module); const [drawer, setDrawer] = useState(false);
  const all = menus?.top ? pick(menus.top, module).slice(0, 4) : DEFAULT_TOP;   // at most 4 so the bar never overflows
  const side0 = pick(menus?.drawer, module);
  const askOn = useConfig(s => (s.cfg.features as any).rji === true && (s.cfg.features as any).rjiEverywhere === true);   // one Ask RAJI door; only the screen's name goes with the question
  const allOn = useConfig(s => (s.cfg.features as any).allPages === true);   // the ring of every part and the search over all pages
  const ask = () => { setDrawer(false); const st = (navigation as any).getState?.(); const here = st?.routes?.[st.index ?? 0]?.name; (navigation as any).navigate('RjiSupport', { screen: typeof here === 'string' ? here : undefined }); };
  const go = (it: Item) => { setDrawer(false); if (it.url) { if (safeUrl(it.url, menus?.allowedDomains)) Linking.openURL(it.url).catch(() => {}); } else if (it.route) navigation.navigate(it.route); };
  const wantsMore = side0.length > 0 || askOn || allOn;
  const over = max !== undefined && all.length + (wantsMore ? 1 : 0) > max;
  const { row: top, rest } = over ? keepInRow(all, Math.max(0, max! - 1)) : { row: all, rest: [] as Item[] };
  const side = [...rest, ...side0];
  return (<>
    {top.map(it => <IconBtn key={it.key} name={(it.icon as any) ?? 'spark'} label={label(strings, 'top', it)} size={40} badge={it.route === 'Notifications' ? unread || undefined : undefined} onPress={() => go(it)} />)}
    {side.length || askOn || allOn ? <IconBtn name="more" label={$t("app.components.MenuHost.menu", "Menu")} size={40} badge={rest.some(it => it.route === 'Notifications') ? unread || undefined : undefined} onPress={() => setDrawer(true)} /> : null}
    <MoModal transparent visible={drawer} animationType="fade" onRequestClose={() => setDrawer(false)}>
      <Pressable {...HOLDS} onAccessibilityEscape={() => setDrawer(false)} style={{ flex: 1, backgroundColor: 'rgba(0,0,0,.35)', flexDirection: 'row', justifyContent: 'flex-end' }} onPress={() => setDrawer(false)} accessibilityLabel={$t("app.components.MenuHost.close_menu", "Close menu")}>
        <Pressable {...HOLDS} style={{ width: '78%', maxWidth: 340, backgroundColor: C.surface, paddingTop: vsp(56), paddingHorizontal: S.lg }} onPress={() => {}} accessibilityViewIsModal>
          <Text style={[T.h3, { marginBottom: 8 }]} accessibilityRole="header">{$t("app.components.MenuHost.menu", "Menu")}</Text>
          <ScrollView showsVerticalScrollIndicator={false} contentContainerStyle={{ paddingBottom: S.xl }}>{allOn ? <Pressable onPress={() => { setDrawer(false); navigation.navigate('AllPages'); }} accessibilityRole="button" style={{ flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: vsp(12) }}>
            <Icon name="compass" size={20} color={C.violet} /><Text style={[T.body, { flexShrink: 1 }]}>{$t("app.engines.AllPages.title", "All of LoopVib")}</Text></Pressable> : null}
          {askOn ? <Pressable onPress={ask} accessibilityRole="button" style={{ flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: vsp(12) }}>
            <Icon name="spark" size={20} color={C.violet} /><Text style={[T.body, { flexShrink: 1 }]}>{$t("app.components.MenuHost.ask_rji", "Ask RAJI")}</Text></Pressable> : null}
          {side.map(it => <Pressable key={it.key} onPress={() => go(it)} accessibilityRole="button" style={{ flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: vsp(12) }}>
            <Icon name={(it.icon as any) ?? 'spark'} size={20} color={C.violet} /><Text style={[T.body, { flexShrink: 1 }]}><Lx s={label(strings, rest.includes(it) ? 'top' : 'drawer', it)} /></Text></Pressable>)}</ScrollView>
        </Pressable>
      </Pressable>
    </MoModal>
  </>);
}
