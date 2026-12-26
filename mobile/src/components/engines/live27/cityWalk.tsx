// Walk me home (server walk_home.py; walkHome, OFF; also needs live location and "on my way"). Friends the person chooses, each with their own yes, for this one walk.
// The phone only says how the button stands and where it is; the server keeps the time and writes to the friends, so a dead phone is noticed too. We never say that a way is without danger.
// A walk that began with the lock of the app ends only with it. The second PIN looks the same here; the server then tells the friends that help is needed. Said without a net it is kept on the phone,
// also when the app is closed, and goes out first of all until the server has confirmed it.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AccessibilityInfo, AppState, Linking, Platform, Pressable, ScrollView, Text, Vibration, View } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import * as Notifications from 'expo-notifications';
import * as SecureStore from 'expo-secure-store';
import * as LocalAuthentication from 'expo-local-authentication';
import { useIsFocused, useNavigation } from '@react-navigation/native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { create } from 'zustand';
import { Map } from '../../../chat/LiveLocation';
import { PinPad } from '../../../chat/vault';
import { call, postAs, useSession } from '../../../lib/api';
import { useAppLock } from '../../../lib/appLock';
import { check, ensure, opened, useAppPin } from '../../../lib/appPin';
import { t as $t, useConfig, useSwitch } from '../../../lib/config';
import { tel } from '../../../lib/emergency';
import { ageOf, asksLock, asSaid, due, forPicture, isMine, laterOf, laterWait, minsOf, minuteChoices, partOf, pickFriend, PLACE_MS, reached, remembered, sayAt, stateOf, withAge, type Later, type Walk, type WalkMine } from '../../../lib/live27/cityReal';
import { allowPush } from '../../../lib/push';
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
type St = { of: string | null; d: WalkMine | null; /** when d came: the server's counts run on from here */ at: number; held: boolean; ok: boolean; /** the page of my walk is on the screen */ here: boolean; /** a walk this phone remembers while the server can't be asked */ kept: string | null; first: { id: string; metres: number | null; leftMs: number } | null };
const NEW = { d: null, held: false, ok: true, kept: null, first: null };
const useWalk = create<St>(() => ({ of: null, at: 0, here: false, ...NEW }));
const me = () => useSession.getState().activeId, KEEP = (id: string) => `vl.walk.${id}`; let n = 0, tried = 0, busy = 0, changed = false, spot: { lat: number; lng: number; t: number } | null = null, finding = false;
type By = 'own' | 'second' | null;
/** Said with the second PIN and not confirmed yet: it looks done here, and goes out as soon as it can, also after a restart. It is read before anything of a walk is shown. */
const LATER = 'vl.walk.later'; let later: Later | null = null, laterRead = Platform.OS === 'web', reading: Promise<void> | null = null, sending = false, nextTry = 0;
const readLater = (): Promise<void> => (laterRead ? Promise.resolve() : (reading ??= SecureStore.getItemAsync(LATER).then(t => { later ??= laterOf(t); laterRead = true; }).finally(() => { reading = null; })));
readLater().then(() => askLater()).catch(() => {});      // at the start of the app
const aloud = (m: string) => { try { AccessibilityInfo.announceForAccessibility(m); } catch { /* the words stand on the page too */ } };
const keep = (d: WalkMine, of: string | null) => {
  if (of !== me()) return; if (later && later.of === of) d = asSaid(d, later); const w = d.walk, f = useWalk.getState().first; if (w) n = Math.max(n, w.n);
  if (of) (w?.mine ? AsyncStorage.setItem(KEEP(of), JSON.stringify({ id: w.id, until: Date.now() + w.leftMs })) : AsyncStorage.removeItem(KEEP(of))).catch(() => {});
  useWalk.setState({ of, d, at: Date.now(), ok: true, kept: null, first: !w ? null : f?.id === w.id ? { ...f, metres: f.metres ?? w.metres ?? null } : { id: w.id, metres: w.metres ?? null, leftMs: w.leftMs } });
};
const keepWalk = (w: Walk | null, of: string | null) => { const d = useWalk.getState().d; if (d) keep({ ...d, walk: w }, of); };
export const loadWalk = async () => { const of = me(); await readLater(); if (of) keep(await call<WalkMine>('GET', '/me/walk-home'), of); };
/** One message to the server. Each has its own number, so a late one can never take back a finger that let go after it. */
async function beat() {
  const of = me(), mineN = ++n, was = changed; changed = false; tried = Date.now(); busy++; const at = withAge(spot, Date.now());
  try { const r = await call<{ walk: Walk | null }>('PUT', '/me/walk-home', { hold: useWalk.getState().held, n: mineN, ...at }); if (mineN === n || !r.walk) { if (r.walk) keepWalk(r.walk, of); else await loadWalk(); } } catch { if (was && !changed) changed = mineN === n; useWalk.setState({ ok: false }); } finally { busy--; }
}
const hold = (held: boolean) => { if (useWalk.getState().held === held) return; useWalk.setState({ held }); changed = true; void beat(); };
/** With the time the phone found it, not the time we asked. */
const spotOf = (p: { lat: number; lng: number }) => ({ lat: p.lat, lng: p.lng, t: (p as any).fixAt ?? Date.now() });
const find = async () => { if (finding) return; finding = true; try { const p = await here(); if (p) spot = spotOf(p); } finally { finding = false; } };
const dial = (show: (m: string, k?: any) => void) => () => { Linking.openURL(tel('112')).catch(() => show($t('app.HelpNow.no_call', "This device can't place a call. Dial 112 from a phone."), 'err')); };
/** For whichever account said it, also when another one is open now. Only the server's yes ends it. */
async function askLater() {
  const l = later; if (!l || sending) return; sending = true;
  try { const wait = laterWait(await postAs(l.of, l.path, l.body)); nextTry = Date.now() + (wait ?? 0); if (wait === null && later === l) { later = null; await SecureStore.deleteItemAsync(LATER).catch(() => {}); void loadWalk().catch(() => {}); } } catch { nextTry = Date.now() + 5000; } finally { sending = false; }
}
/** Kept first, sent then: a phone that is switched off in between loses nothing. */
const sayLater = async (l: Later) => { later = l; await SecureStore.setItemAsync(LATER, JSON.stringify(l)).catch(() => {}); const d = useWalk.getState().d; if (d) keep(d, l.of); await Promise.race([askLater(), new Promise(r => setTimeout(r, 6000))]); };
/** Has this phone a lock of the app? */
const hasLock = async () => { if (Platform.OS === 'web') return false; await ensure().catch(() => {}); return !!useAppPin.getState().pins || useAppLock.getState().on; };

