import { arrows } from '../lib/rtlRules';
import { FirstLine } from './Glyph';
import { linkInk } from '../lib/linkInk';
import { topEdge } from '../lib/topEdge';
import { vfs, vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { errCode } from '../lib/errCode';
// System states the owner spec lists (EM-17-137 slow network, EM-17-146 optional update, EM-17-151 unexpected error).
// Mounted once in App.tsx. None of them blocks the app: the update note can be dismissed per version, the slow-network
// pill disappears when requests get fast again, and the error screen offers Try again (remounts the app tree).
import { MotionArt } from './MotionArt';
import { Icon, type IconName } from './Icon';
import { useMotionArt } from '../lib/motion';
import { useLightSignal, weakNow } from '../lib/lowSignal';
import { C } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, Linking, Platform } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import { useConfig, versionLt } from '../lib/config';
import { APP_VERSION } from '../lib/api';
import { quiet, useRoute } from '../lib/guard';
import { dateTime } from '../lib/locale';
import { allSoon, nextPlanned, pausedNow, soonKey, type Mine } from '../lib/plannedWork';

/** lib/api reports each request's duration here; a rolling median over 8 requests > 4 s = slow. */
export const useNetSpeed = create<{ samples: number[]; slow: boolean }>(() => ({ samples: [], slow: false }));
export function reportLatency(ms: number) {
  const s = [...useNetSpeed.getState().samples, ms].slice(-8); const sorted = [...s].sort((a, b) => a - b);
  useNetSpeed.setState({ samples: s, slow: s.length >= 4 && sorted[Math.floor(sorted.length / 2)] > 4000 });
}

export function SlowNetworkPill() {
  const light = useLightSignal() && weakNow(), late = useNetSpeed(s => s.slow), slow = late || light;
  // Said for a few seconds each time the connection turns slow, then out of the way: it lies over the page's title (14 Dec, looked at on a slow line).
  const [said, setSaid] = useState(false); useEffect(() => { if (!slow) { setSaid(false); return; } const t = setTimeout(() => setSaid(true), 5000); return () => clearTimeout(t); }, [slow]);
  if (!slow || said) return null;
  return (
    <View pointerEvents="none" accessibilityRole="alert" accessibilityLabel={light ? $t('app.components.SystemStates.light', 'Weak signal: small pictures, videos wait for a tap') : $t("app.components.SystemStates.slow_connection_things_may_take_longer_t", "Slow connection. Things may take longer to load.")}
      style={{ position: 'absolute', top: topEdge(54), alignSelf: 'center', backgroundColor: 'rgba(0,0,0,.72)', borderRadius: 999, paddingHorizontal: vsp(12), paddingVertical: vsp(6) }}>
      <Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(12) }}>{light ? $t('app.components.SystemStates.light', 'Weak signal: small pictures, videos wait for a tap') : $t("app.components.SystemStates.slow_connection_things_may_take_longer", "Slow connection · things may take longer")}</Text>
    </View>
  );
}

