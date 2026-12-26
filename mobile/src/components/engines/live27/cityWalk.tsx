// Walk me home (server walk_home.py; walkHome, OFF; also needs live location and "on my way"). Friends the person chooses, each with their own yes, for this one walk.
// The phone only says how the button stands and where it is; the server keeps the time and tells the friends, so a dead phone is noticed too. We never say that a way is safe.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AppState, Linking, ScrollView, Text, Vibration, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { create } from 'zustand';
import { Map } from '../../../chat/LiveLocation';
import { call, useSession } from '../../../lib/api';
import { t as $t, useConfig, useSwitch } from '../../../lib/config';
import { tel } from '../../../lib/emergency';
import { useRoute } from '../../../lib/guard';
import { due, forPicture, isMine, minsOf, minuteChoices, partOf, pickFriend, stateOf, type Walk, type WalkMine } from '../../../lib/live27/cityReal';
import { openMapApp } from '../../../lib/openMapApp';
import { stayAwake } from '../../../lib/stayAwake';
import { here } from '../../../shop/driveNow';
import { C, S, T, vfs, vsp } from '../../../theme/tokens';
import { ListLoading } from '../../ListStates';
import { LocationPicker, type PickedPlace } from '../../LocationPicker';
import { Btn, Card, Chip, Row, useToast } from '../../UI';
import { LivePhoto } from '../LivePhoto';
import { Failed } from '../LiveReal';
const K = 'app.components.engines.live27.walk.', wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: S.sm } as const;
type St = { of: string | null; d: WalkMine | null; /** when d came: the server's counts run on from here */ at: number; held: boolean; ok: boolean; first: { id: string; metres: number | null; leftMs: number } | null };
const useWalk = create<St>(() => ({ of: null, d: null, at: 0, held: false, ok: true, first: null }));
const me = () => useSession.getState().activeId; let n = 0, tried = 0, busy = 0, changed = false, spot: { lat: number; lng: number; t: number } | null = null, finding = false;
const keep = (d: WalkMine, of: string | null) => { if (of !== me()) return; const w = d.walk, f = useWalk.getState().first; if (w) n = Math.max(n, w.n); useWalk.setState({ of, d, at: Date.now(), ok: true, first: !w ? null : f?.id === w.id ? { ...f, metres: f.metres ?? w.metres ?? null } : { id: w.id, metres: w.metres ?? null, leftMs: w.leftMs } }); };
const keepWalk = (w: Walk | null, of: string | null) => { const d = useWalk.getState().d; if (d) keep({ ...d, walk: w }, of); };
export const loadWalk = async () => { const of = me(); if (of) keep(await call<WalkMine>('GET', '/me/walk-home'), of); };
/** One message to the server. Each has its own number, so a late one can never take back a finger that let go after it. */
async function beat() {
  const of = me(), mineN = ++n, was = changed; changed = false; tried = Date.now(); busy++; const at = spot && Date.now() - spot.t < 60_000 ? { lat: spot.lat, lng: spot.lng } : {};
  try { const r = await call<{ walk: Walk | null }>('PUT', '/me/walk-home', { hold: useWalk.getState().held, n: mineN, ...at }); if (mineN === n || !r.walk) { if (r.walk) keepWalk(r.walk, of); else await loadWalk(); } } catch { if (was && !changed) changed = mineN === n; useWalk.setState({ ok: false }); } finally { busy--; }
}
const hold = (held: boolean) => { if (useWalk.getState().held === held) return; useWalk.setState({ held }); changed = true; void beat(); };
const find = async () => { if (finding) return; finding = true; try { const p = await here(); if (p) spot = { lat: p.lat, lng: p.lng, t: Date.now() }; } finally { finding = false; } };
const dial = (show: (m: string, k?: any) => void) => () => { Linking.openURL(tel('112')).catch(() => show($t('app.HelpNow.no_call', "This device can't place a call. Dial 112 from a phone."), 'err')); };