/** While a walk runs, on every page: the phone speaks to the server, and a bar leads back. Mounted once in App.tsx. A walk that runs goes on when the switch goes off. */
export function WalkHost({ navRef }: { navRef: any }) {
  const on = useSwitch('walkHome'), of = useSession(s => s.activeId), s = useWalk(), w = s.of === of ? s.d?.walk : null, id = w?.id, mine = !!w?.mine, kept = s.of === of ? s.kept : null, top = useSafeAreaInsets().top, said = useRef<number | null>(null), [, setNow] = useState(0);
  useEffect(() => { useWalk.setState({ of, ...NEW }); n = 0; changed = false; spot = null; if (!of) return; let live = true;
    readLater().then(() => AsyncStorage.getItem(KEEP(of)).catch(() => null)).then(raw => { if (!live) return; const r = remembered(raw, Date.now()), k = later && later.id === r && later.path.endsWith('/stop') ? null : r; if (k && !useWalk.getState().d) useWalk.setState({ kept: k }); if (k) loadWalk().catch(() => {}); }).catch(() => {}); return () => { live = false; }; }, [of]);
  useEffect(() => { if (on && of && !useWalk.getState().d) loadWalk().catch(() => {}); }, [on, of]);
  useEffect(() => { const t = setInterval(() => { if (AppState.currentState !== 'active') return; if (!laterRead) { loadWalk().catch(() => {}); return; } if (later && Date.now() >= nextTry) void askLater(); if (useWalk.getState().kept && !useWalk.getState().d?.walk) loadWalk().catch(() => {}); }, 5000); return () => clearInterval(t); }, []);      // the net was bad when the app opened: again and again
  useEffect(() => {
    if (!id || !mine) return; void find(); let k = 0;
    const t = setInterval(() => { if (AppState.currentState !== 'active') return; if (++k % 15 === 0) void find(); if (due({ now: Date.now(), tried, ok: useWalk.getState().ok, changed, busy: busy > 0 })) void beat(); }, 1000);
    const a = AppState.addEventListener('change', st => { if (st === 'active') loadWalk().catch(() => {}); else hold(false); });      // another app, a call or the lock: the finger is not on our button any more
    return () => { clearInterval(t); a.remove(); };
  }, [id, mine]);
  const asking = mine && w?.askMs != null;
  useEffect(() => { if (asking) Vibration.vibrate([0, 500, 300, 500, 300, 500]); said.current = null; if (!asking) return;
    const look = () => { const st = useWalk.getState(), a = st.d?.walk?.askMs; if (a == null) return; const left = Math.ceil((a - (Date.now() - st.at)) / 1000); if (sayAt(said.current, left)) aloud($t(K + 's_ask2', 'Are you all right? {n} seconds, then we write to your friends.').replace('{n}', String(Math.max(0, left)))); said.current = left; setNow(x => x + 1); };
    look(); const t = setInterval(look, 1000); return () => clearInterval(t); }, [asking]);
  if (!(id || kept) || s.here) return null;      // only the page of the walk itself needs no bar
  const left = asking ? Math.max(0, Math.ceil(((w!.askMs ?? 0) - (Date.now() - s.at)) / 1000)) : 0, bad = asking || !!w?.told || (!!w && !w.clock) || !w;
  return <View pointerEvents="box-none" style={{ position: 'absolute', left: 0, right: 0, top: top + 4, alignItems: 'center', zIndex: 60, elevation: 60 }}><Pressable accessibilityRole="button" onPress={() => { if (navRef?.isReady?.()) navRef.navigate('HelpNow', { id: id ?? kept, walk: true }); }} style={{ backgroundColor: bad ? '#B3122A' : '#1F5FD6', borderRadius: 22, minHeight: 44, justifyContent: 'center', paddingHorizontal: vsp(16), maxWidth: '94%' }}><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(asking ? 16 : 13) }}>
    {!w ? $t(K + 'bar_net', 'Walk me home: we can not reach the server and go on trying. In danger, call 112') : !mine ? $t(K + 'bar_other', 'Walk me home runs on your other phone') : asking ? $t(K + 'bar_ask2', 'Are you all right? {n} s. Tap to answer').replace('{n}', String(left)) : !w.clock ? $t(K + 'bar_down', 'We can not reach your friends for you now. Call 112 or a friend') : $t(K + 'bar', 'Walk me home is running. Tap to go back')}</Text></Pressable></View>;
}

