import { inkOn } from '../lib/contrast';
import { vfs, vsp, TAP44 } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import { PARTS, PART_NAMES, move, toggle, saveHome, useHomeLayout } from '../lib/homeArrange';
import { useSimple } from '../lib/simple';
import { SkyTop } from '../lift/look';
import { PromoSlot } from '../components/PromoSlot';
import { pageSideOpen, glowShown, hushShown } from '../lib/sides';
import { NotifTools } from '../components/NotifTools';
import { auditWords } from '../lib/auditWords';
import { SkylinePills } from '../components/SkylinePills';
import { hushSettings, patchHush } from '../chat/hushPrefs';
import { noGreen } from '../theme/skylineTheme';   // R190: no green under Skyline
import { useSkyline } from '../theme/skylineHooks';
import { useFeature, useSwitch } from '../lib/config';
import { setSeenSkip, useSeenSkip } from '../lib/views';
import { LOOKS, pickLook, usePerPersonLook, useVideoLook, FONTS, pickFont, usePerPersonFont, useVideoFont } from '../lib/videoLook';
import { NotifTypes } from '../components/PersonRules';
import { NotifyLook } from '../components/NotifyLook';
import { allowPush } from '../lib/push';
import { t as $t } from '../lib/config';
import { count } from '../lib/plural';
import { Fx, useMotion } from '../lib/motion';
import { followBackId } from '../lib/smallRules';
import { Mo } from '../lib/motionKit';
import { FestArt, useFestival } from '../components/FestivalDay';
import type { Festival } from '../theme/festivalLook';
import { AppIconPicker } from '../components/AppIconPicker';
import { FeedbackPrompt, TellUsRows } from '../components/FeedbackPrompt';
import { catalogOn, itemId } from '../lib/catalog10k';
import { useLiveSync } from '../lib/sync';
import React, { useEffect, useRef, useState } from 'react';
import { inTurn, saver } from '../lib/saver';
import { MadeBy } from '../components/MadeBy';
import { View, Text, Pressable, Linking, Platform, ScrollView } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Card, Chip, Row, Toggle, Section, Btn, useToast, LoadState, KeptReset, Segmented } from '../components/UI';
import { useKept } from '../lib/recovery';
import { StatusPanel } from '../components/SystemStates';
import { AskRajiBtn } from '../components/AskRajiBtn';
import { TourSpot } from '../components/Tour';
import { CollapsibleSection, SectionsToolbar } from '../components/Collapsible';
import { Icon } from '../components/Icon';
import { useStore } from '../store/useStore';
import { KycStatusCard } from './PayoutDetails';
import { useUploadQuality, UPLOAD_QUALITY, qualitySub, qualityNote } from '../lib/uploadQuality';
import { useConfig } from '../lib/config';
import { mayChange } from '../lib/askPerson';
import { useAi } from '../lib/aiSwitch';
import { MyShortId } from '../components/ShortIdChip';
import { LocationChoiceCard } from '../components/LocationConsentHost';
import { thisPhone } from '../lib/thisPhone';
import { ago } from '../lib/util';
import { online, useSession, call, APP_VERSION } from '../lib/api';
import { SyncEmpty } from '../components/SyncEmpty';
import { signOut, refresh } from '../lib/sync';
import { useSocial } from '../store/useSocial';
import { openNotice } from '../components/ModuleSwitch';
import { NoticeHelp } from '../handy/live/Notices';
import { canOpen } from '../lib/pushOpen';
import { unreadNotices, visibleNotices } from '../lib/counts';
import { addOlder, olderPath, groupsIn, inFilter, type NoticeGroup } from '../lib/noticeGroups';
import { confirm } from '../lib/dialog';
import { useVaultForCounts } from '../chat/vault';
import { QuietHead } from '../engines/QuietLook';
import { num } from '../lib/locale';

const REMOVED = new Set(['Tribes']);  // only routes that no longer exist; restored screens navigate normally
// A function, not a constant: C's colours change when the Dark appearance is applied after this module loads.
const KIND_OF = (): Record<string, { icon: any; tint: string }> => ({ comment: { icon: 'comment', tint: C.violet }, like: { icon: 'heart', tint: C.lime }, follow: { icon: 'users', tint: C.violet }, follow_request: { icon: 'users', tint: C.tangerine }, follow_accepted: { icon: 'check', tint: noGreen('#14B88D') }, mention: { icon: 'hash', tint: C.violet }, friend: { icon: 'users', tint: noGreen('#14B88D') }, ping: { icon: 'heart', tint: C.pink }, dm: { icon: 'chat', tint: noGreen('#14B88D') }, town: { icon: 'users', tint: C.tangerine }, reaction: { icon: 'smile', tint: C.lime }, approval: { icon: 'fingerprint', tint: C.pink }, earning: { icon: 'cash', tint: noGreen('#0D795C') }, system: { icon: 'flag', tint: C.tangerine }, loop: { icon: 'loops', tint: C.violet }, attention: { icon: 'eye', tint: C.tangerine }, festival: { icon: 'spark', tint: C.violet } });
const KIND = new Proxy({} as Record<string, { icon: any; tint: string }>, { get: (_, k: string) => KIND_OF()[k] });
/** R72 (vibeloop8 1df194dd3): the person's quiet hours, right on the Pings screen. The same setting as Hush → Notifications
 *  (GET/PATCH /me/hush-settings quietHours); only on/off here, times stay in Hush settings. Hidden offline or if it can't load. */
