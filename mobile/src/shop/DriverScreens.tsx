import { MoneyTop } from '../components/MoneyTop';
import { OfflinePill } from '../components/OfflinePill';
import { dropDraft, loadDraft, useDraft } from '../lib/draft';
import { arrows } from '../lib/rtlRules';
import { withParams } from '../components/RouteGuard';
// Delivery people of the shop (server shop_drivers.py; shop, shopDrivers, OFF): joining and papers, the day's jobs, nobody at home, the money of the day, safety.
// Papers go through the trust vault (MyTrustDoc). Nothing here takes money. 112 is the phone's own call.
import { vfs, vsp } from '../theme/tokens';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AppState, Linking, Platform, ScrollView, Text, View } from 'react-native';
import { SafeAreaView, useSafeAreaInsets } from 'react-native-safe-area-context';
import { C, S, T } from '../theme/tokens';
import { Bar, Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Tag, Toggle, ToggleRow, useToast } from '../components/UI';
import { PhoneField, digitsOf, validPhone } from '../components/PhoneField';
import { MoModal } from '../lib/motion';
import { call, useSession } from '../lib/api';
import { t as $t, useConfig, useSwitch } from '../lib/config';
import { rupeeText } from '../lib/applyFee';
import { tel } from '../lib/emergency';
import AsyncStorage from '@react-native-async-storage/async-storage';
import * as Speech from 'expo-speech';
import { openLink } from '../lib/guard';
import { useHelpOn } from '../screens/HelpNow';
import { mapLink } from '../lib/travel';
import { WayButton } from '../components/WayButton';
import { PaperFiles } from './PaperFiles';
import { StarsRow } from './DriverStars';
import { APP_KIND, APP_STEP, FAIL, NEXT, PAPER, STATE, WHY, WORKS, cashLeft, clock, far, helpText, homeNow, hours, missingLine, nextOffer, offerLine, rupees, running, wishLines, type AppJob, type At, type Day, type Job, type Me, type More, type Paper, goalPart, hourWord, spoken } from './driver';
import { OrderNumber, OrderTimes } from '../components/OrderTimes';
import { timeNames } from './timeNames';
import { PaperTiles, type Paper as Tile, type PaperSend } from './PaperTiles';
import { RingSetup, ReadAloudRow, useRingOn } from './Ring';
import { DriverRules } from './DriverRules';
import { useOwnQuestions } from './OwnQuestions';
import { Pic, guidesFirst, photosUp } from './storeKit';
import { DoorScan } from './DoorSteps';
import { ParcelProof } from './ParcelProof';
import { NoCash } from './DriverTown';
import { pause, stay, waits, type Kept } from './keepStep';
import { sharing, useLiftWork, wakeLift } from '../lift/driveNow';
import { here, loadJobs, useDrive, wake } from './driveNow';
import { date, clockTime } from '../lib/locale';

const K = 'app.shop.Driver.';
export const useDriverOn = () => useConfig(x => (x.cfg.features as any).shop === true && (x.cfg.features as any).shopDrivers === true);
/** One driver account for all work: joining and the day are also there where only lifts are on. */
const useLiftOn = () => useConfig(x => (x.cfg.features as any).lift === true);
const WHEEL = (v: Me['vehicle']) => (v === 'truck' ? $t(K + 'truck', 'Mini truck') : v === 'four' ? $t(K + 'four', 'Car or van') : v === 'three' ? $t(K + 'three', 'Three-wheeler') : $t(K + 'two', 'Two-wheeler'));
const usePhotoOn = () => useConfig(x => (x.cfg.features as any).orderProof === true);
const useMapOn = () => useConfig(x => (x.cfg.features as any).shopLiveMap === true);
const useAids = () => useConfig(x => (x.cfg.features as any).driverAids === true);
const ALOUD = 'vibeloop.drive.aloud';
const Off = ({ title }: { title: string }) => <Screen><Header title={title} /><Text style={T.small}>{$t(K + 'off', "This isn't available yet.")}</Text></Screen>;
const day = (t: number) => date(new Date(t), { day: 'numeric', month: 'short', year: 'numeric' });
const time = (t: number) => clockTime(new Date(t));
const gap = { marginBottom: S.sm } as const, wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: S.xs } as const;
const say = (e: any) => (typeof e?.message === 'string' ? e.message : $t(K + 'failed', "That didn't work. Try again."));

/** My own driver page from the server, asked again when the page is opened or comes back. */
function useMe(navigation: any) {
  const shopOn = useDriverOn(), lift = useLiftOn(), on = shopOn || lift, account = useSession(s => s.activeId); const [me, setMe] = useState<Me | null>(null), [err, setErr] = useState<string | null>(null); const n = useRef(0);
  const load = useCallback(() => { if (!on) return; const k = ++n.current; setErr(null); call<Me>('GET', '/me/driver').then(v => { if (k === n.current) setMe(v); }).catch(e => { if (k === n.current) setErr(say(e)); }); }, [on]);
  useEffect(() => { setMe(null); load(); const off = navigation?.addListener?.('focus', load); return () => { n.current++; off?.(); }; }, [load, account]);
  return { on, me, setMe, err, load };
}

// ------------------------------------------------------------------ joining
export const PSTATE: Record<Paper['state'], string> = { missing: 'Add it', added: 'Being checked', accepted: 'Accepted', renewing: 'New one is being checked', again: 'Please add it again', ended: 'Ended. Add the new one' };
const TILED = ['driving_licence', 'vehicle_papers', 'vehicle_insurance'];
/** A paper that ends within 30 days is asked for again while the old one still counts. */
const tileOf = (p: Paper): Tile => { const soon = p.state === 'accepted' && p.until != null && p.until - Date.now() < 30 * 86_400_000;
  return { what: p.kind, name: PAPER[p.kind].name, note: PAPER[p.kind].why, need: 'must', state: soon ? 'again' : ({ missing: 'add', added: 'checking', renewing: 'checking', accepted: 'right', again: 'wrong', ended: 'ended' } as const)[p.state],
    reason: soon ? $t(K + 'ends_soon', 'It ends on {d}. Add the new one, the old one counts until then.').replace('{d}', day(p.until!)) : p.reason, ends: p.until ? day(p.until) : null, asks: ['photo', 'number', ...(p.kind === 'vehicle_papers' ? [] : ['ends' as const])] }; };
