/** Planned rides (vibeloop15; rideNewTime, rideRounds, rideHours on the server, all OFF): another time with the other side's yes, how the asking goes on, a driver's weekly hours and which hours have somebody free. */
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { Btn, Card, LoadState } from '../components/UI';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { clockTime, date } from '../lib/locale';
import { HoursEdit } from '../shop/HoursEdit';
import { S, T } from '../theme/tokens';

const e = encodeURIComponent, wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm } as const;
const said = (ms: number) => `${date(ms, { weekday: 'short', day: 'numeric', month: 'short' })}, ${clockTime(ms)}`;
type Q = { id: string; state: string; laterAt: number | null; canTime?: boolean; newTime?: { at: number; mine: boolean }; round?: { n: number; staff: boolean } };

/** Another time. The old one counts until the other side said yes. */
export function NewTime({ o, put, run, busy, When }: { o: Q; put: (o: any) => void; run: (f: () => Promise<void>) => void; busy: boolean; When: React.ComponentType<{ at: number; set: (at: number) => void }> }) {
  const [at, setAt] = useState<number | null>(null); const q = o.newTime; const url = `/lift/orders/${e(o.id)}/time`;
  if (o.round) return <Card style={{ marginTop: S.md }}><Text style={T.body} accessibilityLiveRegion="polite">{o.round.staff ? $t('app.lift.round_staff', 'Nobody said yes yet. Our team looks for a driver now.') : $t('app.lift.round', 'We ask again until somebody says yes.')}</Text><Text style={T.small}>{$t('app.lift.round_note', 'It is not booked until a driver said yes and you chose them.')}</Text></Card>;
  if (q) return <Card style={{ marginTop: S.md }}><Text style={T.h3}>{q.mine ? $t('app.lift.time_asked', 'You asked for another time') : $t('app.lift.time_q', 'Is another time fine?')}</Text><Text style={T.body}>{said(q.at)}</Text><Text style={T.small}>{$t('app.lift.time_note', 'The price stays. Until both agree, the time stays as it is.')}</Text>
    <View style={wrap}>{q.mine ? <Btn small kind="ghost" title={$t('app.lift.time_back', 'Take it back')} disabled={busy} onPress={() => run(async () => put(await call('POST', url, { at: null })))} />
      : <><Btn small title={$t('app.lift.time_yes', 'Yes, this time')} disabled={busy} onPress={() => run(async () => put(await call('POST', `${url}/answer`, { yes: true, at: q.at })))} /><Btn small kind="ghost" title={$t('app.lift.time_no', 'No')} disabled={busy} onPress={() => run(async () => put(await call('POST', `${url}/answer`, { yes: false, at: q.at })))} /></>}</View></Card>;
  if (!o.canTime || !o.laterAt) return null;
  return at === null ? <Btn small kind="ghost" style={{ marginTop: S.md, alignSelf: 'flex-start' }} icon="clock" title={$t('app.lift.time_change', 'Ask for another time')} onPress={() => setAt(o.laterAt)} />
    : <><When at={at} set={setAt} /><View style={wrap}><Btn small title={$t('app.lift.time_send', 'Ask for this time')} disabled={busy || at === o.laterAt} onPress={() => run(async () => { put(await call('POST', url, { at })); setAt(null); })} /><Btn small kind="ghost" title={$t('app.lift.time_leave', 'Leave it')} onPress={() => setAt(null)} /></View></>;
}

/** Hours with some, few or no free drivers on the chosen day. It never holds anybody. */
export function FreeHours({ at, from, service }: { at: number; from: { lat: number; lng: number } | null; service: string }) {
  const on = useSwitch('rideHours'); const [r, setR] = useState<{ hours: { at: number; free: 'some' | 'few' | 'none'; past: boolean }[] } | null>(null); const day = new Date(at + 19_800_000).toISOString().slice(0, 10);
  useEffect(() => { setR(null); if (!on || !from) return; let live = true; call<NonNullable<typeof r>>('GET', `/lift/free-hours?lat=${from.lat}&lng=${from.lng}&service=${service}&day=${day}`).then(v => { if (live) setR(v); }).catch(() => {}); return () => { live = false; }; }, [on, from?.lat, from?.lng, service, day]);
  const list = r?.hours.filter(h => !h.past && h.free !== 'none') ?? []; if (!on || !r) return null;
  return <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t('app.lift.free_hours', 'Hours when drivers near you work')}</Text><Text style={[T.body, { marginTop: 4 }]}>{list.length ? list.map(h => `${clockTime(h.at)}${h.free === 'few' ? ` (${$t('app.lift.free_few', 'few')})` : ''}`).join(', ') : $t('app.lift.free_none', 'Nobody gave hours for this day. You can still ask.')}</Text><Text style={[T.small, { marginTop: 4 }]}>{$t('app.lift.free_note', 'This only helps to choose. A lift is sure when a driver said yes and you chose them.')}</Text></Card>;
}

/** A driver's own weekly hours: planned lifts in them ask also while they are off duty. */
export function DriverHours({ show }: { show: (m: string, k?: any) => void }) {
  const on = useSwitch('rideHours'); const [h, setH] = useState<Record<string, [string, string][]> | null>(null), [open, setOpen] = useState(false), [err, setErr] = useState<string | null>(null), [busy, setBusy] = useState(false);
  const load = () => { setErr(null); call<{ hours: Record<string, [string, string][]> }>('GET', '/lift/driver/hours').then(r => setH(r.hours)).catch(x => setErr(x?.message ?? '')); };
  useEffect(() => { if (on && open && !h) load(); }, [on, open]); if (!on) return null;
  const save = async () => { if (busy) return; setBusy(true); try { setH((await call<{ hours: Record<string, [string, string][]> }>('PUT', '/lift/driver/hours', { hours: h })).hours); show($t('app.lift.hours_saved', 'Your hours are saved')); setOpen(false); } catch (x: any) { show(x?.message ?? '', 'err'); } finally { setBusy(false); } };
  return <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{$t('app.lift.week_hours', 'My weekly hours')}</Text><Text style={T.small}>{$t('app.lift.hours_why', 'Planned lifts in these hours ask you, also when you are off duty. You still say yes or no.')}</Text>
    {!open ? <Btn small kind="ghost" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t('app.lift.hours_open', 'Set my hours')} onPress={() => setOpen(true)} /> : !h ? <LoadState loading={!err} err={err} onRetry={load} /> : <><HoursEdit value={h as any} onChange={v => setH(v as any)} /><Btn small style={{ marginTop: S.sm }} title={$t('app.lift.hours_save', 'Save')} disabled={busy} onPress={save} /></>}</Card>;
}