export const quietWords = (q: { on: boolean; from: number; to: number } | null | undefined) => (!q ? '' : q.on ? `${String(q.from).padStart(2, '0')}:00–${String(q.to).padStart(2, '0')}:00` : 'Off');
function QuietHoursRow({ show }: { show: (m: string, k?: any) => void }) {
  const [q, setQ] = useState<{ on: boolean; from: number; to: number } | null>(null); const [n, setN] = useState(0); const [busy, setBusy] = useState(false);
  useEffect(() => { if (online()) hushSettings<any>().then(r => r?.quietHours && setQ(r.quietHours)).catch(() => {}); }, []);
  const sky = useSkyline('glow');
  if (!q) return null;
  const flip = (v: boolean) => { setBusy(true); patchHush<any>({ quietHours: { on: v } }).then(r => { setQ(r?.quietHours ?? { ...q, on: v }); setN(x => x + 1); }).catch(e => show(e?.message ?? 'Not changed', 'err')).finally(() => setBusy(false)); };
  const sw = <Mo motionKey="both.r72_shared_quiet_hours_moon" trigger={n}><Toggle value={q.on} onChange={v => !busy && flip(v)} label={$t("app.screens.System.quiet_hours", "Quiet hours")} /></Mo>;
  // redesign 19 Dec (page D-settings): a violet card that deepens to night when on; the plain row stays when the new look is off
  if (sky) return <View style={{ marginBottom: S.md, borderRadius: 20, padding: vsp(16), flexDirection: 'row', alignItems: 'center', gap: S.md, backgroundColor: q.on ? '#3B2FB8' : '#6A4DFF' }}>
    <Icon name="clock" color="#fff" /><View style={{ flex: 1 }}><Text style={{ color: '#fff', fontWeight: '800', fontSize: vfs(15) }}>{$t("app.screens.System.quiet_hours", "Quiet hours")}</Text><Text style={{ color: '#fff', fontSize: vfs(12) }}>{quietWords(q)}</Text></View>{sw}</View>;
  return <Card style={{ marginBottom: S.sm }}><Row icon="clock" title={$t("app.screens.System.quiet_hours", "Quiet hours")} sub={quietWords(q)} right={sw} /></Card>;
}
/** A festival's notice carries that festival's own small drawing, only while it is the app's festival of the day: not on a quiet day, not for who keeps the original look, not on an older notice. */
export const festNotice = (f: Festival | null, n: { kind: string; at: number }): Festival | null => f && n.kind === 'festival' && n.at >= f.startAt && n.at < f.endAt ? f : null;
const Beside = ({ art, children }: { art: Festival | null; children: React.ReactNode }) => art ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}><FestArt f={art} size={40} /><View style={{ flex: 1, minWidth: 0 }}>{children}</View></View> : <>{children}</>;
export function Notifications({ navigation }: any) {
  const fest = useFestival(), festOf = (n: { kind: string; at: number }) => festNotice(fest, n);
  const compact = useFeature('lookCompact');      // 19 Dec compact look: small pill tabs (lookCompact OFF = today)
  const tintOf = (k: string) => { const t = (KIND[k] ?? KIND.system).tint; return sky && t === C.tangerine ? sky.c.accent : t; };   // Skyline: the navy tangerine token vanished on dark/glass rows
  const sky = useSkyline('glow');      // R190 Skyline Activity: gradient filter pills and plain rows with a divider; null (switch OFF) = today's chips and cards
  const skyRow = (unread: boolean) => sky ? { backgroundColor: 'transparent', borderWidth: 0, borderBottomWidth: 1, borderColor: sky.c.line, borderRadius: 0, marginBottom: 0, paddingVertical: vsp(10), paddingHorizontal: vsp(8), elevation: 0, shadowOpacity: 0,      // a flat row: Android drew the card's shadow inside it
    ...(unread ? { borderLeftWidth: 3, borderLeftColor: sky.c.accent, paddingLeft: vsp(9) } : {}) } : null;      // unread: an accent bar, not a border
  useLiveSync();
  const st = useStore(); const soc = useSocial();
  const moNew = useMotion('both.new_notice'); const moSweep = useMotion('both.mark_all_read'); const moDone = useMotion('both.notice_action_done');
  const [sweep, setSweep] = useState(0); const [done, setDone] = useState(0);
  const tick = () => { setDone(x => x + 1); setTimeout(() => setDone(0), 1200); };
  // UX lane 1: the filter and the Glow / Hush tab stay when the person comes back (keptPlace, OFF); Glow and Hush tabs (noticeSides, OFF)
  const kv = useKept('Notifications', { f: 'all', side: 'all' }); const picked = kv.view.f; const setF = (x: string) => kv.set({ f: x });
  const sidesOn = useSwitch('noticeSides') && glowShown() && hushShown(); const side = sidesOn ? kv.view.side : 'all';
  const goneOn = useSwitch('noticeGone'); const [goneId, setGoneId] = useState<string | null>(null);   // a ping whose page is gone says so (noticeGone, OFF)
  const [older, setOlder] = useState<any[]>([]); const [fetching, setFetching] = useState(false); const askedOlder = useRef(false); const [more, setMore] = useState<boolean>(st.notices.length >= 100); const { toast, show } = useToast();
  const vault = useVaultForCounts(); const every = [...st.notices, ...older.filter(o => !st.notices.some(n => n.id === o.id))] as any[]; const all = visibleNotices(every, vault);
  const here = side === 'all' ? all : all.filter(n => (side === 'hush') === ((n as any).module === 'chat'));
  const GROUP: Record<NoticeGroup, string> = { people: $t('app.screens.System.group_people', 'People'), money: $t('app.screens.System.group_money', 'Money'), work: $t('app.screens.System.group_work', 'Orders and work'), account: $t('app.screens.System.group_account', 'Account and safety'), loopvib: 'LoopVib' };
  const filters = [{ key: 'all', label: $t('app.screens.System.filter_all', 'All') }, { key: 'unread', label: $t('app.screens.System.filter_unread', 'Unread') }, ...groupsIn(here).map(g => ({ key: g as string, label: GROUP[g] }))];
  const f = filters.some(x => x.key === picked) ? picked : 'all';      // the last one of a group was removed: back to all, not to an empty page
  const list = here.filter(n => inFilter(f, n));
  const [drawn, setDrawn] = useState(30); useEffect(() => setDrawn(30), [f, side]);      // a long list is drawn 30 at a time as you scroll, as the Chats list is (130 cards in one go stuttered)
  // both.grouped_stack: 3+ pings of the same kind in a row collapse into one stack; tap to expand.
  const moStack = useMotion('both.grouped_stack'); const [openG, setOpenG] = useState<Record<string, boolean>>({});
  const groups: typeof list[] = []; for (const n of list.slice(0, drawn)) { const g = groups[groups.length - 1]; if (g && n.kind !== 'security' && g[0].kind === n.kind && g[0].title === n.title) g.push(n); else groups.push([n]); }
  // R72 slice 3 (features.noticeDayHeaders, OFF = one list as before): Today / This week / Earlier above the pings.
  const daysOn = useSwitch('noticeDayHeaders'); const midnight = new Date(); midnight.setHours(0, 0, 0, 0);
  const bucket = (at: number) => (at >= midnight.getTime() ? 0 : at >= midnight.getTime() - 6 * 86400000 ? 1 : 2);
  const dayHead = (g: any[], gi: number) => !daysOn || (gi > 0 && bucket(groups[gi - 1][0].at) === bucket(g[0].at)) ? null
    : <Mo key={'d' + g[0].id} motionKey="glow.r72_notifications_screen_section_header_stick" now><Text accessibilityRole="header" style={[T.tiny, { marginBottom: 6, marginTop: gi ? 6 : 0 }]}>{[$t("app.screens.System.today", "TODAY"), $t("app.screens.System.this_week", "THIS WEEK"), $t("app.screens.System.earlier", "EARLIER")][bucket(g[0].at)]}</Text></Mo>;
  const names: string[] = navigation.getState?.()?.routeNames ?? []; const opens = (n: any) => (n.route ? canOpen(n.route, names) && !REMOVED.has(n.route) : n.module === 'chat'); const lost = (n: any) => goneOn && !!n.route && !opens(n);
  const gone = (id: string) => { useStore.setState(s => ({ notices: s.notices.filter(n => n.id !== id) }) as any); setOlder(o => o.filter(n => n.id !== id)); };
  const remove = (id: string) => { if (!online()) return gone(id); call('DELETE', `/notices/${id}`).then(() => gone(id)).catch(e => (e?.status === 404 ? gone(id) : show(`Not removed. ${e.message}`, 'err'))); };
  const clearRead = async () => { if (!all.some(n => n.read)) return show($t('app.screens.System.none_read', 'There are no read notifications to clear.')); if (!(await confirm({ title: $t('app.screens.System.clear_read_ask', 'Clear all read notifications?'), message: $t('app.screens.System.clear_read_gone', 'They can’t be brought back. Unread ones stay.'), ok: $t('app.screens.System.clear_read_yes', 'Clear') }))) return; const clear = () => { useStore.setState(s => ({ notices: s.notices.filter(n => !n.read) }) as any); setOlder(o => o.filter(n => !n.read)); }; if (!online()) return clear(); call('DELETE', '/notices').then(() => { clear(); show('Cleared read notifications'); tick(); }).catch(e => show(`Not cleared. ${e.message}`, 'err')); };
  const loadOlder = () => { const last = every[every.length - 1]; if (!last || askedOlder.current) return; askedOlder.current = true; setFetching(true);
    call<any>('GET', olderPath(last)).then(r => { setOlder(o => addOlder(o, r.items)); setMore(!!r.nextBefore); }).catch(e => show(e.message, 'err')).finally(() => { askedOlder.current = false; setFetching(false); }); };
  const PINGS_ACTIONS = <View style={{ flexDirection: 'row', flexWrap: 'wrap', flexShrink: 1, justifyContent: 'flex-end', alignItems: 'center', columnGap: 16 }}><Pressable onPress={() => { st.readAll(); setSweep(x => x + 1); }} accessibilityRole="button" accessibilityLabel={$t("app.screens.System.mark_all_read", "Mark all read")} hitSlop={10} style={{ minHeight: 44, justifyContent: 'center' }}><Text style={{ color: linkInk(), fontWeight: '700' }}>{$t("app.screens.System.mark_all_read", "Mark all read")}</Text></Pressable><Pressable onPress={clearRead} accessibilityRole="button" accessibilityLabel={$t("app.screens.System.clear_read_pings", "Clear read notifications")} hitSlop={10} style={{ minHeight: 44, justifyContent: 'center' }}><Text style={{ color: C.inkSoft, fontWeight: '700' }}>{$t("app.screens.System.clear_read", "Clear read")}</Text></Pressable></View>;
  return (
    <Screen keep="Notifications" onEndReached={() => setDrawn(n => (n < list.length ? n + 30 : n))} onRefresh={() => import('../lib/sync').then(m => m.pullSync())}>
      <SkyTop title={$t("app.screens.System.pings", "Pings")} sub={$t('app.screens.System.n_unread', '{n} unread').replace('{n}', String(unreadNotices(st.notices as any, vault)))} right={sky ? undefined : PINGS_ACTIONS} />
      <PromoSlot placement="notifications" />
      {sky ? <View style={{ flexDirection: 'row', justifyContent: 'flex-end', marginTop: -8 }}>{PINGS_ACTIONS}</View> : null}
      {unreadNotices(st.notices as any, vault) ? <QuietHead who="pings" big={num(unreadNotices(st.notices as any, vault), 0)} line={$t("app.engines.QuietLook.waiting", "waiting for you")} /> : <QuietHead who="pings" line={$t("app.engines.QuietLook.all_seen", "Nothing is waiting for you")} />}
      <QuietHoursRow show={show} />
      <NoticeHelp list={all} navigation={navigation} />
      {soc.privacy?.privateAccount ? <Row icon="user" title={$t("app.screens.System.follow_requests", "Follow requests")} sub={$t("app.screens.System.accept_or_decline_who_wants_to_follow_yo", "Accept or decline who wants to follow you")} onPress={() => navigation.navigate('FollowRequests')} /> : null}
      {sidesOn ? <Segmented style={{ marginBottom: S.md }} options={[{ key: 'all', label: $t('app.screens.System.side_all', 'All') }, { key: 'glow', label: $t('app.screens.System.side_glow', 'Glow') }, { key: 'hush', label: $t('app.screens.System.side_hush', 'Hush') }]} value={side as 'all' | 'glow' | 'hush'} onChange={k => kv.set({ side: k })} /> : null}
      <KeptReset show={kv.changed} onPress={kv.reset} style={{ marginTop: -8 }} />
      {sky ? <SkylinePills sky={sky} options={filters} value={f} onChange={setF} wrap />
        : compact ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8, paddingVertical: 2 }} style={{ marginBottom: S.md, flexGrow: 0 }} accessibilityRole="tablist">{filters.map(({ key: k, label }) => <Pressable key={k} accessibilityRole="tab" accessibilityState={{ selected: f === k }} onPress={() => setF(k)}
            style={{ minHeight: 44, paddingHorizontal: 16, borderRadius: 22, justifyContent: 'center', backgroundColor: f === k ? C.violet : C.surface, borderWidth: 1, borderColor: f === k ? C.violet : C.line }}><Text style={{ fontSize: 13, fontWeight: '700', color: f === k ? '#fff' : C.inkSoft }}>{label}</Text></Pressable>)}</ScrollView>
        : <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap', marginBottom: S.lg }}>{filters.map(x => <Chip key={x.key} label={x.label} active={f === x.key} onPress={() => setF(x.key)} />)}</View>}
      {done ? <Fx on={moDone} kind="stamp" trigger={done} style={{ alignSelf: 'center', marginBottom: 8 }}><Icon name="check" size={22} color={C.mint} /></Fx> : null}
      <Fx on={moSweep && sweep > 0} kind="shimmer" trigger={sweep}>{/* R72: useLeave('glow.r72_notifications_screen_notif_swipe_dismiss') (vl4-r72) when joined: on the ping that leaves, not the list */}
      {groups.map((g, gi) => <React.Fragment key={'grp' + g[0].id}>{dayHead(g, gi)}{g.length >= 3 && !openG[g[0].id] ? (
        <Fx key={'g' + g[0].id} on={moStack} kind="pop" trigger={g.length}><Pressable onPress={() => setOpenG(o => ({ ...o, [g[0].id]: true }))} accessibilityRole="button" accessibilityLabel={$t('app.screens.System.stack_open', '{n} notifications: {what}. Tap to show them all').replace('{n}', String(g.length)).replace('{what}', () => g[0].title)} style={{ marginBottom: sky ? 0 : 14 }}>
          {sky ? null : <View style={{ position: 'absolute', left: 12, right: 12, top: 8, height: '100%', borderRadius: 18, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line, opacity: 0.6 }} />}
          <Card style={[{ padding: vsp(6), paddingHorizontal: vsp(12), borderColor: g.some(n => !n.read) ? C.violet : C.line }, ...(sky ? [skyRow(g.some(n => !n.read))!] : [])]}><Row icon={(KIND[g[0].kind] ?? KIND.system).icon} tint={tintOf(g[0].kind)} title={g[0].kind === 'reaction' ? $t('app.screens.System.stack_reactions', '{n} reactions').replace('{n}', String(g.length)) : $t('app.screens.System.stack_n', '{n} notifications').replace('{n}', String(g.length))} sub={`${$t('app.screens.System.stack_more', '{what} and {n} more').replace('{n}', String(g.length - 1)).replace('{what}', () => g[0].title)} · ${ago(g[0].at)}`} /></Card>
        </Pressable></Fx>
      ) : g.map(n => (
        <Fx key={n.id} on={moNew && !n.read} kind="drop"><Card holds style={[{ marginBottom: 10, padding: vsp(6), paddingHorizontal: vsp(12), borderColor: n.read ? C.line : C.violet }, ...(sky ? [skyRow(!n.read)!] : [])]} onPress={lost(n) ? () => { st.readNotice(n.id); setGoneId(g => (g === n.id ? null : n.id)); } : n.read && !opens(n) ? undefined : () => { st.readNotice(n.id); if (opens(n)) openNotice(navigation, n as any); }}>
          <Beside art={festOf(n)}><Row icon={festOf(n) ? undefined : (KIND[n.kind] ?? KIND.system).icon} tint={tintOf(n.kind)} title={n.title} sub={`${(n as any).module === 'chat' ? $t('app.screens.System.from_chat', 'Chat') + ' · ' : ''}${n.body ? n.body + ' · ' : ''}${ago(n.at)}`} right={<Mo motionKey="glow.r72_notifications_screen_follow_back_inline" trigger={!!followBackId(n as any, soc.following, soc.requested)}><View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>{followBackId(n as any, soc.following, soc.requested) ? <Pressable onPress={() => { soc.follow((n.params as any).id); st.readNotice(n.id); }} hitSlop={8} accessibilityRole="button" accessibilityLabel={$t("app.screens.System.follow_back", "Follow back")} style={{ backgroundColor: C.violet, borderRadius: 14, paddingHorizontal: vsp(12), paddingVertical: vsp(6) }}><Text style={{ color: inkOn(C.violet), fontWeight: '700', fontSize: vfs(12) }}>{$t("app.screens.System.follow_back", "Follow back")}</Text></Pressable> : null}{(n as any).why && names.includes('RajiAsk') ? <Pressable onPress={() => navigation.navigate('RajiAsk', { why: (n as any).why })} hitSlop={{ top: 14, bottom: 14, left: 4, right: 4 }} accessibilityRole="button" accessibilityLabel={$t('app.screens.System.why_this', 'Why did I get this?')}><Text style={{ color: linkInk(), fontWeight: '700', fontSize: vfs(12) }}>{$t('app.screens.System.why', 'Why?')}</Text></Pressable> : null}{!n.read ? <View style={{ width: 10, height: 10, borderRadius: 5, backgroundColor: C.pink }} /> : null}<Pressable accessibilityRole="button" onPress={() => remove(n.id)} hitSlop={10} accessibilityLabel={$t("app.screens.System.delete_notification", "Delete notification")} style={TAP44}><Icon name="close" size={16} color={C.inkSoft} /></Pressable></View></Mo>} /></Beside>
          {goneId === n.id && lost(n) ? <StatusPanel status={404} /> : null}
        </Card></Fx>
      ))}</React.Fragment>)}
      </Fx>
      {more && online() && drawn >= list.length ? <Btn small kind="ghost" title={fetching ? $t('app.screens.System.loading_older', 'Loading…') : $t("app.screens.System.load_older_pings", "Load older notifications")} disabled={fetching} onPress={loadOlder} /> : null}
      {!list.length ? <View style={{ gap: S.sm }}>{st.notices.length ? <LoadState empty={f === 'unread' && here.length ? $t('app.screens.System.all_read', 'You have seen everything.') : $t("app.screens.System.no_pings_here", "No notifications here.")} mark="VL_STATE_NO_NOTIFICATIONS" /> : <SyncEmpty empty={$t("app.screens.System.no_pings_here", "No notifications here.")} mark="VL_STATE_NO_NOTIFICATIONS" />}<Btn small kind="ghost" title={$t("app.screens.System.find_people", "Find people to follow")} onPress={() => navigation.navigate('Search')} /></View> : null}
    {toast}</Screen>
  );
}