export function DriverJoin({ navigation }: any) {
  const xl = useSwitch('parcelXL'), own = useOwnQuestions('driver');
  const { on, me, setMe, err, load } = useMe(navigation); const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const [f, setF] = useState<{ pin: string; name: string; phone: string; km: string } | null>(null);
  useEffect(() => { if (me && !f) loadDraft<typeof f>('driverJoin').then(d => setF(d ?? { pin: me.pin, name: me.helper?.name ?? '', phone: me.helper?.phone ?? '', km: String(me.km) })); }, [me]);
  useDraft('driverJoin', f);      // what is typed stays on this phone until it is saved
  if (!on) return <Off title={$t(K + 'join', 'Drive with LoopVib')} />;
  if (!me || !f) return <Screen><Header title={$t(K + 'join', 'Drive with LoopVib')} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  const free = ['draft', 'refused'].includes(me.state), closed = me.state === 'blocked';
  const put = async (b: object, done?: string) => { if (busy) return; setBusy(true); try { const v = await call<Me>('PUT', '/me/driver', b); setMe(v); void dropDraft('driverJoin'); if (done) show(done); } catch (e) { show(say(e), 'err'); } finally { setBusy(false); } };
  const save = () => {
    const b: any = {}; const km = Number(f.km);
    if (free) { if (!/^[1-9]\d{5}$/.test(f.pin.trim())) return show($t(K + 'pin_bad', 'A PIN code has 6 digits.'), 'err'); b.pin = f.pin.trim(); }
    if (!Number.isInteger(km) || km < 1 || km > me.maxKm) return show($t(K + 'km_bad', 'Choose 1 to {n} km.').replace('{n}', String(me.maxKm)), 'err'); b.km = km;
    const phone = digitsOf(f.phone); if (f.name.trim().length < 2 || !validPhone(phone)) return show($t(K + 'helper_bad', 'Add a name and a phone number of someone to call in trouble.'), 'err');
    b.helper = { name: f.name.trim(), phone }; put(b, $t(K + 'saved', 'Saved'));
  };
  const send = async () => { if (busy) return; setBusy(true); try { await own.save(); setMe(await call<Me>('POST', '/me/driver/send')); } catch (e) { if (!guidesFirst(e, navigation, 'driver')) show(say(e), 'err'); } finally { setBusy(false); } };
  const paper = (p: Paper) => { const x = PAPER[p.kind]; if (!x) return; const open = ['missing', 'again', 'ended'].includes(p.state) || (p.state === 'accepted' && p.until != null && p.until - Date.now() < 30 * 86_400_000);
    return <Row key={p.kind} icon={p.state === 'accepted' ? 'check' : p.state === 'added' || p.state === 'renewing' ? 'clock' : 'plus'} tint={['again', 'ended'].includes(p.state) ? C.danger : undefined} title={x.name}
      sub={[p.state === 'missing' ? x.why : PSTATE[p.state], p.reason, p.until && p.state !== 'ended' ? $t(K + 'ends', 'Ends on {d}').replace('{d}', day(p.until)) : ''].filter(Boolean).join('. ')}
      onPress={open && !closed ? () => p.kind === 'bank' ? navigation.navigate('PayoutDetails') : navigation.navigate('MyTrustDoc', { kinds: x.kinds, ends: p.kind === 'driving_licence', ...(p.id ? { replace: p.id } : {}) }) : undefined} />; };
  // One picture and a number: the same tiles as a store's papers. Four photos, one of four papers, and the bank have their own page.
  const tiled = (p: Paper) => TILED.includes(p.kind);
  const sendPaper = async (b: PaperSend) => { const old = me.papers.find(p => p.kind === b.what);
    await call('POST', '/me/trust/docs', { kind: b.what, number: b.number, files: b.files, fields: {}, ...(old?.id ? { replaces: old.id } : {}), validUntil: b.ends ? Date.parse(b.ends + 'T23:59:59+05:30') : null }); load(); };
  const head = { draft: '', waiting: $t(K + 'waiting', 'Sent. A person from LoopVib checks it. No job comes before their final yes.'), open: $t(K + 'open', 'You can drive. New papers go here before the old ones end.'), refused: $t(K + 'refused', 'Not accepted yet.'), paused: $t(K + 'paused', 'Your work is paused.'), blocked: $t(K + 'blocked', 'Your driver account is closed.') }[me.state];
  return <Screen><Header title={$t(K + 'join', 'Drive with LoopVib')} sub={$t(K + 'join_sub', 'For people aged 18 or over, with their own vehicle')} />
    {head ? <Card style={gap}><Text style={T.body}>{head}</Text>{me.reason ? <Text style={[T.small, { marginTop: 4 }]}>{me.reason}</Text> : null}
      {me.state === 'open' || me.state === 'paused' ? <Btn small style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t(K + 'to_work', 'My work today')} onPress={() => navigation.navigate('DriverWork')} /> : null}</Card> : null}
    {closed ? null : <>
      <Card style={gap}><Text style={T.h3}>{$t(K + 'you', 'You and your vehicle')}</Text>
        <View style={[wrap, { marginTop: S.sm }]}>{(['two', 'three', 'four', ...(xl ? ['truck'] as const : [])] as const).map(k => <Chip key={k} label={WHEEL(k)} active={me.vehicle === k} onPress={() => (free ? put({ vehicle: k }) : show($t(K + 'checked', 'Staff checked this. Ask them to change it.'), 'err'))} />)}</View>
        <Text style={[T.small, { marginTop: S.md, marginBottom: 6 }]}>{$t(K + 'works', 'Work I want')}</Text>
        <View style={wrap}>{WORKS.map(([k, n]) => <Chip key={k} label={$t(K + 'work_' + k, n)} active={me.works.includes(k)} onPress={() => { if (busy) return; const w = me.works.includes(k) ? me.works.filter(x => x !== k) : [...me.works, k]; put({ works: w }); }} />)}</View>
        {me.state === 'open' && me.works.some(w => !me.allowed.includes(w)) ? <Text style={[T.small, { marginTop: 6 }]}>{$t(K + 'not_allowed', 'Staff opened for you: {w}').replace('{w}', WORKS.filter(([k]) => me.allowed.includes(k)).map(x => x[1]).join(', '))}</Text> : null}
        <View style={{ height: S.sm }} />
        {free ? <Field label={$t(K + 'pin', 'PIN code where you work')} value={f.pin} onChangeText={v => setF({ ...f, pin: v.replace(/\D/g, '').slice(0, 6) })} keyboardType="number-pad" maxLength={6} /> : null}
        {me.town ? <Text style={[T.small, gap]}>{me.town}, {me.pin}</Text> : null}
        <Field label={$t(K + 'km', 'How far from there (km)')} value={f.km} onChangeText={v => setF({ ...f, km: v.replace(/\D/g, '').slice(0, 2) })} keyboardType="number-pad" maxLength={2} />
        <Field label={$t(K + 'helper', 'Someone to call in trouble')} value={f.name} onChangeText={v => setF({ ...f, name: v })} maxLength={60} placeholder={$t(K + 'helper_name', 'Their name')} />
        <PhoneField label={$t(K + 'helper_phone', 'Their phone number')} value={f.phone} onChange={v => setF({ ...f, phone: v })} />
        <Btn title={busy ? $t(K + 'saving', 'Saving…') : $t(K + 'save', 'Save')} disabled={busy} onPress={save} /></Card>
      <Card style={gap}><Text style={T.h3}>{$t(K + 'papers', 'Papers')}</Text><Text style={[T.small, { marginVertical: 4 }]}>{$t(K + 'papers_note', 'Locked, and opened only by the staff who check them. We remind you 30 days before one ends.')}</Text>{me.papers.filter(p => !tiled(p)).map(paper)}</Card>
      {me.papers.some(tiled) ? <View style={gap}><PaperTiles items={me.papers.filter(tiled).map(tileOf)} onSend={sendPaper} /></View> : null}
      <Card style={gap}><Text style={T.h3}>{$t(K + 'pay', 'What you pay')}</Text><Text style={T.small}>{$t(K + 'pay_note', 'LoopVib shows you every amount here before you pay. Nothing is asked now. Paying is not the final yes: staff decide.')}</Text></Card>
      {free ? <>{own.card}<Btn style={gap} title={$t(K + 'send', 'Send to LoopVib')} disabled={busy || me.missing.length > 0} onPress={send} />
        {me.missing.length ? <Text style={[T.small, { marginTop: 6 }]}>{$t(K + 'missing', 'Still missing: {m}').replace('{m}', missingLine(me.missing))}</Text> : null}</> : null}</>}
    {toast}</Screen>;
}