const STORE: Record<string, string> = { android: 'https://play.google.com/store/apps/details?id=app.vibeloop.mobile', ios: 'https://apps.apple.com/' };  // fallback for older servers
type Upd = { updateAvailable: boolean; required: boolean; latest: string; url?: string; message?: string };
/** The store page of this phone: what Admin → Our Apps says, else the one built in. */
export async function openStore() {
  const u: Upd | null = await require('../lib/api').call('GET', `/apps/update?platform=${Platform.OS === 'ios' ? 'ios' : 'android'}&version=${encodeURIComponent(APP_VERSION)}`, undefined, 3000).catch(() => null);
  await Linking.openURL(/^https:\/\//.test(u?.url ?? '') ? u!.url! : STORE[Platform.OS] ?? STORE.android).catch(() => {});
}
/** Update note. Store links + latest/minimum versions come from Admin → Our Apps (server lane GET /apps/update);
 *  an older server without that endpoint falls back to access.latestAppVersion. "Later" is hidden when the update is required. */
export function UpdateNote() {
  const acc = useConfig(s => s.cfg.access); const [hidden, setHidden] = useState<string | null>(null); const [u, setU] = useState<Upd | null | undefined>(undefined);
  useEffect(() => { AsyncStorage.getItem('vibeloop.updateDismissed').then(setHidden).catch(() => {}); }, []);
  useEffect(() => {
    if (Platform.OS === 'web') return;
    const { call } = require('../lib/api');
    call('GET', `/apps/update?platform=${Platform.OS === 'ios' ? 'ios' : 'android'}&version=${encodeURIComponent(APP_VERSION)}`).then((r: Upd) => setU(r)).catch(() => setU(null));
  }, [acc?.latestAppVersion]);
  if (Platform.OS === 'web' || u === undefined) return null;
  const fb = acc?.latestAppVersion && acc.latestAppVersion !== '0.0.0' && versionLt(APP_VERSION, acc.latestAppVersion)
    ? { updateAvailable: true, required: false, latest: acc.latestAppVersion, url: STORE[Platform.OS] ?? STORE.android, message: acc?.updateMessage } : null;
  // Our Apps with no LoopVib release filled in answers latest: null; that must not switch off the access.latestAppVersion note.
  const d = u?.latest ? u : fb;
  if (!d || !d.updateAvailable || !d.latest || (!d.required && hidden === d.latest)) return null;
  const url = d.url && /^https:\/\//.test(d.url) ? d.url : (STORE[Platform.OS] ?? STORE.android);
  const dismiss = () => { setHidden(d.latest); AsyncStorage.setItem('vibeloop.updateDismissed', d.latest).catch(() => {}); };
  return (
    <View style={{ position: 'absolute', left: 12, right: 12, bottom: 96, backgroundColor: '#16245A', borderRadius: 16, padding: vsp(14), flexDirection: 'row', alignItems: 'center', gap: 10 }} accessibilityRole="alert">
      <Text style={{ color: '#fff', flex: 1, fontWeight: '600' }}>{d.message || (d.required ? 'Please update LoopVib to keep using it.' : 'A new version of LoopVib is available.')} ({d.latest})</Text>
      <Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} onPress={() => Linking.openURL(url).catch(() => {})} accessibilityRole="button"><Text style={{ color: '#6FA8FF', fontWeight: '800' }}>{$t("app.components.SystemStates.update", "Update")}</Text></Pressable>
      {d.required ? null : <Pressable onPress={dismiss} accessibilityRole="button" accessibilityLabel={$t("app.components.SystemStates.not_now", "Not now")} hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }}><Text style={{ color: 'rgba(255,255,255,.7)', fontWeight: '700' }}>{$t("app.components.SystemStates.later", "Later")}</Text></Pressable>}
    </View>
  );
}

/** UX gap 10 (features.maintenanceHeadsUp, OFF): a soft note before planned work, from the start time staff gave a status notice (GET /status/public).
 *  It can be closed (per notice), opens Service status, and stays out of calls, sign-in and payments. The full-screen block stays for the work itself. */