/** While a walk runs, on every page: the phone speaks to the server, and a bar leads back. Mounted once in App.tsx. */
export function WalkHost({ navRef }: { navRef: any }) {
  const on = useSwitch('walkHome'), of = useSession(s => s.activeId), s = useWalk(), w = s.of === of ? s.d?.walk : null, id = w?.id, top = useSafeAreaInsets().top, page = useRoute(x => x.name);
  useEffect(() => { useWalk.setState({ of: null, d: null, held: false, ok: true, first: null }); n = 0; changed = false; spot = null; if (on && of) loadWalk().catch(() => {}); }, [on, of]);
  useEffect(() => {
    if (!id) return; void find(); let k = 0;
    const t = setInterval(() => { if (AppState.currentState !== 'active') return; if (++k % 15 === 0) void find(); if (due({ now: Date.now(), tried, ok: useWalk.getState().ok, changed, busy: busy > 0 })) void beat(); }, 1000);
    const a = AppState.addEventListener('change', st => { if (st === 'active') loadWalk().catch(() => {}); else hold(false); });      // another app, a call or the lock: the finger is not on our button any more
    return () => { clearInterval(t); a.remove(); };
  }, [id]);
  const asking = w?.askMs != null; useEffect(() => { if (asking) Vibration.vibrate([0, 500, 300, 500, 300, 500]); }, [asking]);
  if (!on || !id || page === 'Engines' || page === 'HelpNow') return null;
  return <View pointerEvents="box-none" style={{ position: 'absolute', left: 0, right: 0, top: top + 4, alignItems: 'center' }}><Text accessibilityRole="button" onPress={() => { if (navRef?.isReady?.()) navRef.navigate('Engines', { kind: 'walkHome' }); }} style={{ color: '#fff', fontWeight: '700', fontSize: vfs(13), backgroundColor: asking || w?.told ? '#B3122A' : '#1F5FD6', borderRadius: 22, minHeight: 44, lineHeight: 20, paddingHorizontal: vsp(16), paddingVertical: 12, maxWidth: '94%', overflow: 'hidden' }}>{asking ? $t(K + 'bar_ask', 'Are you all right? Tap to answer') : $t(K + 'bar', 'Walk me home is running. Tap to go back')}</Text></View>;
}

/** The big button. It is ours until the finger lifts: no list and no swipe takes it over. */
function HoldButton({ held, off }: { held: boolean; off: boolean }) {
  return <View accessible accessibilityRole="button" accessibilityState={{ selected: held }} accessibilityLabel={$t(K + 'hold_label', 'Hold while you walk')} accessibilityHint={$t(K + 'hold_hint', 'If you can not hold it, use the button I am fine. We ask you again and again.')} accessibilityActions={[{ name: 'activate' }]} onAccessibilityAction={() => { void fine(); }}
    onStartShouldSetResponder={() => true} onResponderTerminationRequest={() => false} onResponderGrant={() => hold(true)} onResponderRelease={() => hold(false)} onResponderTerminate={() => hold(false)}
    style={{ width: 116, height: 116, borderRadius: 58, alignItems: 'center', justifyContent: 'center', backgroundColor: held ? '#1F86E8' : off ? '#B3122A' : '#35507A', borderWidth: held ? 8 : 4, borderColor: held ? '#BFE0FF' : '#fff' }}><Text selectable={false} style={{ color: '#fff', fontWeight: '800', fontSize: vfs(16), textAlign: 'center' }}>{held ? $t(K + 'holding', 'Holding') : $t(K + 'hold', 'Hold')}</Text></View>;
}
async function fine() { const of = me(), r = await call<{ walk: Walk | null }>('POST', '/me/walk-home/fine'); keepWalk(r.walk, of); }

export function WalkPage({ navigation, route }: any) { const id: string | undefined = route?.params?.id, mine = isMine(id ?? '', useSession(s => s.activeId)); return id && !mine ? <ScrollView contentContainerStyle={{ paddingBottom: 40 }}><WalkTold id={id} /></ScrollView> : <WalkMy navigation={navigation} />; }