// ------------------------------------------------------------------ the day's work
function Offer({ job, seconds, onYes, onNo, busy, aloud }: { aloud?: boolean; job: Job; seconds: number; onYes: () => void; onNo: () => void; busy: boolean }) {
  const [left, setLeft] = useState(seconds); const end = useRef(Date.now() + seconds * 1000), no = useRef(onNo); no.current = onNo;
  useEffect(() => { end.current = Date.now() + seconds * 1000; setLeft(seconds); const t = setInterval(() => { const s = Math.max(0, Math.ceil((end.current - Date.now()) / 1000)); setLeft(s); if (!s) { clearInterval(t); no.current(); } }, 500); return () => clearInterval(t); }, [job.id, seconds]);
  useEffect(() => { if (!aloud) return; Speech.speak(spoken(job, { job: $t(K + 'say_job', 'New job from {f}'), to: $t(K + 'say_to', 'To {t}'), cash: $t(K + 'say_cash', 'Collect {a} rupees') })); return () => { Speech.stop(); }; }, [job.id, aloud]);
  return <MoModal visible transparent={false} animationType="slide" onRequestClose={onNo}><SafeAreaView style={{ flex: 1, backgroundColor: C.bg }}><ScrollView contentContainerStyle={{ padding: S.lg, gap: S.md, flexGrow: 1, width: '100%', maxWidth: 560, alignSelf: 'center' }}>
    <Text accessibilityRole="header" style={T.h1}>{$t(K + 'new_job', 'New job')}</Text><Text style={T.small}>{$t(K + 'answer_in', 'Answer in {s} seconds').replace('{s}', String(left))}</Text>
    <Card><Row icon="shop" title={job.from} sub={job.away == null ? undefined : $t(K + 'away', '{d} from you').replace('{d}', far(job.away)!)} /><Row icon="pin" title={job.area || $t(K + 'area_none', 'Area shown after you take it')} sub={job.trip == null ? undefined : $t(K + 'trip', '{d}, about {m} minutes').replace('{d}', far(job.trip)!).replace('{m}', String(job.minutes))} />
      {job.street ? <Row icon="people" title={$t(K + 'street', 'Street run {r}').replace('{r}', job.street.run)} sub={$t(K + 'street_sub', 'Orders so far: {n}, close together. Jobs with this name go in one trip.').replace('{n}', String(job.street.orders))} /> : null}
      <Row icon="layers" title={job.packets === 1 ? $t(K + 'packet', '1 packet') : $t(K + 'packets', '{n} packets').replace('{n}', String(job.packets))} sub={job.cashPaise ? $t(K + 'collect', 'Collect {a} in cash').replace('{a}', rupeeText(job.cashPaise)) : $t(K + 'no_cash', 'Nothing to collect')} />
      <Row icon="cash" title={job.payPaise == null ? $t(K + 'pay_unset', 'What you get is not set yet') : $t(K + 'you_get', 'You get {a}').replace('{a}', rupeeText(job.payPaise))} /></Card>
    <View style={{ flex: 1 }} /><Btn title={busy ? $t(K + 'taking', 'Taking it…') : $t(K + 'take', 'Take it')} disabled={busy} onPress={onYes} /><Btn kind="ghost" title={$t(K + 'not_now', 'Not now')} onPress={onNo} />
  </ScrollView></SafeAreaView></MoModal>;
}

export function DriverWork({ navigation }: any) {
  const lift = useLiftOn(), town = useSwitch('driverTown');
  const { on, me, err, load } = useMe(navigation); const d = useDrive(), account = useSession(s => s.activeId); const jobs = d.of === account ? d.jobs : null; const { toast, show } = useToast(); const [busy, setBusy] = useState(false), [away, setAway] = useState<string[]>([]), [only, setOnly] = useState('');
  const look = useCallback(async () => { if (AppState.currentState !== 'active') return; const at = useDrive.getState().jobs?.online ? await here() : null; await loadJobs(at ?? useDrive.getState().at).catch(() => {}); }, []);
  useEffect(() => { if (!me) return; look(); const t = setInterval(look, 15_000); const a = AppState.addEventListener('change', s => { if (s === 'active') look(); }); return () => { clearInterval(t); a.remove(); }; }, [!!me, look]);
  const ringOn = useRingOn(), readsRing = useSwitch('readAloud'), ringReads = ringOn && readsRing;      // one voice for a new job, never two
  const aids = useAids(), travel = useConfig(x => (x.cfg.features as any).travelHome === true), [aloud, setAloud] = useState(false); useEffect(() => { AsyncStorage.getItem(ALOUD).then(v => setAloud(v === '1')).catch(() => {}); }, []);
  const title = $t(K + 'work', 'My work today');
  if (!on && !jobs?.running.length) return <Off title={title} />;
  if (!me && on) return <Screen><Header title={title} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  if (me && !['open', 'paused'].includes(me.state) && !jobs?.running.length) return <Screen><Header title={title} /><Card><Text style={T.body}>{$t(K + 'first_join', 'First join and add your papers.')}</Text><Btn style={{ marginTop: S.sm }} title={$t(K + 'go_join', 'Join')} onPress={() => navigation.navigate('DriverJoin')} /></Card></Screen>;
  const turn = async (v: boolean) => { if (busy) return; setBusy(true); try { if (v) await here(true); await call('POST', '/me/driver/online', { on: v }); await loadJobs(); } catch (e) { if (!guidesFirst(e, navigation, 'driver')) show(say(e), 'err'); } finally { setBusy(false); } };
  const take = async (j: Job) => { if (busy) return; setBusy(true); try { await call('POST', `/shop-jobs/${encodeURIComponent(j.id)}/take`); await loadJobs(); navigation.navigate('DriverJob', { id: j.id }); } catch (e) { setAway(a => [...a, j.id]); show(say(e), 'err'); loadJobs().catch(() => {}); } finally { setBusy(false); } };
  const appStep = async (a: AppJob, s: string) => { if (busy) return; setBusy(true); try { await call('POST', `/own-jobs/${encodeURIComponent(a.id)}/${s}`, {}); } catch (e) { show(say(e), 'err'); } finally { setBusy(false); loadJobs().catch(() => {}); } };
  const free = (jobs?.free ?? []).filter(j => !only || j.work === only), offer = jobs?.online && !jobs.running.length && navigation.isFocused?.() !== false ? nextOffer(free, away) : null, kinds = [...new Set((jobs?.free ?? []).map(j => j.work))];
  return <Screen><Header title={title} sub={me?.town || undefined} /><OfflinePill style={{ marginHorizontal: 20, marginBottom: 8 }} label={$t('app.shop.driver.offline', 'Offline · showing the last list')} />
    <Card style={gap}><Row icon="motion" title={jobs?.online ? $t(K + 'online', 'You are online') : $t(K + 'offline', 'You are offline')} sub={me?.cannot ?? (me && !me.places ? $t(K + 'no_places', "Places aren't open on LoopVib yet, so no job can come.") : $t(K + 'place_note', 'Your place is shared only while you bring something.'))} right={<Toggle value={!!jobs?.online} onChange={turn} label={$t(K + 'online_label', 'Online for jobs')} />} /></Card>
    {on ? <DriverRules onSince={jobs?.online ? me?.onSince : null} /> : null}
    {jobs?.running.map(j => <Card key={j.id} style={gap}><Row icon="pin" title={arrows(`${j.from} → ${j.area}`)} sub={[$t(K + 'state_' + j.state, STATE[j.state]), j.dueAt ? $t(K + 'by', 'by {t}').replace('{t}', time(j.dueAt)) : ''].filter(Boolean).join(', ')} right={<Tag label={$t(K + 'now', 'Now')} />} onPress={() => navigation.navigate('DriverJob', { id: j.id })} /></Card>)}
    {jobs?.online ? <><Text style={[T.h3, { marginTop: S.sm, marginBottom: 6 }]}>{$t(K + 'near', 'Near you')}</Text>
      {kinds.length > 1 ? <View style={[wrap, gap]}><Chip label={$t(K + 'all', 'All')} active={!only} onPress={() => setOnly('')} />{WORKS.filter(([k]) => kinds.includes(k)).map(([k, n]) => <Chip key={k} label={$t(K + 'work_' + k, n)} active={only === k} onPress={() => setOnly(k)} />)}</View> : null}
      {free.length ? free.map(j => <Card key={j.id} style={gap}>{j.sameWay ? <Tag label={$t(K + 'same_way', 'On the same way')} /> : null}<Text style={T.h3}>{j.from}</Text><Text style={T.small}>{j.area}</Text><Text style={T.small}>{[offerLine(j), j.payPaise == null ? '' : $t(K + 'you_get', 'You get {a}').replace('{a}', rupeeText(j.payPaise))].filter(Boolean).join('. ')}</Text>
        <Btn small style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={j.sameWay ? $t(K + 'take_both', 'Take this too') : $t(K + 'take', 'Take it')} disabled={busy} onPress={() => take(j)} /></Card>) : <Text style={[T.small, gap]}>{jobs.running.length >= jobs.atOnce ? $t(K + 'full', 'You bring {n} now. New jobs come after one is done.').replace('{n}', String(jobs.atOnce)) : $t(K + 'none', 'No job near you now. Keep LoopVib open and we show the next one.')}</Text>}</> : null}
    {jobs?.apps?.map(a => <AppCard key={a.id} a={a} busy={busy} step={appStep} />)}
    <><RingSetup /><ReadAloudRow /></>{on ? <NoCash show={show} /> : null}
    {aids ? <Card style={gap}>{ringReads ? null : <ToggleRow label={$t(K + 'aloud', 'Read a new job aloud')} value={aloud} onChange={v => { setAloud(v); AsyncStorage.setItem(ALOUD, v ? '1' : '').catch(() => {}); if (!v) Speech.stop(); }} />}<Row icon="user" title={$t(K + 'card', 'My papers card')} sub={$t(K + 'card_sub', 'To show at a gate')} onPress={() => navigation.navigate('DriverCard')} />{travel ? <Row icon="compass" title={$t(K + 'pumps', 'Petrol and other places near me')} onPress={() => navigation.navigate('TravelHome')} /> : null}</Card> : null}
    <Card>{lift ? <Row icon="pin" title={$t('app.lift.d.work', 'My lift orders')} sub={$t('app.lift.d.work_sub', 'People and parcels on the way')} onPress={() => navigation.navigate('LiftWork')} /> : null}{town ? <Row icon="compass" title={$t('app.shop.DriverTown.title', 'My town and fares')} sub={$t(K + 'town_sub', 'What is open here, and how a fare is made')} onPress={() => navigation.navigate('DriverTown')} /> : null}<Row icon="cash" title={$t(K + 'day', "Day's money and hours")} onPress={() => navigation.navigate('DriverDay')} /><StarsRow navigation={navigation} /><Row icon="shield" tint={C.danger} title={$t(K + 'safety', 'Safety')} sub={$t(K + 'safety_sub', '112, your person, our staff')} onPress={() => navigation.navigate('DriverSafety')} /><Row icon="book" title={$t(K + 'my_papers', 'My papers and places')} onPress={() => navigation.navigate('DriverJoin')} /></Card>
    {offer ? <Offer aloud={aids && aloud && !ringReads} job={offer} seconds={jobs!.offerSeconds} busy={busy} onYes={() => take(offer)} onNo={() => setAway(a => [...a, offer.id])} /> : null}{toast}</Screen>;
}