/** The big button. It is ours until the finger lifts: no list and no swipe takes it over. fine: for whoever uses a screen reader; it says also when it did not work. */
function HoldButton({ held, off, fine }: { held: boolean; off: boolean; fine: () => void }) {
  return <View accessible accessibilityRole="button" accessibilityState={{ selected: held }} accessibilityLabel={$t(K + 'hold_label2', 'I am fine')} accessibilityHint={$t(K + 'hold_hint', 'If you can not hold it, use the button I am fine. We ask you again and again.')} accessibilityActions={[{ name: 'activate' }]} onAccessibilityAction={fine}
    onStartShouldSetResponder={() => true} onResponderTerminationRequest={() => false} onResponderGrant={() => hold(true)} onResponderRelease={() => hold(false)} onResponderTerminate={() => hold(false)}
    style={{ width: 116, height: 116, borderRadius: 58, alignItems: 'center', justifyContent: 'center', backgroundColor: held ? '#1F86E8' : off ? '#B3122A' : '#35507A', borderWidth: held ? 8 : 4, borderColor: held ? '#BFE0FF' : '#fff' }}><Text selectable={false} style={{ color: '#fff', fontWeight: '800', fontSize: vfs(16), textAlign: 'center' }}>{held ? $t(K + 'holding', 'Holding') : $t(K + 'hold', 'Hold')}</Text></View>;
}

/** The PIN of the app, over the page. Whichever of the two it is, the page behaves the same. */
function PinAsk({ done, call112 }: { done: (by: By) => void; call112: React.ReactNode }) {
  const [msg, setMsg] = useState(''), [wait, setWait] = useState(false), ins = useSafeAreaInsets();
  const typed = async (pin: string) => { if (wait) return; setWait(true); try { const r = await check(pin); if ('error' in r) { setMsg(r.error); aloud(r.error); } else done(r.as); } catch { setMsg($t(K + 'failed', 'That did not work. Try again.')); } finally { setWait(false); } };
  return <ScrollView keyboardShouldPersistTaps="handled" accessibilityViewIsModal style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, backgroundColor: C.bg, zIndex: 50, elevation: 50 }} contentContainerStyle={{ gap: S.md, paddingTop: S.md, paddingBottom: ins.bottom + S.md }}>
    <PinPad title={$t(K + 'pin', 'Your PIN of LoopVib')} sub={$t(K + 'pin_sub2', 'Only you can say this')} onDone={typed} /><Text style={[T.small, { textAlign: 'center', minHeight: 20 }]} accessibilityLiveRegion="polite">{msg}</Text><Btn kind="ghost" title={$t(K + 'pin_back', 'Back')} onPress={() => done(null)} />{call112}</ScrollView>;
}

export function WalkPage({ navigation, route }: any) { const id: string | undefined = route?.params?.id, mine = isMine(id ?? '', useSession(s => s.activeId)); return id && !mine ? <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ paddingBottom: 40 }}><WalkTold id={id} /></ScrollView> : <WalkMy navigation={navigation} />; }