export function MaintenanceSoon({ navigate }: { navigate: (route: string) => void }) {
  const on = useConfig(s => (s.cfg.features as any)?.maintenanceHeadsUp === true); useRoute(x => x.name);      // drawn again on each page: never over a call, sign-in or payment
  const mine = useConfig(s => (s.cfg as any)?.plannedWork as Mine[] | undefined);      // planned maintenance of this person's zone (plannedWork, OFF)
  const [list, setList] = useState<any[] | null>(null); const [closed, setClosed] = useState<string | null>(null); const [tick, setTick] = useState(0);
  useEffect(() => { AsyncStorage.getItem('vibeloop.maintSoonClosed').then(setClosed).catch(() => {}); }, []);
  useEffect(() => {
    if (!on) return; let live = true; const { call } = require('../lib/api');
    const get = () => call('GET', '/status/public', undefined, 8000).then((r: any) => { if (live) setList(r?.notices ?? []); }).catch(() => {});
    get(); const t = setInterval(() => { get(); setTick(x => x + 1); }, 600_000); return () => { live = false; clearInterval(t); };
  }, [on]);
  useEffect(() => { if (!mine?.length) return; const t = setInterval(() => setTick(x => x + 1), 60_000); return () => clearInterval(t); }, [mine]);
  const now = pausedNow(mine, Date.now(), closed), n = now ?? nextPlanned(allSoon(mine, on ? list : []), Date.now(), closed); void tick;      // tick: asked again every 10 minutes, and the clock moves on
  if (!n || quiet()) return null;
  const close = () => { const k = soonKey(n); setClosed(k); AsyncStorage.setItem('vibeloop.maintSoonClosed', k).catch(() => {}); };
  const when = dateTime(n.startsAt) + (n.until ? ` – ${dateTime(n.until, { hour: '2-digit', minute: '2-digit' })}` : '');
  return (
    <View accessibilityRole="alert" style={{ position: 'absolute', left: 12, right: 12, bottom: 160, backgroundColor: C.surface, borderRadius: 16, borderWidth: 1, borderColor: C.line, padding: vsp(12), flexDirection: 'row', gap: 10, alignItems: 'flex-start', shadowColor: '#000', shadowOpacity: 0.1, shadowRadius: 10, elevation: 4 }}>
      <FirstLine of={14}><Icon name="clock" size={18} color={C.violet} /></FirstLine>
      <View style={{ flex: 1 }}>
        <Text style={{ color: C.ink, fontWeight: '800' }}>{now ? $t('app.components.SystemStates.paused_now', 'Paused now') : $t('app.components.SystemStates.planned_work', 'Planned work')} · {when}</Text>
        <Text style={{ color: C.ink, marginTop: 2 }} numberOfLines={3}>{n.title}{n.body ? ` — ${n.body}` : ''}</Text>
        <Text style={{ color: C.inkSoft, marginTop: 2, fontSize: vfs(12) }}>{(n as Partial<Mine>).app === false ? $t('app.components.SystemStates.planned_part', 'The rest of LoopVib works as usual. Your data is safe.') : $t('app.components.SystemStates.planned_pause', 'LoopVib may pause for a while then. Your data is safe.')}</Text>
        <Pressable onPress={() => navigate('ServiceStatus')} accessibilityRole="link" style={{ minHeight: 44, justifyContent: 'center', alignSelf: 'flex-start' }}><Text style={{ color: linkInk(), fontWeight: '800' }}>{arrows(`${$t('app.components.SystemStates.planned_details', 'Service status')} →`)}</Text></Pressable>
      </View>
      <Pressable onPress={close} accessibilityRole="button" accessibilityLabel={$t('app.components.SystemStates.planned_close', 'Close this note')} style={{ minWidth: 44, minHeight: 44, alignItems: 'center', justifyContent: 'center' }}><Icon name="close" size={18} color={C.inkSoft} /></Pressable>
    </View>
  );
}

export { errCode } from '../lib/errCode';