/** One list for all our apps: the name of the app is always on it. */
function AppCard({ a, busy, step }: { a: AppJob; busy: boolean; step: (a: AppJob, s: string) => void }) {
  return <Card style={gap}><Tag label={a.sourceName} /><Text style={[T.h3, { marginTop: 4 }]}>{a.title}</Text>
    <Text style={T.small}>{[$t(K + 'kind_' + a.kind, APP_KIND[a.kind]), a.from && a.to ? arrows(`${a.from} → ${a.to}`) : a.from || a.to, a.minutes ? $t(K + 'about_min', 'about {n} min').replace('{n}', String(a.minutes)) : '', a.total ? rupeeText(a.total) : ''].filter(Boolean).join(', ')}</Text>
    {a.state === 'asking' ? <Text style={T.small}>{$t(K + 'asking', 'Waiting for the answer of {a}').replace('{a}', a.sourceName)}</Text> : <View style={[wrap, { marginTop: S.sm }]}>{a.next.filter(s => APP_STEP[s]).map(s => <Btn key={s} small kind={s === 'refuse' ? 'ghost' : undefined} title={$t(K + 'app_' + s, APP_STEP[s])} disabled={busy} onPress={() => step(a, s)} />)}{a.url ? <Btn small kind="ghost" title={$t(K + 'in_app', 'Open in {a}').replace('{a}', a.sourceName)} onPress={() => openLink(a.url)} /> : null}</View>}</Card>;
}