function WalkMy({ navigation }: any) {
  const of = useSession(s => s.activeId), s = useWalk(), d = s.of === of ? s.d : null, w = d?.walk ?? null, { toast, show } = useToast(), [err, setErr] = useState(''), [doing, setDoing] = useState(false), [to, setTo] = useState<string[]>([]), [min, setMin] = useState(30), [goal, setGoal] = useState<PickedPlace | null>(null), [pick, setPick] = useState(false), [sure, setSure] = useState<'' | 'home' | 'stop'>(''), ins = useSafeAreaInsets(), help = useSwitch('helpNow'), [, setNow] = useState(0);
  const load = useCallback(() => { setErr(''); loadWalk().catch(e => setErr(e?.message ?? $t(K + 'failed', 'That did not work. Try again.'))); }, []); useEffect(() => { load(); const t = setInterval(() => { if (AppState.currentState === 'active' && !useWalk.getState().d?.walk) loadWalk().catch(() => {}); }, 20_000); return () => clearInterval(t); }, [load]);
  useEffect(() => { if (!w) return; stayAwake(true, 'walk'); const t = setInterval(() => setNow(x => x + 1), 1000); return () => { clearInterval(t); stayAwake(false, 'walk'); hold(false); }; }, [!!w]);   // eslint-disable-line react-hooks/exhaustive-deps   // leaving this page lets go too
  useEffect(() => { if (!sure) return; const t = setTimeout(() => setSure(''), 5000); return () => clearTimeout(t); }, [sure]);
  const act = async (f: () => Promise<any>) => { if (doing) return; setDoing(true); try { await f(); } catch (e: any) { show(e?.message ?? $t(K + 'failed', 'That did not work. Try again.'), 'err'); } finally { setDoing(false); } };
  const call112 = <Btn kind="danger" icon="shield" title={$t(K + 'call112', 'Call 112')} onPress={dial(show)} />;
  if (!d) return <View style={{ gap: S.md }}>{err ? <Failed text={err} again={load} /> : <ListLoading />}{call112}{toast}</View>;
  if (!w) {
    const begin = () => act(async () => { const p = await here(true); if (p) spot = { lat: p.lat, lng: p.lng, t: Date.now() }; const x = goal && goal.lat != null && goal.lng != null ? { goal: { name: goal.place.slice(0, 80), lat: goal.lat, lng: goal.lng } } : {}; n = 0; await call('POST', '/me/walk-home', { to, minutes: min, ...(p ? { lat: p.lat, lng: p.lng } : {}), ...x }); await loadWalk(); });
    return <ScrollView contentContainerStyle={{ gap: S.md, paddingBottom: ins.bottom + 40 }}>
      {d.asks.map(a => <Card key={a.id}><Row icon="pin" title={$t(K + 'asks', '{n} is on the way').replace('{n}', a.name)} sub={a.yes ? $t(K + 'asks_yes', 'You are with them. Tap to see') : $t(K + 'asks_sub', 'They ask you to stay with them. Tap to answer')} onPress={() => navigation.push('Engines', { kind: 'walkHome', id: a.id })} /></Card>)}
      {d.last ? <Card><Text style={T.body} accessibilityLiveRegion="polite">{d.last === 'time' ? $t(K + 'last_time', 'Your last walk ended because the time was over. Your friends were told, and that they should call you.') : $t(K + 'last_closed', 'Your last walk ended because this was switched off. Your friends were told.')}</Text></Card> : null}
      {!d.available ? <Text style={T.small}>{$t(K + 'closed', 'This is not open for you now. It needs your place, and it is for people aged 18 or over.')}</Text> : <>
        <View style={{ alignItems: 'center' }}><LivePhoto bare wide={250} engine="walkHome" navigation={null} real={{ look: true, data: { state: 'before', friends: forPicture(d.people.filter(p => to.includes(p.id)).map(p => ({ ...p, yes: null }))) } }} /></View>
        <Text style={T.body}>{$t(K + 'how', 'Keep your finger on the button while you walk. If it lets go we ask you first. Without an answer in {a} seconds, or when your phone is silent for {l} seconds, your friends are told.').replace('{a}', String(d.askSecs)).replace('{l}', String(d.lostSecs))}</Text>
        <Text style={T.h3}>{$t(K + 'who', 'Who stays with you? Up to {n}').replace('{n}', String(d.most))}</Text>
        {d.people.length ? <View style={wrap}>{d.people.map(p => <Chip key={p.id} icon="user" label={p.name} active={to.includes(p.id)} onPress={() => setTo(pickFriend(to, p.id, d.most))} />)}</View> : <Text style={T.small}>{$t(K + 'nobody', 'None of your friends has this open. Until then, call somebody while you walk.')}</Text>}
        <Text style={T.h3}>{$t(K + 'long', 'How long, at most?')}</Text><View style={wrap}>{minuteChoices(d.longest).map(m => <Chip key={m} label={$t(K + 'min', '{n} min').replace('{n}', String(m))} active={min === m} onPress={() => setMin(m)} />)}</View>
        <Chip icon="pin" label={goal ? $t(K + 'to', 'To {p}').replace('{p}', goal.place) : $t(K + 'to_add', 'Name the place you go to')} active={!!goal} onPress={() => (goal ? setGoal(null) : setPick(true))} />{pick ? <LocationPicker visible onClose={() => setPick(false)} onPick={p => { setPick(false); if (p) setGoal(p); }} /> : null}
        <Text style={T.small}>{$t(K + 'privacy', 'Each friend says yes or no. Who says yes sees where you are until you end it; then the place is gone. LoopVib can not know whether a way is good, and it never calls 112 by itself.')}</Text>
        <Btn title={doing ? $t(K + 'asking', 'Asking them…') : $t(K + 'start', 'Ask them and start')} disabled={doing || !to.length} onPress={begin} /></>}
      {call112}{help ? <Btn kind="ghost" title={$t('app.HelpNow.title', 'Help in danger')} onPress={() => navigation.navigate('HelpNow')} /> : null}{toast}</ScrollView>;
  }
  const gone = Date.now() - s.at, live: Walk = { ...w, leftMs: Math.max(0, w.leftMs - gone), restMs: Math.max(0, w.restMs - gone), askMs: w.askMs === null ? null : Math.max(0, w.askMs - gone) }, st = stateOf(live, s.held, s.ok && gone < 25_000), with_ = w.friends.filter(f => f.yes).length;
  const end = (home: boolean) => act(async () => { const k = home ? 'home' : 'stop'; if (sure !== k) return setSure(k); await call('POST', '/me/walk-home/stop', { home }); setSure(''); await loadWalk(); });
  return <View style={{ flex: 1 }}><ScrollView scrollEnabled={!s.held} contentContainerStyle={{ gap: S.sm, paddingBottom: S.md }}>
    <View style={{ alignItems: 'center' }}><LivePhoto bare wide={270} engine="walkHome" navigation={null} real={{ look: true, data: { state: st, left: Math.round((w.askMs ?? w.restMs) / 1000), mins: minsOf(live.leftMs), part: partOf(live, s.first ?? { metres: null, leftMs: w.leftMs }), near: w.there, told: w.heard ?? 0, friends: forPicture(w.friends) } }} /></View>
    <Text style={T.h3} accessibilityLiveRegion="assertive">{st === 'ask' ? $t(K + 's_ask', 'Are you all right? {n} s, then your friends are told.').replace('{n}', String(Math.ceil((live.askMs ?? 0) / 1000))) : st === 'net' ? $t(K + 's_net', 'No connection. Your friends hear from us after about {n} seconds of silence. In danger, call 112.').replace('{n}', String(d.lostSecs))
      : st === 'told' || st === 'lost' ? w.heard ? $t(K + 's_told', '{n} of your friends were told. Hold the button or say you are fine, and they hear that too.').replace('{n}', String(w.heard)) : $t(K + 's_nobody', 'Nobody could be told: no friend is left on this walk. In danger, call 112.') : st === 'hold' ? $t(K + 's_hold', 'Your finger is on the button.') : $t(K + 's_rest', 'Hold the button, or we ask you again.')}</Text>
    {!w.friends.some(f => f.yes !== false) ? <Text style={[T.body, { color: C.danger }]}>{$t(K + 'alone', 'No friend is with you on this walk. Call somebody, or end it and ask others.')}</Text> : !with_ ? <Text style={T.small}>{$t(K + 'no_yes', 'Nobody has said yes yet. They would still be told, but they do not see where you are.')}</Text> : null}
    {w.friends.map(f => <Row key={f.id} icon={f.yes ? 'check' : f.yes === false ? 'close' : 'clock'} title={f.name} sub={f.yes ? $t(K + 'f_yes', 'Is with you and sees where you are') : f.yes === false ? $t(K + 'f_no', 'Can not be with you') : $t(K + 'f_wait', 'No answer yet')} />)}
    <Text style={T.small}>{[$t(K + 'left', '{n} min left').replace('{n}', String(minsOf(live.leftMs))), w.goal ? $t(K + 'to', 'To {p}').replace('{p}', w.goal) : '', w.place ? '' : $t(K + 'no_place', 'Your place is not known, so your friends do not see it')].filter(Boolean).join(' · ')}</Text>
    <View style={wrap}><Btn small kind="ghost" title={$t(K + 'more', '15 min more')} disabled={doing} onPress={() => act(async () => { const r = await call<{ walk: Walk | null }>('POST', '/me/walk-home/more'); keepWalk(r.walk, of); })} /><Btn small kind="ghost" title={sure === 'stop' ? $t(K + 'sure', 'Tap again to end it') : $t(K + 'stop', 'End it')} disabled={doing} onPress={() => end(false)} />{help ? <Btn small kind="ghost" title={$t('app.HelpNow.title', 'Help in danger')} onPress={() => navigation.navigate('HelpNow')} /> : null}</View>
    <Text style={T.small}>{$t(K + 'stay', 'Stay on this page with LoopVib open. Another app, a phone call or a locked screen counts as letting go.')}</Text></ScrollView>
    <View style={{ paddingTop: S.sm, paddingBottom: ins.bottom + S.sm, gap: S.sm, borderTopWidth: 1, borderTopColor: C.line }}><View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><HoldButton held={s.held} off={st === 'ask' || st === 'told'} />
      <View style={{ flex: 1, gap: S.sm }}><Btn small title={$t(K + 'fine', 'I am fine')} disabled={doing} onPress={() => act(fine)} /><Btn small kind="ghost" title={sure === 'home' ? $t(K + 'sure', 'Tap again to end it') : $t(K + 'home', 'I am home')} disabled={doing} onPress={() => end(true)} /><Btn small kind="danger" icon="shield" title={$t(K + 'call112', 'Call 112')} onPress={dial(show)} /></View></View></View>{toast}</View>;
}

