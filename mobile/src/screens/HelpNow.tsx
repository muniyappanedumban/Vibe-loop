// Help in danger (server help_now.py; switch helpNow, OFF; each person can hide it). Hold the button for 3 seconds: trusted people who said yes, delivery people nearby who said yes, and our team.
// 112 is always the person's own press and the phone's own call. The place goes out only while it runs, and only while LoopVib is open; a bar says so.
import { TourSpot } from '../components/Tour';
import { vfs, vsp } from '../theme/tokens';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AppState, Linking, Pressable, Text, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { create } from 'zustand';
import { useNavigation } from '@react-navigation/native';
import { WalkPage } from '../components/engines/live27/cityWalk';
import { isMine } from '../lib/live27/cityReal';
import { Map } from '../chat/LiveLocation';
import { Btn, Card, Field, Header, LoadState, Row, Screen, ToggleRow, useToast } from '../components/UI';
import { Icon } from '../components/Icon';
import { call, useSession } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { useRoute } from '../lib/guard';
import { tel } from '../lib/emergency';
import { openMapApp } from '../lib/openMapApp';
import { here } from '../shop/driveNow';
import { C, S, T } from '../theme/tokens';
import { clockTime } from '../lib/locale';

const K = 'app.HelpNow.', gap = { marginBottom: S.sm }, HOLD = 3000;
type Who = 'trusted' | 'near' | 'team';
type Run = { id: string; kind: string; until: number; told: number; coming: string[]; team: boolean; place: boolean };
type Mine = { trusted: { id: string; name: string; ok: boolean }[]; asks: { id: string; name: string }[]; nearOk: boolean; who: Record<Who, boolean>; driver: boolean; running: Run | null };
type Told = { id: string; live: boolean; kind: string; name: string; until?: number; at?: number | null; place?: { lat: number; lng: number } | null; exact?: boolean; coming?: boolean; others?: number; map?: { url: string; credit?: string } | null };
export const useHelpOn = () => useConfig(x => (x.cfg.features as any).helpNow === true);
const useMine = create<{ of: string | null; d: Mine | null }>(() => ({ of: null, d: null }));
const me = () => useSession.getState().activeId;
const keep = (d: Mine, of = me()) => { if (of && of === me()) useMine.setState({ of, d }); };
const load = async () => { const of = me(); if (of) keep(await call<Mine>('GET', '/me/help-now'), of); };
const time = (t: number) => clockTime(new Date(t));
/** Help is asked first, also without a place: the place follows when the phone has found it. */
export async function startHelp(kind: 'danger' | 'breakdown') {
  if (kind === 'breakdown') { const at = await here(true); keep(await call<Mine>('POST', '/me/help-now/start', { kind, ...(at ?? {}) })); return; }
  const quick = await Promise.race([here(true), new Promise<null>(r => setTimeout(() => r(null), 4000))]); keep(await call<Mine>('POST', '/me/help-now/start', { kind, ...(quick ?? {}) }));
}

export function HelpNow({ route }: any) { const id: string | undefined = route?.params?.id; return id && route.params.walk ? <WalkNotice id={id} /> : id ? <HelpTold id={id} /> : <HelpMine />; }

/** A notice of Walk me home comes the same way as a call for help. */
function WalkNotice({ id }: { id: string }) { const nav = useNavigation<any>(); return <Screen scroll={!isMine(id, me())}><Header title={$t(K + 'walk', 'Walk me home')} /><WalkPage navigation={nav} route={{ params: { id } }} /></Screen>; }