/** Last-resort error screen: a crash in any screen shows this instead of a blank app. */
export class AppErrorBoundary extends React.Component<{ children: React.ReactNode }, { err: Error | null; key: number }> {
  state = { err: null as Error | null, key: 0 };
  static getDerivedStateFromError(err: Error) { return { err }; }
  componentDidCatch(err: Error) { try { console.warn('[vibeloop] screen crashed:', err?.message); require('../lib/crash').report(err, false, 'app'); } catch {}
    // a broken design must never keep the app from opening: the next start falls back to the default look (owner, 8 Dec)
    try { require('../theme/designs').fallbackToDefaultDesign(); } catch {} }
  render() {
    if (!this.state.err) return <React.Fragment key={this.state.key}>{this.props.children}</React.Fragment>;
    return (
      <View style={{ flex: 1, backgroundColor: '#0C1638', alignItems: 'center', justifyContent: 'center', padding: vsp(30) }}>
        <Text style={{ color: '#fff', fontSize: vfs(24), fontWeight: '900', textAlign: 'center' }}>{$t("app.components.SystemStates.something_went_wrong", "Something went wrong")}</Text>
        <Text style={{ color: 'rgba(255,255,255,.75)', textAlign: 'center', marginTop: 10 }}>{$t("app.components.SystemStates.your_data_is_safe_try_again_if_it_keeps_", "Your data is safe. Try again — if it keeps happening, report it from Help.")}</Text>
        {/* Short technical code (error name + first 120 chars) so a screenshot names the failing field; no request data. */}
        <Text selectable style={{ color: 'rgba(255,255,255,.45)', fontSize: vfs(11), textAlign: 'center', marginTop: 12 }}>{errCode(this.state.err)}</Text>
        <Pressable onPress={() => this.setState(s => ({ err: null, key: s.key + 1 }))} accessibilityRole="button" style={{ marginTop: 22, backgroundColor: '#6FA8FF', paddingHorizontal: vsp(26), paddingVertical: vsp(13), borderRadius: 999 }}>
          <Text style={{ fontWeight: '900', color: '#0C1638' }}>{$t("app.components.SystemStates.try_again", "Try again")}</Text>
        </Pressable>
      </View>
    );
  }
}

/** EM-17-141/142/149: one honest panel for "no permission", "not available" and "nothing here yet", chosen from the
 *  API error status, so screens don't each invent their own wording. */
const ICON: Record<'empty' | 'forbidden' | 'gone' | 'region' | 'offline' | 'error', IconName> = { empty: 'spark', forbidden: 'lock', gone: 'eye', region: 'globe', offline: 'bolt', error: 'flag' };
export function StatusPanel({ status, message, onRetry, empty }: { status?: number; message?: string | null; onRetry?: () => void; empty?: string }) {
  const art = useMotionArt('admin.empty_state_art');      // L26: the admin's picture when uploaded; otherwise a built-in icon for every state
  const kind = empty ? 'empty' : status === 403 ? 'forbidden' : status === 404 || status === 410 ? 'gone' : status === 451 ? 'region' : status === 0 ? 'offline' : 'error';
  const title = { empty: 'Nothing here yet', forbidden: "You don't have access", gone: 'This isn’t available', region: 'Not available in your region', offline: "You're offline", error: 'Something went wrong' }[kind];
  const body = empty ?? ({ forbidden: 'It may be private, or the owner limited who can see it.', gone: 'It may have been removed or expired.', region: 'This isn’t offered where you are yet.', offline: 'Check your connection and try again.', error: message ?? 'Please try again.' } as any)[kind];
  return (
    <View accessibilityRole="summary" style={{ alignItems: 'center', padding: vsp(24) }}>
      {kind === 'empty' && art ? <MotionArt slot="admin.empty_state_art" motionKey="admin.empty_state_art" kind="float" style={{ width: 140, height: 110, marginBottom: 10 }} />
        : <View accessible={false} style={{ width: 72, height: 72, borderRadius: 36, backgroundColor: C.violetSoft, alignItems: 'center', justifyContent: 'center', marginBottom: 12 }}><Icon name={ICON[kind]} size={32} color={C.violet} /></View>}
      <Text style={{ fontSize: vfs(18), fontWeight: '800', textAlign: 'center', color: C.ink }}>{title}</Text>
      <Text style={{ textAlign: 'center', color: C.inkSoft, marginTop: 6 }}>{body}</Text>
      {onRetry && (kind === 'offline' || kind === 'error') ? <Pressable hitSlop={{ top: 13, bottom: 13, left: 12, right: 12 }} onPress={onRetry} accessibilityRole="button" style={{ marginTop: 14 }}><Text style={{ color: linkInk(), fontWeight: '800' }}>{$t("app.components.SystemStates.try_again", "Try again")}</Text></Pressable> : null}
    </View>
  );
}