// ------------------------------------------------------------------ one job
function DriverJobBody({ navigation, route }: any) {
  const id: string = route?.params?.id ?? ''; const d = useDrive(), account = useSession(s => s.activeId), jobs = d.of === account ? d.jobs : null; const { toast, show } = useToast(); const [busy, setBusy] = useState(false), [code, setCode] = useState(''), [cash, setCash] = useState(false), [late, setLate] = useState(false), [why, setWhy] = useState('traffic'), [done, setDone] = useState<Job | null>(null), [now, setNow] = useState(Date.now()), [no, setNo] = useState<string | null>(null);
  const read = () => { setNo(null); loadJobs().catch(e => setNo(say(e))); };
  useEffect(() => { read(); const t = setInterval(() => setNow(Date.now()), 1000), l = setInterval(() => { if (AppState.currentState === 'active') loadJobs().catch(() => {}); }, 15_000); return () => { clearInterval(t); clearInterval(l); }; }, [id]);
  const photoOn = usePhotoOn(), [shot, setShot] = useState<{ at: string; url: string } | null>(null);
  const failOn = useSwitch('shopFailReasons'), [fail, setFail] = useState<string>('nobody'), [note, setNote] = useState('');      // shopFailReasons (OFF): why it can't be delivered
  const keepOn = useSwitch('driverKeep'), [kept, setKept] = useState<Kept | null>(null);      // driverKeep (OFF): a step that couldn't be sent
  useEffect(() => { if (!kept) return; let live = true; const t = setTimeout(async () => { try { const v = await call<Job>('POST', `/shop-jobs/${encodeURIComponent(kept.job)}/step`, kept.body); if (!live) return; setKept(null); setCode(''); if (v?.state && !running(v)) setDone(v); loadJobs().catch(() => {}); } catch (e) { if (!live) return; if (waits(e)) setKept({ ...kept, tries: kept.tries + 1 }); else { setKept(null); show(say(e), 'err'); } } }, pause(kept.tries)); return () => { live = false; clearTimeout(t); }; }, [kept]);
  const j = jobs?.running.find(x => x.id === id) ?? null; const title = j ? $t(K + 'state_' + j.state, STATE[j.state]) : $t(K + 'job', 'Job');
  if (done || (jobs && !j)) return <Screen><Header title={done ? $t(K + 'state_' + done.state, STATE[done.state]) : $t(K + 'job_over', 'This job is over')} /><Card><Text style={T.body}>{done?.cashPaise && done.state === 'delivered' && done.cashTo === 'store' ? $t(K + 'hand_over', 'You took {a}. Hand it over to the store.').replace('{a}', rupeeText(done.cashPaise)) : done?.cashPaise && done.work === 'parcels' && done.state !== 'cancelled' ? $t(K + 'hand_over_us', 'You took {a}. It is on your list of cash to hand over.').replace('{a}', rupeeText(done.cashPaise)) : done?.cashPaise && done.state === 'delivered' ? $t(K + 'hand_over_us', 'You took {a}. It is on your list of cash to hand over.').replace('{a}', rupeeText(done.cashPaise)) : $t(K + 'place_gone', 'Your place is no longer shared for it.')}</Text></Card><Btn style={{ marginTop: S.md }} title={$t(K + 'next_job', 'Next job')} onPress={() => navigation.navigate('DriverWork')} /></Screen>;
  if (!j) return <Screen><Header title={title} /><LoadState loading={!no} err={no} onRetry={read} /></Screen>;
  const act = async (path: string, body: object) => { if (busy || kept) return; setBusy(true); try { const v = await call<Job>('POST', `/shop-jobs/${encodeURIComponent(id)}/${path}`, body); if (v?.state && !running(v)) setDone({ ...j, ...v }); setCode(''); await loadJobs().catch(() => {}); return true; } catch (e) { if (keepOn && path === 'step' && waits(e)) setKept({ job: id, body, tries: 0 }); else show(say(e), 'err'); } finally { setBusy(false); } };
  const pic = async () => { if (busy) return; setBusy(true); try { const [url] = await photosUp('camera', 1); if (url) { await call('POST', `/shop-jobs/${encodeURIComponent(id)}/photo`, { photo: url }); setShot({ at: j.state, url }); } } catch (e) { show(say(e), 'err'); } finally { setBusy(false); } };
  const step = NEXT[j.state]!, door = j.state === 'at_door', hand = j.state === 'taken' && !!j.needs?.handover, payNow = !!j.cashPaise && step.to === (j.cashAt ?? 'delivered'), atCounter = !!j.to?.counter, noCode = j.needs?.door === false && !atCounter, neighbourOk = j.home?.neighbour === 'yes' || atCounter || noCode || !!j.codeFree, mustPhoto = door && !!j.needsPhoto && !j.codeFree && j.home?.neighbour !== 'yes' && !j.photoThere && shot?.at !== 'at_door', to = j.state === 'taken' || j.state === 'going_back' ? j.fromAt : j.toAt, h = homeNow(j.home, j.cashPaise, now, jobs?.rings ?? 2), w = wishLines(j.to?.wishes);
  const go = () => { if (mustPhoto || (door && j.proof?.photo && !j.proof.done.includes('drop'))) return show($t(K + 'photo_must', 'Take a photo of the hand-over first.'), 'err'); if (hand && !/^\d{4}$/.test(code)) return show(j.work === 'parcels' ? $t('app.shop.parcelProof.code_need', "Type the sender's 4 digits.") : $t(K + 'hand_need', "Type the store's 4 digits."), 'err'); if (door && !neighbourOk && !/^\d{4}$/.test(code)) return show($t(K + 'code_need', "Type the buyer's 4 digits."), 'err'); if (payNow && !cash) return show($t(K + 'cash_need', 'Take the cash first.'), 'err'); act('step', { to: step.to, ...(hand || (door && !neighbourOk) ? { code } : {}), ...(payNow ? { cashPaise: j.cashPaise } : {}) }); };
  return <Screen><Header title={title} sub={j.dueAt ? $t(K + 'by', 'by {t}').replace('{t}', time(j.dueAt)) : undefined} /><OfflinePill style={{ marginHorizontal: 20, marginBottom: 8 }} label={$t('app.shop.driver.offline', 'Offline · showing the last list')} />
    {j.number ? <OrderNumber number={j.number} /> : null}{j.times ? <OrderTimes times={j.times} names={timeNames()} style={gap} /> : null}
    <Card style={gap}><Row icon="shop" title={j.from} sub={j.fromAddress} /><Row icon="pin" title={j.to?.name || j.area} sub={j.to?.address} />
      {j.street ? <Row icon="people" title={$t(K + 'street', 'Street run {r}').replace('{r}', j.street.run)} sub={$t(K + 'street_sub', 'Orders so far: {n}, close together. Jobs with this name go in one trip.').replace('{n}', String(j.street.orders))} /> : null}
      <Row icon="layers" title={j.packets === 1 ? $t(K + 'packet', '1 packet') : $t(K + 'packets', '{n} packets').replace('{n}', String(j.packets))} sub={j.cashPaise ? $t(K + 'collect', 'Collect {a} in cash').replace('{a}', rupeeText(j.cashPaise)) : $t(K + 'no_cash', 'Nothing to collect')} />
      {to ? <WayButton to={{ ...to, name: j.state === 'taken' || j.state === 'going_back' ? j.from : j.area }} title={$t(K + 'way', 'Show me the way')} /> : null}</Card>
    {w.length ? <Card style={gap}><Text style={T.h3}>{$t(K + 'wishes', 'The buyer asks')}</Text>{w.map(x => <Text key={x} style={[T.body, { marginTop: 4 }]}>{x}</Text>)}</Card> : null}
    {j.to?.note ? <Card style={gap}><Text style={T.body}>{j.to.note}</Text></Card> : null}
    {hand ? <Card style={gap}><Field label={j.work === 'parcels' ? $t('app.shop.parcelProof.code', "The sender's code") : $t(K + 'hand', "The store's code")} value={code} onChangeText={v => setCode(v.replace(/\D/g, '').slice(0, 4))} keyboardType="number-pad" maxLength={4} /><Text style={T.small}>{j.work === 'parcels' ? $t('app.shop.parcelProof.code_why', 'They read it on their page of this parcel. So you take the right one.') : $t(K + 'hand_why', 'They read it on their page of this order. So you take the right packet.')}</Text></Card> : null}
    {door || payNow ? <Card style={gap}>{!door ? null : noCode ? <Text style={T.body}>{$t(K + 'door_free', 'No code needed for this order.')}</Text> : atCounter ? <Text style={T.body}>{$t(K + 'at_counter', 'Hand it over at the counter and give the receipt to the sender. No code needed.')}</Text> : j.codeFree ? <Text style={T.body}>{$t(K + 'code_free', 'The buyer has it, or our team allowed it. No code needed.')}</Text> : neighbourOk ? <Text style={T.body}>{$t(K + 'neighbour_yes', 'The buyer said yes: a neighbour may take it. No code needed.')}</Text>
      : <><Field label={$t(K + 'code', "The buyer's delivery code")} value={code} onChangeText={v => setCode(v.replace(/\D/g, '').slice(0, 4))} keyboardType="number-pad" maxLength={4} /><DoorScan onCode={setCode} /></>}
      {payNow ? <Row icon="cash" title={$t(K + 'took', 'I took {a}').replace('{a}', rupeeText(j.cashPaise))} right={<Toggle value={cash} onChange={setCash} label={$t(K + 'took_label', 'Cash taken')} />} /> : null}</Card> : null}
    {(photoOn && ['stores', 'food'].includes(j.work) && ['taken', 'picked', 'at_door'].includes(j.state)) || (door && j.needsPhoto) ? <Card style={gap}><Text style={T.body}>{door && j.needsPhoto ? $t(K + 'photo_proof', 'No code is asked here, so a photo of the hand-over is needed.') : door ? $t(K + 'photo_door', 'A photo at the door helps if somebody asks later.') : $t(K + 'photo_pick', 'A photo of the closed packet helps if something is missing later.')}</Text>
      <View style={[wrap, { marginTop: S.sm, alignItems: 'center' }]}>{shot?.at === j.state ? <Pic uri={shot.url} size={72} label={$t(K + 'photo_mine', 'Your photo')} /> : null}<Btn small kind="ghost" icon="camera" title={shot?.at === j.state ? $t(K + 'photo_more', 'Take another one') : $t(K + 'photo_take', 'Take a photo')} disabled={busy} onPress={pic} /></View></Card> : null}
    {j.proof && (j.state === 'taken' || door) ? <ParcelProof key={j.state} id={id} stage={door ? 'drop' : 'pick'} proof={j.proof} show={show} again={loadJobs} /> : null}
    {kept ? <Card style={gap}><Text style={T.h3} accessibilityLiveRegion="polite">{$t(K + 'kept', 'Not sent yet')}</Text><Text style={T.body}>{stay(kept.body) ? $t(K + 'kept_stay', 'The network is weak. Keep this page open and stay here until it is sent.') : $t(K + 'kept_go', 'The network is weak. Keep this page open, we send it by itself.')}</Text><View style={{ alignItems: 'flex-start', marginTop: S.sm }}><Chip label={$t(K + 'kept_stop', "Don't send it")} onPress={() => setKept(null)} /></View></Card> : null}
    <Btn title={busy ? $t(K + 'wait', 'One moment…') : $t(K + 'step_' + step.to, step.name)} disabled={busy || !!kept} onPress={go} />
    {door && !atCounter && failOn ? <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'fail_q', 'Can’t deliver it?')}</Text>
      <View style={[wrap, { marginTop: S.sm }]}>{FAIL.map(([k, n]) => <Chip key={k} label={$t(K + 'fail_' + k, n)} active={fail === k} onPress={() => setFail(k)} />)}</View>
      {fail !== 'nobody' ? <><Field label={fail === 'other' ? $t(K + 'fail_note_must', 'What happened?') : $t(K + 'fail_note', 'A few words (optional)')} value={note} onChangeText={setNote} maxLength={200} /><Text style={T.small}>{$t(K + 'fail_seen', 'The store and the buyer read this.')}</Text>
        <Btn small kind="ghost" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t(K + 'back', 'Take it back')} disabled={busy || (fail === 'other' && note.trim().length < 3)} onPress={() => act('nobody', { do: 'back', why: fail, note: note.trim() })} /></> : null}</Card> : null}
    {door && !atCounter && (!failOn || fail === 'nobody') ? <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'nobody', 'Nobody at home?')}</Text>
      <Text style={[T.small, { marginVertical: 4 }]}>{h.wait == null ? $t(K + 'nobody_note', 'Ring in the app first. The buyer gets a notice each time.') : h.wait > 0 ? $t(K + 'wait_left', 'Rang {n} times. Wait {t} more.').replace('{n}', String(h.rings)).replace('{t}', clock(h.wait)) : $t(K + 'wait_over', 'Rang {n} times. You waited long enough.').replace('{n}', String(h.rings))}</Text>
      {h.neighbour === 'asked' ? <Text style={T.small}>{$t(K + 'neighbour_asked', 'We asked the buyer about a neighbour. No answer yet.')}</Text> : h.neighbour === 'no' ? <Text style={T.small}>{$t(K + 'neighbour_no', "The buyer said no. Don't leave it with a neighbour.")}</Text> : null}
      <View style={[wrap, { marginTop: S.sm }]}><Btn small kind="ghost" title={h.canRing ? $t(K + 'ring', 'Ring the buyer') : $t(K + 'ring_again', 'Ring again in {s} s').replace('{s}', String(h.again))} disabled={busy || !h.canRing} onPress={() => act('nobody', { do: 'ring' })} />
        {h.canNeighbour ? <Btn small kind="ghost" title={$t(K + 'neighbour', 'Ask about a neighbour')} disabled={busy} onPress={() => act('nobody', { do: 'neighbour' })} /> : null}
        <Btn small kind="ghost" title={$t(K + 'back', 'Take it back')} disabled={busy || !h.canBack} onPress={() => act('nobody', failOn ? { do: 'back', why: 'nobody' } : { do: 'back' })} /></View></Card> : null}
    {['taken', 'picked'].includes(j.state) ? <Card style={{ marginTop: S.md }}><Row icon="clock" title={$t(K + 'late', 'I am running late')} onPress={() => setLate(!late)} />
      {late ? <><View style={[wrap, gap]}>{Object.entries(WHY).map(([k, n]) => <Chip key={k} label={$t(K + 'why_' + k, n)} active={why === k} onPress={() => setWhy(k)} />)}</View><View style={wrap}>{[10, 20, 30, 60].map(m => <Btn key={m} small kind="ghost" title={$t(K + 'in_min', 'In {n} min').replace('{n}', String(m))} disabled={busy} onPress={() => act('late', { minutes: m, why }).then(ok => { if (ok) { setLate(false); show($t(K + 'told', 'The buyer knows')); } })} />)}</View></> : null}
      {j.state === 'taken' ? <Row icon="undo" title={$t(K + 'release', "I can't do this one")} sub={$t(K + 'release_sub', 'Another driver gets it')} onPress={() => act('release', {}).then(ok => { if (ok) navigation.navigate('DriverWork'); })} /> : null}</Card> : null}
    <Card style={{ marginTop: S.md }}><Row icon="shield" tint={C.danger} title={$t(K + 'safety', 'Safety')} sub={$t(K + 'safety_sub', '112, your person, our staff')} onPress={() => navigation.navigate('DriverSafety', { jobId: j.id })} /></Card>{toast}</Screen>;
}