function WalkMy({ navigation }: any) {
  const of = useSession(s => s.activeId), s = useWalk(), d = s.of === of ? s.d : null, w = d?.walk ?? null, { toast, show } = useToast(), [err, setErr] = useState(''), [doing, setDoing] = useState(false), [to, setTo] = useState<string[]>([]), [min, setMin] = useState(30), [goal, setGoal] = useState<PickedPlace | null>(null), [pick, setPick] = useState(false), [sure, setSure] = useState(''), ins = useSafeAreaInsets(), help = useSwitch('helpNow'), [, setNow] = useState(0);
  const [pinAsk, setPinAsk] = useState<((by: By) => void) | null>(null), [locks, setLocks] = useState(false), focus = useIsFocused(); useEffect(() => { hasLock().then(setLocks); }, []); useEffect(() => { useWalk.setState({ here: focus }); return () => useWalk.setState({ here: false }); }, [focus]);
  const load = useCallback(() => { setErr(''); loadWalk().catch(e => setErr(e?.message ?? $t(K + 'failed', 'That did not work. Try again.'))); }, []); useEffect(() => { load(); const t = setInterval(() => { if (AppState.currentState === 'active' && !(useWalk.getState().d?.walk?.mine)) loadWalk().then(() => setErr(''), () => {}); }, 10_000); return () => clearInterval(t); }, [load]);
  const mineId = w?.mine ? w.id : ''; useEffect(() => { if (!mineId) return; stayAwake(true, 'walk'); const t = setInterval(() => setNow(x => x + 1), 1000); return () => { clearInterval(t); stayAwake(false, 'walk'); hold(false); }; }, [mineId]);   // leaving this page lets go too
  useEffect(() => { if (!sure) return; const t = setTimeout(() => setSure(''), 5000); return () => clearTimeout(t); }, [sure]);
  const act = async (f: () => Promise<any>) => { if (doing) return; setDoing(true); try { await f(); } catch (e: any) { const m = e?.message ?? $t(K + 'failed', 'That did not work. Try again.'); show(m, 'err'); aloud(m); } finally { setDoing(false); } };
  const call112 = <Btn kind="danger" icon="shield" title={$t(K + 'call112', 'Call 112')} onPress={dial(show)} />;
  if (!d) return <View style={{ gap: S.md }}>{s.kept ? <Text style={T.body} accessibilityLiveRegion="polite">{$t(K + 'kept', 'Your walk may still be running. We can not reach the server now and go on trying. When your phone is silent, we write to your friends.')}</Text> : null}{err ? <Failed text={err} again={load} /> : <ListLoading />}{call112}{toast}</View>;
  /** Which lock opened? null: none, or they went back. */
  const unlock = async (): Promise<By> => {
    await ensure().catch(() => {}); if (useAppPin.getState().pins) return new Promise<By>(ok => setPinAsk(() => (by: By) => { setPinAsk(null); ok(by); }));
    if (useAppLock.getState().on) return (await LocalAuthentication.authenticateAsync({ promptMessage: $t(K + 'unlock', 'Unlock LoopVib') })).success ? 'own' : null;
    throw new Error($t(K + 'no_lock2', 'This walk began with the app lock, and it is off now. Turn it on again under Security, then come back here.'));
  };
  const said = async (path: string, more: any) => {
    const ask = async (locked: boolean): Promise<boolean> => {
      const by = locked ? await unlock() : null; if (locked && !by) return false; const body = { ...more, ...(by ? { by } : {}), ...(w ? { id: w.id } : {}) };
      if (by === 'second' && of && w) { await sayLater({ of, id: w.id, path, body }); await opened(by); return true; }
      try { const r = await call<{ walk: Walk | null }>('POST', path, body, 12_000); keepWalk(r.walk, of); }
      catch (e: any) { if (e?.status === 403 && !locked) return ask(true); throw e; }
      if (by) await opened(by); return true;
    };
    return ask(asksLock(w, path.endsWith('/stop')));
  };
  const fine = () => act(async () => { if (await said('/me/walk-home/fine', {})) aloud($t(K + 'fine_done', 'Noted. We ask you again in {n} seconds, or hold the button.').replace('{n}', String(d.restSecs))); });
  if (!w) { const ask = locks ? Math.max(d.askSecs, d.lockSecs) : d.askSecs;
    const begin = () => act(async () => { const p = await here(true); if (p) spot = spotOf(p); const x = goal && goal.lat != null && goal.lng != null ? { goal: { name: goal.place.slice(0, 80), lat: goal.lat, lng: goal.lng } } : {}; n = 0; await call('POST', '/me/walk-home', { to, minutes: min, lock: await hasLock(), ...(p ? withAge(spot, Date.now()) : {}), ...x }); await loadWalk(); });
    return <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ gap: S.md, paddingBottom: ins.bottom + 40 }}>
      {d.asks.map(a => <Card key={a.id}><Row icon="pin" title={$t(K + 'asks', '{n} is on the way').replace('{n}', a.name)} sub={a.yes ? $t(K + 'asks_yes', 'You are with them. Tap to see') : $t(K + 'asks_sub', 'They ask you to stay with them. Tap to answer')} onPress={() => navigation.push('HelpNow', { id: a.id, walk: true })} /></Card>)}
      {d.last ? <Card><Text style={T.body} accessibilityLiveRegion="polite">{d.last === 'time' ? $t(K + 'last_time2', 'Your last walk ended because the time was over. We wrote to your friends that they should call you.') : $t(K + 'last_closed2', 'LoopVib ended your last walk. We wrote to your friends that they should call you.')}</Text></Card> : null}
      {!d.available ? <Text style={T.small}>{$t(K + 'closed', 'This is not open for you now. It needs your place, and it is for people aged 18 or over.')}</Text> : <>
        <View style={{ alignItems: 'center' }}><LivePhoto bare wide={250} engine="walkHome" navigation={null} real={{ look: true, data: { state: 'before', secs: ask, friends: forPicture(d.people.filter(p => to.includes(p.id)).map(p => ({ ...p, yes: null }))) } }} /></View>
        <Text style={T.body}>{$t(K + 'how2', 'Keep your finger on the button while you walk. If it lets go we ask you first. Without an answer in {a} seconds, or when your phone is silent for {l} seconds, we write to your friends.').replace('{a}', String(ask)).replace('{l}', String(d.lostSecs))}</Text>
        <Text style={T.small}>{locks ? $t(K + 'lock_on2', 'To end the walk, and to say that you are fine when we ask, you open the lock of LoopVib. Somebody who only holds your phone can not do it.') : $t(K + 'lock_off', 'Without the app lock (Security), somebody who holds your phone could end an alarm. Your friends always read that there was one.')}</Text>
        <Text style={T.small}>{$t(K + 'over_how', 'When the time is over and you did not say that you are home, that is an alarm too: we write to your friends, and who said yes sees your last place for an hour more.')}</Text>
        <Text style={T.h3}>{$t(K + 'who', 'Who stays with you? Up to {n}').replace('{n}', String(d.most))}</Text>
        {d.people.length ? <View style={wrap}>{d.people.map(p => <Chip key={p.id} icon="user" label={p.name} active={to.includes(p.id)} onPress={() => setTo(pickFriend(to, p.id, d.most))} />)}</View> : <Text style={T.small}>{$t(K + 'nobody', 'None of your friends has this open. Until then, call somebody while you walk.')}</Text>}
        <Text style={T.h3}>{$t(K + 'long', 'How long, at most?')}</Text><View style={wrap}>{minuteChoices(d.longest).map(m => <Chip key={m} label={$t(K + 'min', '{n} min').replace('{n}', String(m))} active={min === m} onPress={() => setMin(m)} />)}</View>
        <Chip icon="pin" label={goal ? $t(K + 'to', 'To {p}').replace('{p}', goal.place) : $t(K + 'to_add', 'Name the place you go to')} active={!!goal} onPress={() => (goal ? setGoal(null) : setPick(true))} />{pick ? <LocationPicker exact visible onClose={() => setPick(false)} onPick={p => { setPick(false); if (p) setGoal(p); }} /> : null}
        <Text style={T.small}>{$t(K + 'privacy3', 'Each friend says yes or no. Who says yes sees where you are until you end it or the time is over, and after an alarm for at least an hour; then the place is gone. Friends without an answer get an ordinary message only. LoopVib can not know whether a way is good, and it never calls 112 by itself.')}</Text>
        {!d.clock ? <Text style={[T.body, { color: C.danger }]} accessibilityLiveRegion="polite">{$t(K + 'no_clock', 'Our clock stands still now. We could not notice a silent phone, so no walk can start. Call a friend and stay on the line.')}</Text> : null}
        <Btn title={doing ? $t(K + 'asking', 'Asking them…') : $t(K + 'start', 'Ask them and start')} disabled={doing || !to.length || !d.clock} onPress={begin} /></>}
      {call112}{help ? <Btn kind="ghost" title={$t('app.HelpNow.title', 'Help in danger')} onPress={() => navigation.push('HelpNow')} /> : null}{toast}</ScrollView>;
  }
  const gone = Date.now() - s.at;
  if (!w.mine) return <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ gap: S.md, paddingBottom: ins.bottom + 40 }}><Card><Text style={T.h3}>{$t(K + 'other', 'This walk runs on your other phone')}</Text><Text style={T.body}>{w.told ? $t(K + 'other_told', 'An alarm was raised on it. Your friends see that.') : $t(K + 'other_sub', 'This phone only shows it. If the other one is gone or empty, take the walk over here.')}</Text><Text style={T.small}>{$t(K + 'left', '{n} min left').replace('{n}', String(minsOf(Math.max(0, w.leftMs - gone))))}</Text></Card>
    <Btn title={sure === 'take' ? $t(K + 'take_sure', 'Tap again: from now on this phone counts') : $t(K + 'take', 'Go on with this phone')} disabled={doing} onPress={() => act(async () => { if (sure !== 'take') return setSure('take'); setSure(''); n = 0; const r = await call<{ walk: Walk | null }>('POST', '/me/walk-home/take', { lock: await hasLock() }); keepWalk(r.walk, of); })} />{call112}{toast}</ScrollView>;
  const live: Walk = { ...w, leftMs: Math.max(0, w.leftMs - gone), restMs: Math.max(0, w.restMs - gone), askMs: w.askMs === null ? null : Math.max(0, w.askMs - gone) }, st = stateOf(live, s.held, s.ok && gone < 25_000), with_ = w.friends.filter(f => f.yes).length, h = w.heard, got = reached(h);
  const end = (home: boolean) => act(async () => { const k = home ? 'home' : 'stop'; if (sure !== k) return setSure(k); setSure(''); await said('/me/walk-home/stop', { home }); });
  return <View style={{ flex: 1 }}><ScrollView keyboardShouldPersistTaps="handled" scrollEnabled={!s.held} contentContainerStyle={{ gap: S.sm, paddingBottom: S.md }}>
    <View style={{ alignItems: 'center' }}><LivePhoto bare wide={270} engine="walkHome" navigation={null} real={{ look: true, data: { state: st, secs: w.secs, left: Math.round((w.askMs ?? w.restMs) / 1000), mins: minsOf(live.leftMs), part: partOf(live, s.first ?? { metres: null, leftMs: w.leftMs }), near: w.there, fine: w.fine, told: got, friends: forPicture(w.friends) } }} /></View>
    <Text style={T.h3} accessibilityLiveRegion={st === 'ask' ? 'none' : 'assertive'}>{st === 'ask' ? $t(K + 's_ask3', 'Are you all right? {n} s, then we write to your friends.').replace('{n}', String(Math.ceil((live.askMs ?? 0) / 1000))) : st === 'net' ? $t(K + 's_net2', 'No connection. After about {n} seconds of silence we write to your friends. In danger, call 112.').replace('{n}', String(d.lostSecs))
      : st === 'down' ? $t(K + 's_down', 'We can not reach your friends for you now. Call 112 or a friend.')
      : st === 'told' || st === 'lost' ? !h?.asked ? $t(K + 's_nobody2', 'No friend is left on this walk. Call 112 or somebody you know.') : !got ? $t(K + 's_not_yet', 'Nobody is reached yet; we go on trying. Call 112 or a friend.') : $t(K + 's_heard', 'Asked: {a}. Message sent: {s}. Opened: {o}.').replace('{a}', String(h.asked)).replace('{s}', String(h.sent)).replace('{o}', String(h.opened)) : st === 'hold' ? $t(K + 's_hold', 'Your finger is on the button.') : w.fine ? $t(K + 's_fine', 'You said you are fine. We ask you again, or hold the button.') : $t(K + 's_free', 'Nobody holds the button. Hold it, or we ask you.')}</Text>
    {st === 'told' || st === 'lost' || w.proof ? <Text style={T.body}>{w.told === 'time' && !w.lock ? $t(K + 's_over', 'The time is over. Say "I am fine" or "I am home". Holding the button is not enough now.') : w.needs || w.proof ? $t(K + 's_lock', 'To answer, tap "I am fine" and open the lock of LoopVib. Holding the button is not enough after an alarm.') : $t(K + 's_answer', 'Hold the button or say you are fine. Your friends hear that too, and that there was an alarm.')}</Text> : null}
    {!w.friends.some(f => f.yes !== false) ? <Text style={[T.body, { color: C.danger }]}>{$t(K + 'alone', 'No friend is with you on this walk. Call somebody, or end it and ask others.')}</Text> : !with_ ? <Text style={T.small}>{$t(K + 'no_yes2', 'Nobody has said yes yet. In an alarm they get an ordinary message only, and they do not see where you are.')}</Text> : null}
    {w.friends.map(f => <Row key={f.id} icon={f.yes ? 'check' : f.yes === false ? 'close' : 'clock'} title={f.name} sub={f.yes ? f.wake === false ? $t(K + 'f_deaf', 'Said yes, but can not be woken by us. They see an alarm only when they open LoopVib') : $t(K + 'f_yes', 'Is with you and sees where you are') : f.yes === false ? $t(K + 'f_no', 'Can not be with you') : $t(K + 'f_wait', 'No answer yet')}
      right={w.told || w.needs ? undefined : <Btn small kind="ghost" title={sure === f.id ? $t(K + 'off_sure', 'Tap again') : $t(K + 'off', 'Take off')} disabled={doing} onPress={() => act(async () => { if (sure !== f.id) return setSure(f.id); setSure(''); const r = await call<{ walk: Walk | null }>('POST', '/me/walk-home/off', { id: f.id }); keepWalk(r.walk, of); show($t(K + 'off_done', 'Taken off. They are not told.')); })} />} />)}
    <Text style={T.small}>{[$t(K + 'left', '{n} min left').replace('{n}', String(minsOf(live.leftMs))), w.goal ? $t(K + 'to', 'To {p}').replace('{p}', w.goal) : '', w.place ? '' : $t(K + 'no_place', 'Your place is not known, so your friends do not see it')].filter(Boolean).join(' · ')}</Text>
    <View style={wrap}><Btn small kind="ghost" title={$t(K + 'more', '15 min more')} disabled={doing} onPress={() => act(async () => { const r = await call<{ walk: Walk | null }>('POST', '/me/walk-home/more'); keepWalk(r.walk, of); })} /><Btn small kind="ghost" title={sure === 'stop' ? $t(K + 'sure', 'Tap again to end it') : $t(K + 'stop', 'End it')} disabled={doing} onPress={() => end(false)} />{help ? <Btn small kind="ghost" title={$t('app.HelpNow.title', 'Help in danger')} onPress={() => navigation.push('HelpNow')} /> : null}</View>
    <Text style={T.small}>{$t(K + 'stay', 'Stay on this page with LoopVib open. Another app, a phone call or a locked screen counts as letting go.')}</Text></ScrollView>
    <View style={{ paddingTop: S.sm, paddingBottom: ins.bottom + S.sm, gap: S.sm, borderTopWidth: 1, borderTopColor: C.line }}><View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><HoldButton held={s.held} off={st === 'ask' || st === 'told'} fine={fine} />
      <View style={{ flex: 1, gap: S.sm }}><Btn small title={$t(K + 'fine', 'I am fine')} disabled={doing} onPress={fine} /><Btn small kind="ghost" title={sure === 'home' ? $t(K + 'sure', 'Tap again to end it') : $t(K + 'home', 'I am home')} disabled={doing} onPress={() => end(true)} /><Btn small kind="danger" icon="shield" title={$t(K + 'call112', 'Call 112')} onPress={dial(show)} /></View></View></View>{pinAsk ? <PinAsk done={pinAsk} call112={call112} /> : null}{toast}</View>;
}