import { PushBundles } from '../components/PushBundles';
/** Push categories for this account (server: /me/push-prefs) — the old device-only toggles were removed (they did nothing). */
const PUSH_CATS: [string, any, string, string][] = [
  ['messages', 'chat', 'Messages', 'Hush chats, groups, local groups'], ['calls', 'live', 'Calls', 'Incoming voice, face and group calls'],
  ['social', 'heart', 'Glow activity', 'Glows, comments, reactions, follows, mentions'], ['money', 'cash', 'Money', 'Props, orders, payouts'],
  ['location', 'pin', 'Location', 'Safe arrival and place alerts'], ['account', 'shield', 'Account & security', 'Sign-ins, security and standing']];
export function PushPrefsCard() {
  const moBell = useMotion('both.notifications_toggle'); const [ring, setRing] = useState<string | null>(null);
  const [p, setP] = useState<{ categories: Record<string, boolean>; devices: number } | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { setErr(null); if (online()) call<any>('GET', '/me/push-prefs').then(setP).catch(e => setErr(e.status === 404 ? 'Push settings aren’t available right now.' : e.message)); }; useEffect(load, []);
  const [no, setNo] = useState(''); const keep = useRef(inTurn(saver<any>({ set: r => { setP(r); setNo(''); }, load: () => call('GET', '/me/push-prefs'), fail: e => setNo(e.message) }))).current;
  const [ok, setOk] = useState(false); useEffect(() => { if (!ok) return; const h = setTimeout(() => setOk(false), 2500); return () => clearTimeout(h); }, [ok]);
  const set = (k: string, v: boolean) => { if (!p) return; setRing(k + v); setOk(false); keep(() => call<any>('PUT', '/me/push-prefs', { [k]: v })).then(setOk); };
  if (!online()) return <Card><Text style={T.small}>{$t("app.screens.System.sign_in_to_choose_which_push_notificatio", "Sign in to choose which push notifications you get.")}</Text></Card>;
  if (err) return <Card><Text style={T.small}>{err}</Text><Btn small kind="ghost" title={$t("app.components.UI.try_again", "Try again")} onPress={load} /></Card>;
  if (!p) return <Card><Text style={T.small}>{$t("app.screens.System.loading", "Loading…")}</Text></Card>;
  return (
    <Card>
      {PUSH_CATS.filter(([k]) => (k === 'messages' || k === 'calls' ? pageSideOpen('hush') : k !== 'social' || pageSideOpen('glow'))).map(([k, icon, t, sub]) => <Row key={k} icon={icon} title={t} sub={sub} right={<Fx on={moBell && !!ring?.startsWith(k)} kind="wobble" trigger={ring}><Toggle value={p.categories[k] !== false} onChange={v => set(k, v)} label={t} /></Fx>} />)}
      {no ? <Text style={[T.small, { color: C.danger, marginTop: 8 }]}>{no}</Text> : ok ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginTop: 8 }]}>{$t("app.screens.System.saved", "Saved")}</Text> : null}
      <NotifTypes />
      <NotifyLook />
      <NotifTools onReset={setP} />
      <Text style={[T.small, { marginTop: 8 }]}>{p.devices ? `Sent to ${count(p.devices, $t("app.screens.System.device_one", "device"), $t("app.screens.System.device_other", "devices"))} signed in to this account.` : $t('app.screens.System.no_phone_yet', 'No phone gets notifications for this account yet.')}</Text>
      {p.devices || Platform.OS === 'web' ? null : <Btn small icon="bell" title={$t('app.screens.System.allow_push', 'Allow notifications')} style={{ marginTop: 8, alignSelf: 'flex-start' }} onPress={async () => { setNo(''); const r = await allowPush(); if (r.ok) load(); else setNo(r.message); }} />}
    </Card>
  );
}
/** Search engines (public site, opt-in): /me/seo. Teens and private/hidden profiles can't be listed. */
function SeoCard() {
  const [d, setD] = useState<{ indexProfile: boolean; canIndex: boolean; why: string | null } | null>(null); const handle = useSession(x => x.accounts.find(a => a.id === x.activeId)?.handle ?? '');
  const base = useSession(x => x.apiUrl);
  useEffect(() => { if (online()) call<any>('GET', '/me/seo').then(setD).catch(() => setD(null)); }, []);
  const [no, setNo] = useState(''); const keep = useRef(saver<any>({ set: r => { setD(r); setNo(''); }, load: () => call('GET', '/me/seo'), fail: e => setNo(e.message) })).current;
  if (!d) return null;
  const toggle = (v: boolean) => keep(() => call<any>('PUT', '/me/seo', { indexProfile: v }));
  return (
    <Card style={{ marginBottom: 12 }}>
      <Row icon="globe" title={$t("app.screens.System.show_my_profile_in_search_engines", "Show my profile in search engines")} sub={d.canIndex ? (d.indexProfile ? 'Search engines can show your public profile' : 'Off — your profile stays out of search engines') : (d.why ?? 'Not available for this account')}
        right={<Toggle value={d.indexProfile && d.canIndex} onChange={v => d.canIndex && toggle(v)} label={$t("app.screens.System.show_my_profile_in_search_engines", "Show my profile in search engines")} />} />
      {no ? <Text style={[T.small, { color: C.danger, marginTop: 4 }]}>{no}</Text> : null}
      <VideosLookRow />
      <SeenSkipRow />
      <ArrangeHomeRow />
      <VideosFontRow />
      {handle ? <Row icon="link" title={$t("app.screens.System.view_my_public_page", "View my public page")} sub={$t("app.screens.System.what_people_see_on_the_web", "What people see on the web")} onPress={() => Linking.openURL(`${base}/_site/@${handle.replace(/^@/, '')}`).catch(() => {})} /> : null}
    </Card>
  );
}
// Owner 30 Nov: long screens in collapsible groups; a deep link to one section (route.params.section) shows it open.
function Grp({ deep, i, id, title, children }: { deep: boolean; i: number; id: string; title: string; children: React.ReactNode }) {
  return deep ? <Section title={title}>{children}</Section> : <CollapsibleSection screen="Settings" id={id} index={i} title={title}>{children}</CollapsibleSection>;
}
export function Settings({ route, navigation }: any) {
  const simple = useSimple();      // Simple LoopVib: the plain words are the title
  const plainSec: Record<string, string> = { account: $t("app.screens.System.account_security", "Account & security"), privacy: $t("app.screens.System.privacy_data", "Privacy & data"), notifications: $t("app.chat.screens.HushSettings.notifications", "Notifications"), creation: $t("app.screens.System.creation_costs", "Creation & costs"), monetisation: $t("app.screens.System.monetisation", "Monetisation"), audit: $t("app.screens.System.audit_trail_this_device", "Audit trail (this device)") };
  const sec: string | undefined = route?.params?.section; const show_ = (k: string) => !sec || sec === k;
  const newAuth = useSwitch('newAuthUI');
  const duetsOn = useConfig(c => (c.cfg.features as any).duets === true); const eachOn = useConfig(c => (c.cfg.features as any).uploadQualityEach === true);
  const autoSaveOn = useConfig(c => (c.cfg.features as any).autoSaveOwnPosts === true); const autoSave = useStore(s => (s.settings as any).autoSaveOwn === true);   // owner OK 12 Dec (OFF)
  const trustOn = useConfig(c => { const f = c.cfg.features as any; return f.trust === true && (f.trustVault === true || f.realmark === true); });   // R123
  const emergencyOn = useConfig(c => (c.cfg.features as any).emergency_info === true); const [emergencyKept, setEmergencyKept] = useState(false); const meNow = useSession(x => x.activeId);   // R138: off, but saved info must stay deletable
  useEffect(() => { setEmergencyKept(false); if (emergencyOn || !meNow || !online() || !show_('privacy')) return; let live = true; call<any>('GET', '/me/emergency-info').then(r => { if (live && Array.isArray(r?.contacts)) setEmergencyKept(true); }).catch(() => {}); return () => { live = false; }; }, [emergencyOn, meNow]);
  const numberFindOn = useConfig(c => (c.cfg.features as any).contactMatch === true); const [numberKept, setNumberKept] = useState(false);   // O3: off, but "let people find me" must stay possible to turn off
  useEffect(() => { setNumberKept(false); if (numberFindOn || !meNow || !online() || !show_('privacy')) return; let live = true; call<any>('GET', '/me/contacts/findable').then(r => { if (live && r?.on === true) setNumberKept(true); }).catch(() => {}); return () => { live = false; }; }, [numberFindOn, meNow]);
  const st = useStore(); const s = st.settings; const set = st.setSetting; const uq = useUploadQuality(); const cfgLimits = useConfig(c => c.cfg.limits);
  const { toast, show } = useToast();
  const ai = useAi(); const aiSays = ai.ai.state === 'on' ? 'Captions made for you. Off: you type them yourself. Trimming, joining and effects aren’t AI.' : ai.ai.state === 'off' ? 'Off: you type captions yourself. Trimming, joining and effects aren’t AI.' : ai.ai.state === 'loading' ? 'Reading…' : ai.ai.say;
  const setAi = async (v: boolean) => { const no = await ai.set(v); if (no) show(no, 'err'); };
  const asks = s.biometric !== false; const [busyAsk, setBusyAsk] = useState(false);   // R114 port (owner's question 56)
  const setAsks = async (v: boolean) => {
    if (busyAsk) return; setBusyAsk(true); const who = useSession.getState().activeId;
    try { const r = await mayChange(thisPhone, v); if (!r.ok) return show(r.say!, 'err'); if (useSession.getState().activeId !== who) return; if (online()) await call('PUT', '/settings', { biometric: v }); if (useSession.getState().activeId === who) useStore.setState(x => ({ settings: { ...x.settings, biometric: v } })); }
    catch (e: any) { show(e.message, 'err'); } finally { setBusyAsk(false); }
  };
  return (
    <View style={{ flex: 1 }}>
      <Screen onRefresh={() => import('../lib/sync').then(m => m.pullSync())}>
        <Mo motionKey="both.r72_shared_settings_search_jump" now={!!sec}><SkyTop title={simple ? (sec ? plainSec[sec] : $t("app.screens.Extras.settings", "Settings")) : sec ? ({ account: "VibeID", privacy: "VibeShield", notifications: "VibeNotify", creation: "VibeFlow", monetisation: "VibeCreator", audit: "VibeVault" } as any)[sec] : "Control Room"} sub={sec && !simple ? ({ account: "Account & security", privacy: "Privacy & data", notifications: "Notifications", creation: "Creation & costs", monetisation: "Monetisation", audit: "Audit trail" } as any)[sec] : undefined} /></Mo>
        {!sec ? <SectionsToolbar screen="Settings" /> : null}
        {!sec ? <FeedbackPrompt app="glow" /> : null}
        {!sec ? <TellUsRows navigation={navigation} /> : null}
        {show_('account') ? <Grp deep={!!sec} i={0} id="account-security" title={$t("app.screens.System.account_security", "Account & security")}>
          <Card>
            <Row icon="user" title={st.user.name} sub={st.user.handle} />
            <MyShortId onCopied={() => show('ID copied')} />
            {newAuth ? <Row icon="user" title={$t("app.screens.System.account_hub", "Account")} sub={$t("app.screens.System.account_hub_sub", "Sign-in, security and your data")} onPress={() => navigation.navigate('AccountHub')} /> : null}
            <Row icon="shield" title={$t("app.screens.System.security_centre", "Security centre")} sub={$t("app.screens.System.sign_ins_devices_alerts_and_a_security_c", "Sign-ins, devices, alerts and a security checkup")} onPress={() => navigation.navigate('SecurityCenter')} />
            <Row icon="fingerprint" title={$t("app.screens.System.ask_before_cash_out", "Ask before cash-out")} sub={$t("app.screens.System.this_phone_s_fingerprint_face_or_screen_", "This phone’s fingerprint, face or screen lock, each time. Not asked in a browser.")} right={<Toggle value={asks} onChange={setAsks} label={$t("app.screens.System.ask_before_cash_out", "Ask before cash-out")} />} />
            <Row icon="lock" title={$t("app.screens.System.two_factor_sign_in", "Two-factor sign-in")} sub={$t("app.screens.System.authenticator_app_recovery_codes", "Authenticator app + recovery codes")} onPress={() => navigation.navigate('TwoFactor')} />
            {catalogOn(itemId(43, 10, 1), 'glow') ? <Row icon="shield" title={$t("app.screens.System.safety_centre", "Safety centre")} sub={$t("app.screens.System.blocking_reporting_tips_and_account_reco", "Blocking, reporting, tips and account recovery")} onPress={() => navigation.navigate('SafetyCentre')} /> : null}
            {catalogOn(itemId(54, 2, 1), 'glow') ? <Row icon="compass" title={$t("app.screens.System.quick_tour", "Quick tour")} sub={$t("app.screens.System.five_cards_on_what_loopvib_can_do", "Five cards on what LoopVib can do")} onPress={() => navigation.navigate('FeatureTour')} /> : null}
            {catalogOn(itemId(54, 4, 1), 'glow') ? <Row icon="spark" title={$t("app.screens.System.replay_getting_started", "Replay getting started")} sub={$t("app.screens.System.walk_through_the_first_steps_again", "Walk through the first steps again")} onPress={() => navigation.navigate('GetStarted')} /> : null}
            <Row icon="layers" title={$t("app.screens.System.your_devices", "Your devices")} sub={$t("app.screens.System.where_you_re_signed_in", "Where you're signed in")} onPress={() => navigation.navigate('Devices')} />
            <Row icon="clock" title={$t("app.screens.System.account_activity", "Account activity")} sub={$t("app.screens.System.sign_ins_and_security_changes", "Sign-ins and security changes")} onPress={() => navigation.navigate('AccountActivity')} />
            <Row icon="flag" title={$t("app.screens.System.account_standing", "Account standing")} sub={$t("app.screens.System.removed_content_limits_appeals", "Removed content, limits, appeals")} onPress={() => navigation.navigate('AccountStanding')} />
            <Row icon="download" title={$t("app.screens.System.download_my_data", "Download my data")} onPress={() => navigation.navigate('MyData')} />
            <Row icon="close" tint={C.danger} title={$t("app.screens.System.delete_account", "Delete account")} onPress={() => navigation.navigate('DeleteAccount')} />
          </Card>
        </Grp> : null}
        {show_('privacy') ? <TourSpot id="settings.privacy"><Grp deep={!!sec} i={1} id="privacy-data" title={$t("app.screens.System.privacy_data", "Privacy & data")}>
          <SeoCard />
          <LocationChoiceCard />
          {ai.ai.state !== 'none' ? <Card style={{ marginBottom: 12 }}><Row icon="spark" title={$t("app.screens.System.ai_features", "AI features")} sub={aiSays} right={ai.ai.state === 'on' || ai.ai.state === 'off' ? <Toggle value={ai.ai.state === 'on'} onChange={setAi} label={$t("app.screens.System.ai_features", "AI features")} /> : ai.ai.state === 'unknown' ? <View style={{ gap: 6 }}><Btn small kind="ghost" title={$t("app.screens.System.read_again", "Read again")} onPress={ai.load} /><Btn small kind="ghost" title={$t("app.screens.System.switch_off", "Switch off")} disabled={ai.busy} onPress={() => setAi(false)} /></View> : undefined} /></Card> : null}
          <Card style={{ marginBottom: 12 }}>
            <Row icon="shield" title={$t("app.screens.System.guardian_consent", "Guardian consent")} sub={$t("app.screens.System.for_accounts_under_18", "For accounts under 18")} onPress={() => navigation.navigate('GuardianConsent')} />
            <Row icon="user" title={$t("app.screens.System.nominee", "Nominee")} sub={$t("app.screens.System.someone_who_can_act_on_your_data_if_you_", "Someone who can act on your data if you can't")} onPress={() => navigation.navigate('Nominee')} />
            {numberFindOn || numberKept ? <Row icon="user" title={$t("app.screens.System.find_by_number", "Find people by number")} sub={$t("app.screens.System.find_by_number_sub", "Find people you know, and let them find you")} onPress={() => navigation.navigate('FindByNumber')} /> : null}
            {emergencyOn || emergencyKept ? <Row icon="heart" title={$t("app.screens.System.emergency_info", "Emergency info")} sub={$t("app.screens.System.optional_contacts_and_medical_notes_for_", "Optional contacts and medical notes for a real emergency")} onPress={() => navigation.navigate('EmergencyInfo')} /> : null}
          </Card>
          <Card>
            {trustOn ? <Row icon="shield" title={$t("app.screens.System.trust_seals", "Trust & seals")} sub={$t("app.screens.System.optional_your_seals_checks_and_documents", "Optional. Your seals, checks and documents")} onPress={() => navigation.navigate('MyTrust')} /> : null}
            <Row icon="eye" title={$t("app.screens.System.muted_blocked", "Muted & blocked")} sub={$t("app.screens.System.accounts_words_and_posts_you_ve_muted_hi", "Accounts, words and posts you've muted, hidden, restricted or blocked")} onPress={() => navigation.navigate('MutedAndBlocked')} />
            {catalogOn(itemId(44, 8, 1), 'glow') ? <Row icon="clock" title={$t("app.screens.System.how_long_we_keep_things", "How long we keep things")} sub={$t("app.screens.System.read_notifications_search_history_and_mo", "Read notifications, search history and more")} onPress={() => navigation.navigate('RetentionView')} /> : null}
            {sec ? <Row icon="download" title={$t("app.screens.System.download_my_data", "Download my data")} onPress={() => navigation.navigate('MyData')} /> : null}{/* redesign 19 Dec: shown once in the full list (Account has it) */}
            <Row icon="check" title={$t("app.screens.System.consent_records", "Consent records")} sub={$t("app.screens.System.what_you_agreed_to_and_when", "What you agreed to, and when")} onPress={() => navigation.navigate('Consents')} />
            {sec ? <Row icon="trash" title={$t("app.screens.System.request_account_deletion", "Request account deletion")} tint={C.danger} onPress={() => navigation.navigate('DeleteAccount')} /> : null}
          </Card>
        </Grp></TourSpot> : null}
        {show_('notifications') ? <Grp deep={!!sec} i={2} id="push-notifications" title={$t("app.screens.System.push_notifications", "Push notifications")}>
          <QuietHoursRow show={show} />
          <PushPrefsCard />
          <PushBundles />
          <OtherNotifs navigation={navigation} />
        </Grp> : null}
        {show_('account') ? <AppIconPicker /> : null}
        {show_('creation') ? <Grp deep={!!sec} i={3} id="creation-costs" title={$t("app.screens.System.creation_costs", "Creation & costs")}>
          <Card>
            <Text style={T.tiny}>{$t("app.screens.System.upload_quality", "UPLOAD QUALITY")}</Text>
            <View style={{ flexDirection: 'row', gap: 8, marginVertical: 10, flexWrap: 'wrap' }}>{UPLOAD_QUALITY.map(o => <Chip key={o.key} label={o.label} active={uq.q === o.key} onPress={() => uq.set(o.key)} />)}</View>
            <Text style={[T.small, { marginBottom: 10 }]}>{qualitySub(uq.q, cfgLimits)}. {qualityNote(cfgLimits)}</Text>
            {eachOn && Platform.OS !== 'web' ? <Row icon="image" title={$t("app.screens.System.quality_each", "Ask each time")} sub={$t("app.screens.System.quality_each_sub", "Pick 720p, HD or Original for every photo or video")}
              right={<Toggle value={uq.each} onChange={v => uq.setEach(v)} label={$t("app.screens.System.quality_each", "Ask each time")} />} /> : null}
            {autoSaveOn && Platform.OS !== 'web' ? <Row icon="download" title={$t("app.screens.System.auto_save_own", "Save my posts to my gallery")} sub={$t("app.screens.System.auto_save_own_sub", "After a post goes up, keep a copy of its photo or video on this phone")}
              right={<Toggle value={autoSave} onChange={v => useStore.getState().setSetting('autoSaveOwn' as any, v)} label={$t("app.screens.System.auto_save_own", "Save my posts to my gallery")} />} /> : null}
            {duetsOn ? <Row icon="play" title={$t("app.screens.Duet.duets", "Pairclips")} sub={$t("app.screens.Duet.let_others_put_their_video_next_to_yours", "Let others put their video next to yours")} onPress={() => navigation.navigate('DuetSettings')} /> : null}
          </Card>
        </Grp> : null}
        {show_('monetisation') ? <Grp deep={!!sec} i={4} id="monetisation" title={$t("app.screens.System.monetisation", "Monetisation")}>
          <KycStatusCard navigation={navigation} />
          <Card>
            <Row icon="cash" title={$t("app.screens.System.minimum_payout", "Minimum payout")} sub={$t("app.screens.System.set_by_vibeloop_you_see_it_and_your_bala", "Set by LoopVib. You see it, and your balance, where you cash out.")} onPress={() => navigation.navigate('Payout')} />
          </Card>
        </Grp> : null}
        {show_('audit') ? <Grp deep={!!sec} i={5} id="audit-trail-this-device" title={$t("app.screens.System.audit_trail_this_device", "Audit trail (this device)")}>
          <Card>{st.audit.slice(0, 5).map(a => <Row key={a.id} icon="shield" title={auditWords(a.action)} sub={/^[a-z]+-[0-9a-f]{8,}/.test(a.detail) ? ago(a.at) : `${a.detail} · ${ago(a.at)}`} />)}{!st.audit.length ? <Text style={T.small}>{$t("app.screens.System.no_actions_yet", "No actions yet.")}</Text> : null}</Card>
        </Grp> : null}
        {!sec ? <StaffBuild /> : null}
        {!sec ? <MadeBy style={{ marginTop: 8 }} /> : null}
      </Screen>
      {toast}
    </View>
  );
}