type Card_ = { id: string; name: string; userId: string; yes: boolean | null; live: boolean; how?: string; leftMs?: number; told?: 'letgo' | 'lost' | null; toldAt?: number | null; hold?: boolean; asked?: boolean; beatAgo?: number; place?: { lat: number; lng: number } | null; at?: number; goal?: string | null; metres?: number | null; there?: boolean; map?: { url: string; credit?: string } | null; others?: number };
/** A friend's side: yes or no first, then how it stands and where they are. Also opened from the notice (HelpNow with walk). */
export function WalkTold({ id }: { id: string }) {
  const url = `/walk-home/${encodeURIComponent(id)}`, nav = useNavigation<any>(), calls = useConfig(x => (x.cfg.features as any).calls === true), { toast, show } = useToast(), [d, setD] = useState<Card_ | null>(null), [err, setErr] = useState(''), [old, setOld] = useState(false), [doing, setDoing] = useState(false), got = useRef(Date.now());
  const look = useCallback(() => { if (AppState.currentState === 'active') call<Card_>('GET', url).then(v => { got.current = Date.now(); setD(v); setErr(''); setOld(false); }).catch(e => { if (e?.status === 404) { setD(null); setErr($t(K + 'not_yours', 'This walk is not open for you any more.')); } else { setErr(e?.message ?? $t(K + 'failed', 'That did not work. Try again.')); setOld(true); } }); }, [url]); const over = d?.live === false;
  useEffect(() => { look(); if (over) return; const t = setInterval(look, 7000), a = AppState.addEventListener('change', s => { if (s === 'active') look(); }); return () => { clearInterval(t); a.remove(); }; }, [look, over]);
  if (!d) return err ? <Failed text={err} again={look} /> : <ListLoading />; const first = d.name.split(' ')[0];
  if (!d.live) return <View style={{ gap: S.md }}><Card><Text style={T.h3}>{d.how === 'home' ? $t(K + 'o_home', '{n} says: I am home').replace('{n}', first) : d.how === 'stop' ? $t(K + 'o_stop', '{n} ended the walk').replace('{n}', first) : d.how === 'closed' ? $t(K + 'o_closed', 'It was switched off') : $t(K + 'o_time', 'The time is over')}</Text>
    <Text style={T.body}>{d.how === 'home' || d.how === 'stop' ? $t(K + 'o_ended', 'They ended it on their phone. The place is no longer shown.') : $t(K + 'o_unknown', '{n} did not say that they are home, and we do not know. Call them.').replace('{n}', first)}</Text></Card>{calls ? <Btn title={$t(K + 'call_them', 'Call {n}').replace('{n}', first)} onPress={() => nav.navigate('Call', { peer: { id: d.userId, name: d.name }, media: 'audio' })} /> : null}{toast}</View>;
  const say = (yes: boolean) => { if (doing) return; setDoing(true); call<Card_>('POST', `${url}/answer`, { yes }).then(v => { got.current = Date.now(); setD(v); }).catch(e => show(e?.message ?? $t(K + 'failed', 'That did not work. Try again.'), 'err')).finally(() => setDoing(false)); }, quiet = Math.round(((d.beatAgo ?? 0) + Date.now() - got.current) / 1000);
  return <View style={{ gap: S.md }}>
    {d.told ? <Card style={{ borderWidth: 2, borderColor: C.danger }}><Text style={T.h3} accessibilityLiveRegion="assertive">{d.told === 'letgo' ? $t(K + 't_letgo', '{n} let go of the button and did not answer').replace('{n}', first) : $t(K + 't_lost', "{n}'s phone is silent").replace('{n}', first)}</Text><Text style={T.body}>{d.told === 'letgo' ? $t(K + 't_letgo_sub', 'We do not know why. Call them now.') : $t(K + 't_lost_sub', 'It may have no net or no battery. We do not know more. Call them now.')}</Text></Card> : null}
    {d.yes !== true ? <Card><Text style={T.h3}>{$t(K + 'please', '{n} is on the way and asks you to stay with them').replace('{n}', first)}</Text><Text style={T.body}>{$t(K + 'please_sub', 'With a yes you see where they are until it ends, and you hear from us when they let go or their phone is silent. Say yes only if you can look at your phone.')}</Text>
      <View style={[wrap, { marginTop: S.sm }]}><Btn title={$t(K + 'yes', 'Yes, I am with you')} disabled={doing} onPress={() => say(true)} />{d.yes === false ? <Text style={T.small}>{$t(K + 'said_no', 'You said that you can not.')}</Text> : <Btn kind="ghost" title={$t(K + 'no', 'I can not')} disabled={doing} onPress={() => say(false)} />}</View></Card>
      : <Card style={{ gap: S.sm }}>{d.place && d.map ? <Map at={d.place} you={null} bg={d.map} letter={first.charAt(0).toUpperCase()} tall /> : null}
        <Text style={T.h3}>{old ? $t(K + 'v_old', 'You have no connection. This is what we knew before.') : quiet > 25 ? $t(K + 'v_quiet', 'We heard nothing from their phone for {n} s').replace('{n}', String(quiet)) : d.asked ? $t(K + 'v_ask', 'We are asking {n} now').replace('{n}', first) : d.hold ? $t(K + 'v_hold', '{n} holds the button').replace('{n}', first) : $t(K + 'v_free', '{n} does not hold the button now').replace('{n}', first)}</Text>
        <Text style={T.small}>{[d.place ? $t(K + 'v_place', 'Place from {n} s ago').replace('{n}', String(Math.max(0, Math.round((Date.now() - (d.at ?? Date.now())) / 1000)))) : $t(K + 'v_noplace', 'We do not know where they are'), d.goal ? $t(K + 'to', 'To {p}').replace('{p}', d.goal) : '', d.metres != null ? $t(K + 'v_metres', '{n} m to go, straight').replace('{n}', String(Math.round(d.metres))) : '', $t(K + 'left', '{n} min left').replace('{n}', String(minsOf(d.leftMs ?? 0))), d.others ? $t(K + 'v_others', '{n} more with them').replace('{n}', String(d.others)) : ''].filter(Boolean).join(' · ')}</Text>
        {d.place ? <Btn small kind="ghost" icon="compass" title={$t('app.HelpNow.way', 'Show me the way')} onPress={() => openMapApp({ ...d.place!, name: d.name })} /> : null}</Card>}
    {calls ? <Btn title={$t(K + 'call_them', 'Call {n}').replace('{n}', first)} onPress={() => nav.navigate('Call', { peer: { id: d.userId, name: d.name }, media: 'audio' })} /> : null}
    <Btn kind="danger" icon="shield" title={$t('app.HelpNow.call112_them', 'Call 112 for them')} onPress={dial(show)} />{d.yes ? <Btn small kind="ghost" title={$t(K + 'leave', 'I can not be with them any more')} disabled={doing} onPress={() => say(false)} /> : null}{toast}</View>;
}