// ------------------------------------------------------------------ the money of the day
const COST: [string, string][] = [['fuel', 'Fuel'], ['repair', 'Repair'], ['other', 'Other']];
export function DriverDay({ navigation }: any) {
  const on = useDriverOn(), account = useSession(s => s.activeId); const [back, setBack] = useState(0), [d, setD] = useState<Day | null>(null), [err, setErr] = useState<string | null>(null), [what, setWhat] = useState('fuel'), [sum, setSum] = useState(''), [busy, setBusy] = useState(false); const { toast, show } = useToast(); const n = useRef(0);
  const at = Date.now() - back * 86_400_000, key = new Date(at + 19_800_000).toISOString().slice(0, 10);
  const load = () => { const k = ++n.current; setErr(null); call<Day>('GET', `/me/driver/day?day=${key}`).then(v => { if (k === n.current) setD(v); }).catch(e => { if (k === n.current) setErr(say(e)); }); };
  useEffect(() => { setD(null); load(); return () => { n.current++; }; }, [key, account]);
  const add = async () => { const p = rupees(sum); if (!p) return show($t(K + 'sum_bad', 'Type an amount, for example 250.'), 'err'); if (busy) return; setBusy(true); try { await call('POST', '/me/driver/cost', { what, paise: p }); setSum(''); load(); } catch (e) { show(say(e), 'err'); } finally { setBusy(false); } };
  const spent = (d?.costs ?? []).reduce((a, c) => a + c.paise, 0);
  return <Screen><Header title={$t(K + 'day_title', "Day's money")} sub={back ? day(at) : $t(K + 'today', 'Today')} />
    <View style={[wrap, gap]}>{[0, 1, 2, 3, 4, 5, 6].map(b => <Chip key={b} label={b === 0 ? $t(K + 'today', 'Today') : date(new Date(Date.now() - b * 86_400_000), { weekday: 'short', day: 'numeric' })} active={back === b} onPress={() => setBack(b)} />)}</View>
    {!d ? <LoadState loading={!err} err={err} onRetry={load} /> : <>
      {d.more ? <MyDay m={d.more} today={back === 0} show={show} again={load} navigation={navigation} /> : null}
      {d.payPaise == null ? null : <MoneyTop who="driver day" label={$t(K + 'earned', 'You earned')} amount={rupeeText(d.payPaise)} style={gap}><></></MoneyTop>}
      <Card style={gap}>{WORKS.filter(([k]) => d.trips[k]).map(([k, name]) => <Row key={k} icon={k === 'stores' ? 'shop' : k === 'rides' ? 'user' : 'layers'} title={$t(K + 'work_' + k, name)} right={<Text style={T.h3}>{d.trips[k]}</Text>} />)}
        {Object.keys(d.trips).length ? null : <Text style={T.small}>{$t(K + 'no_trips', 'No trips on this day.')}</Text>}
        {d.back ? <Row icon="undo" title={$t(K + 'came_back', 'Taken back to the store')} right={<Text style={T.h3}>{d.back}</Text>} /> : null}
        <Row icon="cash" title={$t(K + 'to_hand', 'Cash to hand over')} right={<Text style={T.h3}>{rupeeText(cashLeft(d))}</Text>} />
        {d.cashStore ? <Row icon="shop" title={$t(K + 'to_store', 'Cash for your store')} right={<Text style={T.h3}>{rupeeText(d.cashStore)}</Text>} /> : null}
        <Row onPress={() => navigation.navigate('ShopDriverMoney')} icon="wallet" title={$t(K + 'earned', 'You earned')} right={<Text style={T.h3}>{d.payPaise == null ? $t(K + 'not_set', 'Not set') : rupeeText(d.payPaise)}</Text>} />
        <Row icon="clock" title={$t(K + 'hours', 'Hours')} sub={$t(K + 'week', '7 days: {h}').replace('{h}', hours(d.weekMinutes))} right={<Text style={T.h3}>{hours(d.minutes)}</Text>} /></Card>
      {d.lift ? <Card style={gap}><Text style={T.h3}>{$t('app.lift.d.title', 'Lifts')}</Text><Row icon="pin" title={$t('app.lift.d.rode', 'People taken')} sub={`${d.lift.km} km`} right={<Text style={T.h3}>{d.lift.lifts}</Text>} />{d.lift.parcels ? <Row icon="layers" title={$t('app.lift.d.parcels', 'Parcels')} right={<Text style={T.h3}>{d.lift.parcels}</Text>} /> : null}
        <Row icon="cash" title={$t('app.lift.d.paid', 'Paid to you')} sub={d.lift.feePaise ? $t('app.lift.d.fee_day', 'LoopVib’s fee {a}').replace('{a}', rupeeText(d.lift.feePaise)) : undefined} right={<Text style={T.h3}>{rupeeText(d.lift.pricePaise)}</Text>} />{d.lift.items.map(o => <Row key={o.id} icon="check" title={arrows(`${o.from} → ${o.to}`)} sub={`${time(o.at)}, ${o.number}`} right={<Text style={T.small}>{o.pricePaise == null ? '' : rupeeText(o.pricePaise)}</Text>} onPress={() => navigation.navigate('LiftJob', { id: o.id })} />)}</Card> : null}
      <Card style={gap}><Text style={T.h3}>{$t(K + 'costs', 'Fuel and repairs')}</Text><Text style={T.small}>{spent ? $t(K + 'spent', 'Spent: {a}').replace('{a}', rupeeText(spent)) : $t(K + 'costs_note', 'For your own count. Nobody else sees it.')}</Text>
        {d.costs.map((c, i) => <Row key={i} icon="bolt" title={$t(K + 'cost_' + c.what, COST.find(x => x[0] === c.what)?.[1] ?? c.what)} sub={time(c.at)} right={<Text style={T.body}>{rupeeText(c.paise)}</Text>} />)}
        {back === 0 && on ? <><View style={[wrap, { marginVertical: S.sm }]}>{COST.map(([k, name]) => <Chip key={k} label={$t(K + 'cost_' + k, name)} active={what === k} onPress={() => setWhat(k)} />)}</View><Field label={$t(K + 'amount', 'Amount in rupees')} value={sum} onChangeText={setSum} keyboardType="decimal-pad" maxLength={10} /><Btn small title={$t(K + 'add', 'Add')} disabled={busy} onPress={add} /></> : null}</Card>
      {d.jobs.length ? <Card><Text style={T.h3}>{$t(K + 'trips', 'Trips')}</Text>{d.jobs.map(j => <Row key={j.id} icon={j.state === 'delivered' ? 'check' : 'undo'} title={arrows(`${j.from} → ${j.area}`)} sub={`${time(j.at)}, ${$t(K + 'state_' + j.state, STATE[j.state])}`} right={j.cashPaise ? <Text style={T.small}>{rupeeText(j.cashPaise)}</Text> : undefined} />)}<View style={gap}><PaperFiles path={`/me/driver/day/file?day=${key}`} name={`deliveries-${key}`} show={show} /></View></Card> : null}</>}{toast}</Screen>;
}