/** Redesign 19 Dec: notification settings in one place. Hush keeps its own page; here it is a link (shown only when the admin has it on). */
function OtherNotifs({ navigation }: any) {
  const hushOn = useConfig(c => (c.cfg.features as any).hushSettings !== false);
  if (!hushOn) return null;
  return <Card style={{ marginTop: 12 }}><Row icon="chat" title={$t("app.screens.System.hush_notifications", "Hush notifications")} sub={$t("app.screens.System.hush_notifications_sub", "Previews, who wrote, quiet hours, pause")} onPress={() => navigation.navigate('HushNotifications')} /></Card>;
}

/** owner 21 Dec: each person picks their Videos page look, only when staff allow it (videoLooks + videoLook.perPerson) */
/** owner 22 Dec: each person picks the Videos font, only when staff allow it (videoFonts + videoLook.perPerson) */
function VideosFontRow() {
  const on = usePerPersonFont(); const fam = useVideoFont();
  if (!on) return null;
  return <Row icon="text" title={$t('app.screens.System.videos_font', 'Videos font')} sub={fam ?? ''}
    right={<ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6 }}>{FONTS.map(f => <Btn key={f.key || 'phone'} small kind="ghost" title={f.name} onPress={() => pickFont(f.key)} />)}</ScrollView>} />;
}
/** owner 21 Dec ideas: each person may hide feed posts they've already seen, when staff turn seenSkip on */
function SeenSkipRow() {
  const on = useSwitch('seenSkip'); const v = useSeenSkip();
  if (!on) return null;
  return <Row icon="eye" title={$t('app.screens.System.seen_skip', "Skip posts I've seen")} sub={$t('app.screens.System.seen_skip_sub', 'Your feed leaves out posts you looked at before')} right={<Toggle label={$t('app.screens.System.seen_skip', "Skip posts I've seen")} value={v} onChange={setSeenSkip} />} />;
}
function VideosLookRow() {
  const on = usePerPersonLook(); const now = useVideoLook();
  if (!on) return null;
  return <Row icon="play" title={$t('app.screens.System.videos_look', 'Videos look')} sub={LOOKS.find(l => l.key === now?.key)?.name ?? ''}
    right={<View style={{ flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 6 }}>{LOOKS.map(l => <Btn key={l.key} small kind={now?.key === l.key ? 'ink' : 'ghost'} title={l.name} onPress={() => pickLook(l.key)} />)}<AskRajiBtn about={$t('app.screens.System.videos_look_raji', 'Which Videos look suits me?')} /></View>} />;
}