function HoldBtn({ busy, go }: { busy: boolean; go: () => void }) {
  const [p, setP] = useState(0), t = useRef<any>(null), from = useRef(0); const stop = () => { clearInterval(t.current); t.current = null; setP(0); }; useEffect(() => stop, []);
  const down = () => { if (busy || t.current) return; from.current = Date.now(); t.current = setInterval(() => { const x = (Date.now() - from.current) / HOLD; if (x >= 1) { stop(); go(); } else setP(x); }, 100); };
  return <View style={{ alignItems: 'center', paddingVertical: S.sm }}><Pressable onPressIn={down} onPressOut={stop} accessibilityRole="button" accessibilityLabel={$t(K + 'hold_label', 'Ask for help')} accessibilityHint={$t(K + 'hold', 'Hold for 3 seconds')} accessibilityActions={[{ name: 'activate' }]} onAccessibilityAction={() => { if (!busy) go(); }}
    style={{ width: 128, height: 128, borderRadius: 64, backgroundColor: '#B3122A', alignItems: 'center', justifyContent: 'center', borderWidth: 4 + Math.round(p * 10), borderColor: p ? '#F2B632' : '#B3122A' }}><Icon name="shield" size={50} color="#fff" /></Pressable>
    <Text style={[T.h3, { marginTop: S.sm }]} accessibilityLiveRegion="polite">{busy ? $t(K + 'asking', 'Asking for help…') : p ? $t(K + 'keep', 'Keep holding: {n}').replace('{n}', String(Math.ceil(3 - p * 3))) : $t(K + 'hold', 'Hold for 3 seconds')}</Text></View>;
}