/** Goal, what is left, reminders (driverMyDay). Amounts of other apps are typed in. */
function MyDay({ m, today, show, again, navigation }: { m: More; today: boolean; show: (t: string, k?: 'err') => void; again: () => void; navigation: any }) {
  const [edit, setEdit] = useState<'' | 'goal' | 'income'>(''), [sum, setSum] = useState(''), [busy, setBusy] = useState(false);
  const save = async () => { const p = rupees(sum); if (!p) return show($t(K + 'sum_bad', 'Type an amount, for example 250.'), 'err'); if (busy) return; setBusy(true); try { await call(edit === 'goal' ? 'PUT' : 'POST', `/me/driver/${edit}`, { paise: p }); setEdit(''); setSum(''); again(); } catch (e) { show(say(e), 'err'); } finally { setBusy(false); } };
  return <>{today ? <Card style={gap}><Text style={T.h3}>{$t(K + 'goal', 'My goal today')}</Text>{m.goal ? <><Text style={[T.body, { marginVertical: 6 }]}>{$t(K + 'goal_of', '{a} of {b}').replace('{a}', rupeeText(m.earned)).replace('{b}', rupeeText(m.goal))}</Text><Bar pct={Math.round(goalPart(m) * 100)} /></> : <Text style={T.small}>{$t(K + 'goal_none', 'No goal yet. Only you see it.')}</Text>}
      {m.busy ? <Text style={[T.small, { marginTop: 6 }]}>{$t(K + 'busy', 'Usually busy near you from {a} to {b}').replace('{a}', hourWord(m.busy[0])).replace('{b}', hourWord(m.busy[1]))}</Text> : null}
      {edit ? <><Field label={edit === 'goal' ? $t(K + 'goal', 'My goal today') : $t(K + 'income_sum', 'Earned in another app, in rupees')} value={sum} onChangeText={setSum} keyboardType="decimal-pad" maxLength={10} /><View style={wrap}><Btn small title={$t(K + 'save', 'Save')} disabled={busy} onPress={save} /><Btn small kind="ghost" title={$t(K + 'not_now', 'Not now')} onPress={() => { setEdit(''); setSum(''); }} /></View></>
        : <View style={[wrap, { marginTop: S.sm }]}><Btn small kind="ghost" title={m.goal ? $t(K + 'goal_change', 'Change my goal') : $t(K + 'goal_set', 'Set a goal')} onPress={() => setEdit('goal')} /><Btn small kind="ghost" title={$t(K + 'income', 'Add what I earned')} onPress={() => setEdit('income')} /></View>}</Card> : null}
    {m.known ? <Card style={gap}><Row icon="wallet" title={$t(K + 'left', 'What stays with me')} sub={m.typed ? $t(K + 'typed', '{a} typed in by you').replace('{a}', rupeeText(m.typed)) : undefined} right={<Text style={T.h3}>{m.left < 0 ? `-${rupeeText(-m.left)}` : rupeeText(m.left)}</Text>} /></Card> : null}
    {m.remind.length ? <Card style={gap}><Text style={T.h3}>{$t(K + 'remind', 'Remind me')}</Text>{m.remind.map((r, i) => r.kind === 'paper' ? <Row key={i} icon="book" title={$t(K + 'paper_ends', '{p} ends on {d}').replace('{p}', PAPER[r.paper]?.name ?? r.paper).replace('{d}', day(r.until))} sub={$t(K + 'paper_add', 'Add the new paper')} onPress={() => navigation.navigate('DriverJoin')} />
      : <Row key={i} icon="clock" title={$t(K + 'break', '{n} hours on duty').replace('{n}', String(r.hours))} sub={$t(K + 'break_sub', 'Time for water and a short rest')} />)}</Card> : null}</>;
}