/** 26 Dec (owner OK six gaps): staff only. The server answers 404 to everyone else and while staffBuild is OFF, so nothing shows. */
function StaffBuild() {
  const [b, setB] = useState<{ server: string; environment: string } | null>(null);
  useEffect(() => { let on = true; if (online()) call<any>('GET', '/me/build').then((r: any) => { if (on) setB(r); }).catch(() => {}); return () => { on = false; }; }, []);
  if (!b) return null;
  const where = b.environment === 'live' ? $t('app.screens.System.build_live', 'live server') : $t('app.screens.System.build_test', 'test server');
  return <Text style={[T.small, { marginTop: 8, textAlign: 'center' }]} selectable>{$t('app.screens.System.build_line', 'Staff only: app {app}, server {server}, {where}').replace('{app}', APP_VERSION).replace('{server}', String(b.server)).replace('{where}', where)}</Text>;
}

/** 26 Dec (owner OK six gaps): Arrange Home. Order and hide the Home parts; kept on this phone. Admin switch homeArrange (OFF). */
function ArrangeHomeRow() {
  const on = useSwitch('homeArrange'); const acct = useSession(x => x.activeId); const l = useHomeLayout(acct); const [open, setOpen] = useState(false);
  if (!on) return null;
  const order = l ? [...l.order.filter(p => PARTS.includes(p)), ...PARTS.filter(p => !l.order.includes(p))] : PARTS;
  return <>
    <Row icon="home" title={$t('app.screens.System.arrange_home', 'Arrange Home')} sub={$t('app.screens.System.arrange_home_sub', 'Put the Home parts in your order and hide the ones you don\'t use')} onPress={() => setOpen(o => !o)} />
    {open ? <View style={{ gap: 6, marginBottom: 8 }}>
      {order.map((p, i) => <View key={p} style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
        <Text style={[T.body, { flex: 1 }]}>{$t('app.home_part.' + p, PART_NAMES[p])}</Text>
        <Btn small kind="ghost" title={$t('app.screens.System.up', 'Up')} disabled={i === 0} onPress={() => saveHome(move(l, p, -1))} />
        <Btn small kind="ghost" title={$t('app.screens.System.down', 'Down')} disabled={i === order.length - 1} onPress={() => saveHome(move(l, p, 1))} />
        {p === 'tabs' ? <View style={{ width: 50 }} /> : <Toggle value={!(l?.hidden ?? []).includes(p)} onChange={() => saveHome(toggle(l, p))} label={PART_NAMES[p]} />}
      </View>)}
      <Btn small kind="ghost" title={$t('app.screens.System.reset_default', 'Reset to default')} disabled={!l} onPress={() => saveHome(null)} />
    </View> : null}
  </>;
}