function HelpMine() {
  const on = useHelpOn(), account = useSession(s => s.activeId), m = useMine(), d = m.of === account ? m.d : null; const [err, setErr] = useState<string | null>(null), [busy, setBusy] = useState(false), [name, setName] = useState(''); const { toast, show } = useToast();
  const look = useCallback(() => { load().then(() => setErr(null)).catch(e => setErr(e?.message ?? 'Try again')); }, []); useEffect(() => { if (!on) return; look(); const t = setInterval(() => { if (AppState.currentState === 'active') look(); }, 15_000); return () => clearInterval(t); }, [on, look, account]);
  const act = async (f: () => Promise<any>) => { if (busy) return; setBusy(true); try { const v = await f(); if (v?.who) keep(v); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const dial = () => Linking.openURL(tel('112')).catch(() => show($t(K + 'no_call', "This device can't place a call. Dial 112 from a phone."), 'err'));
  const title = $t(K + 'title', 'Help in danger'), call112 = <View style={{ marginBottom: S.md }}><Btn kind="danger" icon="shield" title={$t(K + 'call112', 'Call 112 myself')} onPress={dial} /><Text style={[T.small, { marginTop: 6 }]}>{$t(K + 'call112_note', 'LoopVib never calls 112 by itself.')}</Text></View>;
  if (!on) return <Screen><Header title={title} />{call112}{toast}</Screen>;
  if (!d) return <Screen><Header title={title} />{call112}<LoadState loading={!err} err={err} onRetry={look} />{toast}</Screen>;
  const r = d.running, WHO: [Who, string][] = [['trusted', $t(K + 'who_trusted', 'My trusted people')], ['near', $t(K + 'who_near', 'Delivery people close by who said yes')], ['team', $t(K + 'who_team', 'Our safety team')]], yes = d.trusted.filter(x => x.ok).length;
  return <Screen><Header title={title} />
    {r ? <Card style={gap}><Text style={T.h2} accessibilityLiveRegion="assertive">{$t(K + 'on', 'Help is asked')}</Text><Text style={T.body}>{r.told ? $t(K + 'told', '{n} people were told.').replace('{n}', String(r.told)) : r.team ? $t(K + 'team_only', 'Only our team was told. In danger, call 112.') : $t(K + 'nobody', 'Nobody is near now. In danger, call 112.')}</Text>
      {r.coming.length ? <Text style={[T.h3, { marginTop: 4 }]}>{$t(K + 'coming', 'Coming: {n}').replace('{n}', r.coming.join(', '))}</Text> : null}<Text style={T.small}>{(r.place ? $t(K + 'place_on', 'They see where you are while LoopVib is open. It ends at {t}.') : $t(K + 'place_off', 'Your place is not shared. It ends at {t}.')).replace('{t}', time(r.until))}</Text>
      <Btn style={{ marginTop: S.sm }} title={$t(K + 'stop', 'I am fine, stop')} disabled={busy} onPress={() => act(async () => { await call('POST', '/me/help-now/stop'); await load(); })} /></Card>
      : <Card style={gap}><HoldBtn busy={busy} go={() => act(() => startHelp('danger'))} />{!yes ? <Text style={[T.small, { textAlign: 'center' }]}>{$t(K + 'no_trusted', 'No trusted person has said yes yet. Add one below.')}</Text> : null}</Card>}
    {call112}
    {d.asks.map(a => <Card key={a.id} style={gap}><Text style={T.h3}>{$t(K + 'ask', '{n} wants you as a trusted person').replace('{n}', a.name)}</Text><Text style={T.small}>{$t(K + 'ask_note', 'You are told when they ask for help, and see where they are while it runs.')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}><Btn small title={$t(K + 'yes', 'Yes')} disabled={busy} onPress={() => act(() => call('POST', `/help-now/asks/${encodeURIComponent(a.id)}`, { yes: true }))} /><Btn small kind="ghost" title={$t(K + 'no', 'No')} disabled={busy} onPress={() => act(() => call('POST', `/help-now/asks/${encodeURIComponent(a.id)}`, { yes: false }))} /></View></Card>)}
    <Card style={gap}><Text style={T.h3}>{$t(K + 'who', 'Who is told')}</Text>{WHO.map(([k, n]) => <ToggleRow key={k} label={n} value={d.who[k]} onChange={v => act(() => call('PUT', '/me/help-now', { who: { [k]: v } }))} />)}</Card>
    <Card style={gap}><TourSpot id="safety.trusted"><Text style={T.h3}>{$t(K + 'trusted', 'My trusted people')}</Text></TourSpot>{d.trusted.map(x => <Row key={x.id} icon="user" title={x.name} sub={x.ok ? $t(K + 'said_yes', 'Said yes') : $t(K + 'waits', 'No answer yet')} right={<Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} disabled={busy} onPress={() => act(() => call('DELETE', `/me/help-now/trusted/${encodeURIComponent(x.id)}`))} />} />)}
      {d.trusted.length < 3 ? <><Field label={$t(K + 'handle', 'Their name on LoopVib, like @asha')} value={name} onChangeText={setName} autoCapitalize="none" maxLength={40} /><Btn small title={$t(K + 'add', 'Ask them')} disabled={busy || name.trim().length < 2} onPress={() => act(async () => { const v = await call('POST', '/me/help-now/trusted', { handle: name.trim() }); setName(''); return v; })} /></> : null}</Card>
    {d.driver ? <Card style={gap}><ToggleRow label={$t(K + 'near_ok', 'Ask me when somebody near me needs help')} value={d.nearOk} onChange={v => act(() => call('PUT', '/me/help-now', { nearOk: v }))} /><Text style={T.small}>{$t(K + 'near_note', 'Only while you are online for jobs. You see the area first, and say yes or no each time.')}</Text>
      {!r ? <Btn small kind="ghost" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t(K + 'breakdown', 'My bike broke down')} disabled={busy} onPress={() => act(() => startHelp('breakdown'))} /> : null}</Card> : null}{toast}</Screen>;
}