/** A card to show at a gate: who this is and which papers LoopVib staff accepted. No number and no picture of a paper. */
export function DriverCard({ navigation }: any) {
  const { on, me, err, load } = useMe(navigation), aids = useAids(), name = useSession(s => s.accounts.find(a => a.id === s.activeId)?.name ?? ''); const title = $t(K + 'card', 'My papers card');
  if (!on || !aids) return <Off title={title} />; if (!me) return <Screen><Header title={title} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  return <Screen><Header title={title} /><Card style={gap}><Text style={T.h1}>{name}</Text><Text style={T.body}>{[WHEEL(me.vehicle), me.town].filter(Boolean).join(', ')}</Text><View style={{ marginTop: S.sm, alignSelf: 'flex-start' }}><Tag label={me.state === 'open' ? $t(K + 'card_ok', 'Drives with LoopVib') : $t(K + 'card_no', 'Not driving now')} /></View></Card>
    <Card>{me.papers.filter(p => p.kind !== 'bank').map(p => <Row key={p.kind} icon={p.state === 'accepted' || p.state === 'renewing' ? 'check' : 'clock'} title={PAPER[p.kind]?.name ?? p.kind} sub={p.state === 'accepted' || p.state === 'renewing' ? (p.until ? $t(K + 'card_until', 'Checked. Ends on {d}').replace('{d}', day(p.until)) : $t(K + 'card_checked', 'Checked')) : $t(K + 'card_open', 'Not checked')} />)}</Card>
    <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'card_note', 'This card does not replace your licence. Carry the real papers.')}</Text></Screen>;
}

// ------------------------------------------------------------------ safety
export function DriverSafety({ navigation, route }: any) {
  const jobId: string | undefined = route?.params?.jobId; const [helper, setHelper] = useState<Me['helper'] | undefined>(undefined), [noHelper, setNoHelper] = useState<string | null>(null), [kind, setKind] = useState<'accident' | 'wrong' | ''>(''), [note, setNote] = useState(''), [busy, setBusy] = useState(false), [sent, setSent] = useState(false); const { toast, show } = useToast();
  const findHelper = useCallback(() => { setNoHelper(null); call<Me>('GET', '/me/driver').then(m => setHelper(m.helper ?? null)).catch(e => setNoHelper(say(e))); }, []); useEffect(findHelper, [findHelper]);
  const ring = (no: string) => Linking.openURL(tel(no)).catch(() => show($t(K + 'no_call', "This device can't place a call. Dial the number from a phone."), 'err'));
  const tellThem = async () => { if (!helper || busy) return; setBusy(true); try { const at = await here(true); const text = encodeURIComponent(helpText(kind || 'place', at ? mapLink(at.lat, at.lng) : '')); await Linking.openURL(`sms:${helper.phone}${Platform.OS === 'ios' ? '&' : '?'}body=${text}`); } catch { show($t(K + 'no_sms', "This device can't write a message. Call them."), 'err'); } finally { setBusy(false); } };
  const send = async () => { if (!kind || busy) return; setBusy(true); try { await call('POST', '/me/driver/help', { kind, note: note.trim(), ...(jobId ? { jobId } : {}) }); setSent(true); } catch (e) { show(say(e), 'err'); } finally { setBusy(false); } };
  const help = useHelpOn();
  return <Screen><Header title={$t(K + 'safety', 'Safety')} sub={$t(K + 'safety_always', 'Works always, also without a plan')} />
    {help ? <Card style={gap}><Row icon="live" tint={C.danger} title={$t(K + 'help_now', 'Help in danger, or the bike broke down')} sub={$t(K + 'help_now_sub', 'Tell my trusted people, drivers near me and our team')} onPress={() => navigation.navigate('HelpNow')} /></Card> : null}
    <Btn icon="shield" title={$t(K + 'call112', 'Call 112')} onPress={() => ring('112')} /><Text style={[T.small, { marginTop: 6, marginBottom: S.md }]}>{$t(K + 'call112_note', 'In danger, call 112 first. LoopVib is not an emergency service.')}</Text>
    <Card style={gap}><Text style={T.h3}>{$t(K + 'my_person', 'My person')}</Text>{helper ? <><Row icon="user" title={helper.name} sub={helper.phone} onPress={() => ring(helper.phone)} /><Btn small kind="ghost" style={{ alignSelf: 'flex-start' }} title={$t(K + 'tell_place', 'Send them my place')} disabled={busy} onPress={tellThem} /><Text style={[T.small, { marginTop: 4 }]}>{$t(K + 'tell_note', 'Your phone writes the message. You send it.')}</Text></> : helper === undefined ? <LoadState loading={!noHelper} err={noHelper} onRetry={findHelper} /> : <Text style={T.small}>{$t(K + 'no_person', 'Nobody is saved. Add someone on My papers and places.')}</Text>}</Card>
    <Card><Text style={T.h3}>{$t(K + 'staff', 'Tell LoopVib staff')}</Text>{sent ? <Text style={[T.body, { marginTop: 4 }]}>{$t(K + 'staff_sent', 'Sent. Staff see it first in their list. In danger, call 112.')}</Text> : <>
      <View style={[wrap, { marginVertical: S.sm }]}><Chip label={$t(K + 'accident', 'I had an accident')} active={kind === 'accident'} onPress={() => setKind('accident')} /><Chip label={$t(K + 'wrong', 'Something feels wrong')} active={kind === 'wrong'} onPress={() => setKind('wrong')} /></View>
      <Field label={$t(K + 'what', 'What happened (optional)')} value={note} onChangeText={setNote} maxLength={500} multiline /><Btn small title={busy ? $t(K + 'sending', 'Sending…') : $t(K + 'send_staff', 'Send')} disabled={busy || !kind} onPress={send} /></>}</Card>{toast}</Screen>;
}

// ------------------------------------------------------------------ the bar while the place is shared
export function DriverPlaceHost() {
  const lift = useLiftOn(), lw = useLiftWork(), [now, setNow] = useState(Date.now());
  const shopMap = useMapOn(), on = shopMap || lift, of = useSession(s => s.activeId), d = useDrive(), top = useSafeAreaInsets().top; const ids = [...(shopMap && d.of === of ? (d.jobs?.running ?? []).map(j => `/shop-jobs/${encodeURIComponent(j.id)}/place`) : []), ...(lw.of === of ? sharing(lw.work, now).map(i => `/lift/orders/${encodeURIComponent(i)}/place`) : [])].join(','); const [sends, setSends] = useState(false);
  useEffect(() => { if (shopMap && of) wake(); if (lift && of) wakeLift(); }, [shopMap, lift, of]);
  useEffect(() => { if (!lift || !lw.work?.running.length) return; const t = setInterval(() => setNow(Date.now()), 60_000); return () => clearInterval(t); }, [lift, !!lw.work?.running.length]);
  useEffect(() => { setSends(false); if (!on || !ids) return; let busy = false, live = true;
    const send = async () => { if (busy || AppState.currentState !== 'active') return; busy = true;
      try { const at: At | null = await here(); if (!at || !live) { if (live) setSends(false); return; } let any = false; for (const id of ids.split(',')) { const r = await call<{ live: boolean }>('PUT', id, at).catch(() => null); if (r?.live) any = true; } if (live) setSends(any); } finally { busy = false; } };
    send(); const t = setInterval(send, 20_000); const a = AppState.addEventListener('change', s => { if (s === 'active') send(); }); return () => { live = false; clearInterval(t); a.remove(); }; }, [on, ids]);
  if (!on || !ids || !sends) return null;
  return <View pointerEvents="none" style={{ position: 'absolute', left: 0, right: 0, top: top + 62, alignItems: 'center' }}><View style={{ backgroundColor: '#6a4dff', borderRadius: 22, paddingHorizontal: vsp(14), paddingVertical: vsp(6), maxWidth: '94%' }}><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(13) }}>{ids.includes('/lift/') ? $t('app.lift.d.bar', 'They see your place until this order ends') : $t(K + 'bar', 'The buyer sees your place until this is delivered')}</Text></View></View>;
}
/** Opened without the id it shows (old link, stale back stack): says so with a way back, never loads for ever. */
export const DriverJob = withParams(DriverJobBody, ['id'], 'Delivery job');
