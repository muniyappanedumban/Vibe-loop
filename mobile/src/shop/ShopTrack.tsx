// Where my order is (server shop_drivers.track; shop, shopDrivers; the map also shopLiveMap, all OFF). The driver's place is only here while they bring it.
import React, { useCallback, useEffect, useState } from 'react';
import { AppState, Text, View } from 'react-native';
import { Map } from '../chat/LiveLocation';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, useToast } from '../components/UI';
import { call } from '../lib/api';
import { rupeeText } from '../lib/applyFee';
import { t as $t, useConfig, useSwitch } from '../lib/config';
import { C, S, T } from '../theme/tokens';
import { TrackLinks } from './TrackLinks';
import { StepsCard } from './DoorSteps';
import { BUYER, WHY, WISH, far, wishLines, type Track, type Wishes } from './driver';
import { clockTime } from '../lib/locale';

const K = 'app.shop.Track.';
const time = (t: number) => clockTime(new Date(t));
const EMPTY: Wishes = { leave: false, noBell: false, call: false, noBag: false, landmark: '' };
export function ShopTrack({ route }: any) {
  const openBox = useSwitch('shopOpenBox');
  const ref: string = route?.params?.id ?? ''; const [d, setD] = useState<Track | null>(null), [err, setErr] = useState<string | null>(null), [edit, setEdit] = useState<Wishes | null>(null), [busy, setBusy] = useState(false), [tall, setTall] = useState(false); const { toast, show } = useToast(); const thanks = useConfig(c => (c.cfg.features as any).shopDriverTips === true); const [tipped, setTipped] = useState(false); const [tips, setTips] = useState<number[]>([]); useEffect(() => { if (thanks && d?.state === 'delivered' && d.driver) call<{ choices: number[]; done: boolean }>('GET', `/shop/jobs/${encodeURIComponent(ref)}/tip`).then(v => { setTips(v.choices); setTipped(v.done); }).catch(() => {}); }, [thanks, d?.state, ref]); const url = `/shop-jobs/of/${encodeURIComponent(ref)}`;
  const load = useCallback(() => { if (AppState.currentState !== 'active') return; call<Track>('GET', url).then(v => { setD(v); setErr(null); }).catch(e => setErr(e?.message ?? 'Try again')); }, [url]);
  const over = !!d && ['delivered', 'came_back', 'cancelled'].includes(d.state);
  useEffect(() => { setD(null); load(); }, [load]); useEffect(() => { if (over) return; const t = setInterval(load, 15_000); const a = AppState.addEventListener('change', s => { if (s === 'active') load(); }); return () => { clearInterval(t); a.remove(); }; }, [load, over]);
  const title = $t(K + 'title', 'Where my order is'); if (!d) return <Screen><Header title={title} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  const act = async (f: () => Promise<any>) => { if (busy) return; setBusy(true); try { await f(); load(); return true; } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const open = ['open', 'taken', 'picked'].includes(d.state), w = wishLines(d.wishes);
  return <Screen><Header title={title} sub={d.from} />
    <Card style={{ marginBottom: S.sm }}><Text style={T.h2} accessibilityLiveRegion="polite">{d.minutes != null ? (d.to === 'store' ? $t(K + 'at_store', 'At the store in about {n} minutes') : $t(K + 'about', 'About {n} minutes')).replace('{n}', String(d.minutes)) : $t(K + 'state_' + d.state, BUYER[d.state])}</Text>
      <Text style={T.small}>{[d.minutes != null ? $t(K + 'state_' + d.state, BUYER[d.state]) : '', d.metres != null ? $t(K + 'away', '{d} away').replace('{d}', far(d.metres)!) : '', d.dueAt && open ? (d.late ? $t(K + 'late', 'later than {t}') : $t(K + 'by', 'by {t}')).replace('{t}', time(d.dueAt)) : ''].filter(Boolean).join(', ')}</Text>
      {d.live && d.map ? <View style={{ marginTop: S.sm }}><Map at={d.live} you={d.to === 'store' ? d.store : d.home} youName={d.to === 'store' ? $t(K + 'store', 'Store') : $t(K + 'home', 'Home')} bg={d.map} letter={(d.driver?.name ?? '?').charAt(0).toUpperCase()} tall={tall} /><Btn small kind="ghost" style={{ alignSelf: 'flex-start', marginTop: 6 }} title={tall ? $t(K + 'smaller', 'Smaller map') : $t(K + 'bigger', 'Bigger map')} onPress={() => setTall(!tall)} /><Text style={T.small}>{$t(K + 'seen', 'Updated {t}. Gone when it is delivered.').replace('{t}', time(d.live.at))}</Text></View> : null}
      {d.driver ? <><Row icon="user" title={d.driver.name} sub={d.driver.vehicle === 'four' ? $t('app.shop.Driver.four', 'Car or van') : d.driver.vehicle === 'three' ? $t(K + 'three', 'Three-wheeler') : $t(K + 'two', 'Two-wheeler')} />{d.driver.speaks?.length ? <Text style={T.small}>{$t(K + 'speaks', 'Speaks {l}').replace('{l}', d.driver.speaks.join(', '))}</Text> : null}</> : null}</Card>
    {d.code ? <Card style={{ marginBottom: S.sm }}><Text style={T.small}>{$t(K + 'code', 'Your delivery code. Say it only when you hold the order.')}</Text><Text style={[T.h1, { letterSpacing: 6 }]} accessibilityLabel={d.code.split('').join(' ')}>{d.code}</Text>{d.cashPaise ? <Text style={T.small}>{$t(K + 'cash', 'Keep {a} ready').replace('{a}', rupeeText(d.cashPaise))}</Text> : null}</Card> : null}
    <StepsCard of={ref} state={d.state} code={d.code} act={act} busy={busy} got={d.got} />
    {d.neighbour === 'asked' ? <Card style={{ marginBottom: S.sm }}><Text style={T.h3}>{$t(K + 'neighbour', 'Leave it with a neighbour?')}</Text><Text style={T.small}>{$t(K + 'neighbour_note', 'Your driver is at the door and nobody answers.')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}><Btn small title={$t(K + 'yes', 'Yes')} disabled={busy} onPress={() => act(() => call('POST', `${url}/neighbour`, { yes: true }))} /><Btn small kind="ghost" title={$t(K + 'no', 'No')} disabled={busy} onPress={() => act(() => call('POST', `${url}/neighbour`, { yes: false }))} /></View></Card> : null}
    {open && d.wishes ? <Card style={{ marginBottom: S.sm }}><Text style={T.h3}>{$t(K + 'how', 'How to deliver')}</Text>
      {edit ? <><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginVertical: S.sm }}>{WISH.filter(([k]) => k !== 'openBox' || openBox).map(([k, n]) => <Chip key={k} label={$t(K + 'wish_' + k, n)} active={edit[k]} onPress={() => setEdit({ ...edit, [k]: !edit[k] })} />)}</View><Field label={$t(K + 'landmark', 'Gate code or something to look for')} value={edit.landmark} onChangeText={v => setEdit({ ...edit, landmark: v })} maxLength={120} /><Btn small title={$t(K + 'save', 'Save')} disabled={busy} onPress={() => act(() => call('PUT', `${url}/wishes`, edit)).then(ok => { if (ok) setEdit(null); })} /></>
        : <>{w.length ? w.map(x => <Text key={x} style={T.body}>{x}</Text>) : <Text style={T.small}>{$t(K + 'no_wish', 'Nothing special')}</Text>}<Btn small kind="ghost" style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={$t(K + 'change', 'Change')} onPress={() => setEdit({ ...EMPTY, ...d.wishes })} /></>}</Card> : null}
    {d.state !== 'delivered' && d.state !== 'cancelled' ? <TrackLinks ref_={ref} show={show} /> : null}
    {d.state === 'delivered' && d.driver && thanks && (tips.length || tipped) ? <Card style={{ marginBottom: S.sm }}><Text style={T.h3}>{$t(K + 'thanks', 'Gave {n} a tip?').replace('{n}', d.driver.name)}</Text><Text style={T.small}>{$t(K + 'thanks_note', 'Note it here and they are told. LoopVib takes no money.')}</Text>
      {tipped ? <Text style={[T.body, { marginTop: S.sm }]}>{$t(K + 'thanks_done', 'Thank-you noted')}</Text> : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginTop: S.sm }}>{tips.map(n => <Chip key={n} label={`₹${n}`} onPress={() => act(() => call('POST', `/shop/jobs/${encodeURIComponent(ref)}/tip`, { amount: n * 100 })).then(ok => ok && setTipped(true))} />)}</View>}</Card> : null}
    <Card>{d.steps.map((s, i) => <Row key={i} icon={s.to === 'late' ? 'clock' : 'check'} tint={i === d.steps.length - 1 ? C.violet : C.inkSoft} title={$t(K + 'state_' + s.to, BUYER[s.to] ?? s.to)} sub={[time(s.at), s.why ? $t(K + 'why_' + s.why, WHY[s.why] ?? '') : ''].filter(Boolean).join(', ')} />)}</Card>{toast}</Screen>;
}