/** May this phone show our notifications? When it can't be asked, we say yes: the server knows whether it has a phone to ring. */
const rings = async (): Promise<boolean> => { try { return Platform.OS === 'web' || (await Notifications.getPermissionsAsync()).granted; } catch { return true; } };
type Card_ = { id: string; name: string; userId: string; yes: boolean | null; live: boolean; how?: string; leftMs?: number; told?: 'letgo' | 'lost' | 'time' | 'help' | null; wake?: boolean; alarmed?: boolean; clock?: boolean; hold?: boolean; asked?: boolean; beatAgo?: number; place?: { lat: number; lng: number } | null; atAgo?: number | null; goal?: string | null; metres?: number | null; there?: boolean; map?: { url: string; credit?: string } | null; others?: number };
/** A friend's side: yes or no first, then how it stands and where they are. Also opened from the notice (HelpNow with walk). */
export function WalkTold({ id }: { id: string }) {
  const url = `/walk-home/${encodeURIComponent(id)}`, nav = useNavigation<any>(), calls = useConfig(x => (x.cfg.features as any).calls === true), { toast, show } = useToast(), [d, setD] = useState<Card_ | null>(null), [err, setErr] = useState(''), [old, setOld] = useState(false), [doing, setDoing] = useState(false), got = useRef(Date.now()), [, setNow] = useState(0);
  useEffect(() => { const t = setInterval(() => setNow(x => x + 1), 5000); return () => clearInterval(t); }, []);      // ages go on, and an old place goes, also when nothing answers

  const look = useCallback(() => { if (AppState.currentState === 'active') call<Card_>('GET', url).then(v => { got.current = Date.now(); setD(v); setErr(''); setOld(false); }).catch(e => { if (e?.status === 404) { setD(null); setOld(false); setErr($t(K + 'not_yours', 'This walk is not open for you any more.')); } else { setErr(e?.message ?? $t(K + 'failed', 'That did not work. Try again.')); setOld(true); } }); }, [url]); const over = d?.live === false;
  useEffect(() => { look(); if (over) return; const t = setInterval(look, 7000), a = AppState.addEventListener('change', s => { if (s === 'active') look(); }); return () => { clearInterval(t); a.remove(); }; }, [look, over]);
  const dial112 = <Btn kind="danger" icon="shield" title={$t('app.HelpNow.call112_them', 'Call 112 for them')} onPress={dial(show)} />;
  if (!d) return <View style={{ gap: S.md }}>{err ? <Failed text={err} again={look} /> : <ListLoading />}{dial112}{toast}</View>; const first = d.name.split(' ')[0];
  if (!d.live) return <View style={{ gap: S.md }}><Card><Text style={T.h3}>{d.told === 'help' ? $t(K + 't_help', '{n} needs help').replace('{n}', first) : d.how === 'home' ? $t(K + 'o_home', '{n} says: I am home').replace('{n}', first) : d.how === 'stop' ? $t(K + 'o_stop', '{n} ended the walk').replace('{n}', first) : d.how === 'closed' ? $t(K + 'o_closed2', 'LoopVib ended this walk') : $t(K + 'o_time', 'The time is over')}</Text>
    {d.told === 'help' ? <Text style={T.body}>{$t(K + 't_help_sub', 'They asked for it in a way that their phone does not show. Somebody may be next to them. Call 112 for them, and do not write to them about it.')}</Text> : null}
    {d.alarmed && d.told !== 'help' && (d.how === 'home' || d.how === 'stop') ? <Text style={T.body}>{$t(K + 'o_alarm', 'An alarm was sent on this walk and was then ended on their phone. Call them to be sure.')}</Text> : null}
    {d.told === 'help' ? null : <Text style={T.body}>{d.how === 'home' || d.how === 'stop' ? $t(K + 'o_ended', 'They ended it on their phone. The place is no longer shown.') : $t(K + 'o_unknown', '{n} did not say that they are home, and we do not know. Call them.').replace('{n}', first)}</Text>}</Card>{calls && d.told !== 'help' ? <Btn title={$t(K + 'call_them', 'Call {n}').replace('{n}', first)} onPress={() => nav.navigate('Call', { peer: { id: d.userId, name: d.name }, media: 'audio' })} /> : null}{d.alarmed || (d.how !== 'home' && d.how !== 'stop') ? dial112 : null}{toast}</View>;
  const say = (yes: boolean) => { if (doing) return; setDoing(true); rings().then(r => call<Card_>('POST', `${url}/answer`, { yes, rings: r })).then(v => { got.current = Date.now(); setD(v); }).catch(e => show(e?.message ?? $t(K + 'failed', 'That did not work. Try again.'), 'err')).finally(() => setDoing(false)); }, quiet = Math.round(((d.beatAgo ?? 0) + Date.now() - got.current) / 1000), place = Date.now() - got.current < PLACE_MS ? d.place : null, age = ageOf(d.atAgo ?? 0, got.current, Date.now());
  return <View style={{ gap: S.md }}>
    {d.told ? <Card style={{ borderWidth: 2, borderColor: C.danger }}><Text style={T.h3} accessibilityLiveRegion="assertive">{d.told === 'help' ? $t(K + 't_help', '{n} needs help').replace('{n}', first) : d.told === 'time' ? $t(K + 't_time', '{n}: the time is over, and they did not say that they are home').replace('{n}', first) : d.told === 'letgo' ? $t(K + 't_letgo', '{n} let go of the button and did not answer').replace('{n}', first) : $t(K + 't_lost', "{n}'s phone is silent").replace('{n}', first)}</Text><Text style={T.body}>{d.told === 'help' ? $t(K + 't_help_sub', 'They asked for it in a way that their phone does not show. Somebody may be next to them. Call 112 for them, and do not write to them about it.') : d.told === 'letgo' || d.told === 'time' ? $t(K + 't_letgo_sub', 'We do not know why. Call them now.') : $t(K + 't_lost_sub', 'It may have no net or no battery. We do not know more. Call them now.')}</Text></Card> : d.alarmed ? <Card><Text style={T.body}>{$t(K + 'o_alarm', 'An alarm was sent on this walk and was then ended on their phone. Call them to be sure.')}</Text></Card> : null}
    {d.clock === false ? <Text style={T.body} accessibilityLiveRegion="polite">{$t(K + 'v_down', 'Our clock for this walk stands still, so we may notice a silent phone late. Look here, and call them.')}</Text> : null}
    {d.wake === false && d.yes !== false ? <Card><Text style={T.body} accessibilityLiveRegion="polite">{$t(K + 'deaf', 'This phone does not show notifications of LoopVib, so we can not wake you when {n} needs you. Allow them, or keep this page open.').replace('{n}', first)}</Text><Btn small kind="ghost" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t('app.lib.push.allow', 'Allow notifications')} disabled={doing} onPress={() => { allowPush().then(r => { if (!r.ok) return show(r.message, 'err'); if (d.yes) say(true); else look(); }, () => {}); }} /></Card> : null}
    {d.yes !== true ? <Card><Text style={T.h3}>{$t(K + 'please', '{n} is on the way and asks you to stay with them').replace('{n}', first)}</Text><Text style={T.body}>{$t(K + 'please_sub2', 'With a yes you see where they are until it ends, and you hear from us, also at night, when they let go or their phone is silent. They see whether an alarm was opened. Say yes only if you can look at your phone.')}</Text>
      <View style={[wrap, { marginTop: S.sm, alignItems: 'center' }]}><Btn title={$t(K + 'yes', 'Yes, I am with you')} disabled={doing} onPress={() => say(true)} />{d.yes === false ? <Text style={T.small}>{$t(K + 'said_no', 'You said that you can not.')}</Text> : <Btn kind="ghost" title={$t(K + 'no', 'I can not')} disabled={doing} onPress={() => say(false)} />}</View></Card>
      : <Card style={{ gap: S.sm }}>{place && d.map ? <Map at={place} you={null} bg={d.map} letter={first.charAt(0).toUpperCase()} tall /> : null}
        <Text style={T.h3}>{old ? $t(K + 'v_old', 'You have no connection. This is what we knew before.') : quiet > 25 ? $t(K + 'v_quiet', 'We heard nothing from their phone for {n} s').replace('{n}', String(quiet)) : d.asked ? $t(K + 'v_ask', 'We are asking {n} now').replace('{n}', first) : d.hold ? $t(K + 'v_hold', '{n} holds the button').replace('{n}', first) : $t(K + 'v_free', '{n} does not hold the button now').replace('{n}', first)}</Text>
        <Text style={T.small}>{[place ? (age.min ? $t(K + 'v_place_min', 'Place from {n} min ago') : $t(K + 'v_place', 'Place from {n} s ago')).replace('{n}', String(age.n)) : d.place ? $t(K + 'v_place_old', 'We have had no answer for two minutes, so the old place is not shown') : $t(K + 'v_noplace', 'We do not know where they are'), d.goal ? $t(K + 'to', 'To {p}').replace('{p}', d.goal) : '', place && d.metres != null ? $t(K + 'v_metres', '{n} m to go, straight').replace('{n}', String(Math.round(d.metres))) : '', $t(K + 'left', '{n} min left').replace('{n}', String(minsOf(d.leftMs ?? 0))), d.others ? $t(K + 'v_others', '{n} more with them').replace('{n}', String(d.others)) : ''].filter(Boolean).join(' · ')}</Text>
        {place ? <Btn small kind="ghost" icon="compass" title={$t('app.HelpNow.way', 'Show me the way')} onPress={() => openMapApp({ ...place, name: d.name })} /> : null}</Card>}
    {calls && d.told !== 'help' ? <Btn title={$t(K + 'call_them', 'Call {n}').replace('{n}', first)} onPress={() => nav.navigate('Call', { peer: { id: d.userId, name: d.name }, media: 'audio' })} /> : null}
    {dial112}{d.yes ? <Btn small kind="ghost" title={$t(K + 'leave', 'I can not be with them any more')} disabled={doing} onPress={() => say(false)} /> : null}{toast}</View>;
}