function HelpTold({ id }: { id: string }) {
  const url = `/help-now/${encodeURIComponent(id)}`; const [d, setD] = useState<Told | null>(null), [err, setErr] = useState<string | null>(null), [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const look = useCallback(() => { if (AppState.currentState === 'active') call<Told>('GET', url).then(v => { setD(v); setErr(null); }).catch(e => setErr(e?.message ?? 'Try again')); }, [url]); const over = d?.live === false;
  useEffect(() => { setD(null); look(); }, [look]); useEffect(() => { if (over) return; const t = setInterval(look, 10_000); return () => clearInterval(t); }, [look, over]);
  const title = $t(K + 'title', 'Help in danger'); const dial = () => { Linking.openURL(tel('112')).catch(() => show($t(K + 'no_call', "This device can't place a call. Dial 112 from a phone."), 'err')); };
  if (!d) return <Screen><Header title={title} /><LoadState loading={!err} err={err} onRetry={look} />{err ? <Btn kind="danger" icon="shield" title={$t(K + 'call112_them', 'Call 112 for them')} onPress={dial} /> : null}{toast}</Screen>;
  if (!d.live) return <Screen><Header title={title} /><Card><Text style={T.body}>{$t(K + 'over', 'It is over. The place is no longer shared.')}</Text></Card></Screen>;
  const come = async () => { if (busy) return; setBusy(true); try { setD(await call<Told>('POST', `${url}/come`)); } catch (e: any) { show(e.message, 'err'); look(); } finally { setBusy(false); } };
  return <Screen><Header title={d.name} sub={d.kind === 'breakdown' ? $t(K + 'their_bike', 'The bike broke down') : $t(K + 'in_danger', 'Asked for help')} />
    <Card style={gap}>{d.place && d.map && d.exact ? <Map at={d.place} you={null} bg={d.map} letter={d.name.charAt(0).toUpperCase()} tall /> : null}
      <Text style={[T.body, { marginTop: S.sm }]}>{!d.place ? $t(K + 'no_place', 'We do not know where they are.') : d.exact ? $t(K + 'seen', 'They were here at {t}.').replace('{t}', time(d.at ?? Date.now())) : $t(K + 'area', 'About one kilometre around this place. You see the exact place when you say you are coming.')}</Text>
      <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>{!d.coming ? <Btn small title={$t(K + 'come', 'I am coming')} disabled={busy} onPress={come} /> : <Text style={T.h3}>{$t(K + 'you_come', 'They know you are coming')}</Text>}{d.place ? <Btn small kind="ghost" icon="compass" title={$t(K + 'way', 'Show me the way')} onPress={() => openMapApp({ ...d.place!, name: d.name })} /> : null}</View>
      {d.others ? <Text style={[T.small, { marginTop: S.xs }]}>{$t(K + 'others', '{n} more on the way').replace('{n}', String(d.others))}</Text> : null}</Card>
    {d.kind === 'danger' ? <><Btn kind="danger" icon="shield" title={$t(K + 'call112_them', 'Call 112 for them')} onPress={dial} /><Text style={[T.small, { marginTop: 6 }]}>{$t(K + 'safe_first', 'Keep yourself safe first.')}</Text></> : null}{toast}</Screen>;
}

/** While my call for help runs: the newest place goes out, and a bar says so. Mounted once in App.tsx. */
export function HelpHost({ navRef }: { navRef: any }) {
  const on = useHelpOn(), of = useSession(s => s.activeId), m = useMine(), id = m.of === of ? m.d?.running?.id : undefined, top = useSafeAreaInsets().top, page = useRoute(s => s.name);
  useEffect(() => { useMine.setState({ of: null, d: null }); if (on && of) load().catch(() => {}); }, [on, of]);
  useEffect(() => { if (!id) return; let busy = false; const send = async () => { if (busy || AppState.currentState !== 'active') return; busy = true; try { const at = await here(); if (at) { const r = await call<{ live: boolean }>('PUT', '/me/help-now/place', at).catch(() => null); if (r && !r.live) await load().catch(() => {}); } } finally { busy = false; } };
    send(); const t = setInterval(send, 15_000); const a = AppState.addEventListener('change', s => { if (s === 'active') send(); }); return () => { clearInterval(t); a.remove(); }; }, [id]);
  if (!on || !id || page === 'HelpNow') return null;      // that page shows it itself
  return <View pointerEvents="box-none" style={{ position: 'absolute', left: 0, right: 0, top: top + 4, alignItems: 'center' }}><Pressable accessibilityRole="button" onPress={() => { if (navRef?.isReady?.()) navRef.navigate('HelpNow'); }} style={{ backgroundColor: '#B3122A', borderRadius: 22, minHeight: 44, justifyContent: 'center', paddingHorizontal: vsp(16), maxWidth: '94%' }}><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(13) }}>{$t(K + 'bar', 'You asked for help. Tap to see or stop')}</Text></Pressable></View>;
}
