/** vibeloop6 19 Dec evening (liftHourly, liftStops, liftForOther; all OFF): hour packages, extra stops and booking for someone,
 *  on the person's order while it is asking or booked. Prices come from the admin; nothing is charged here. */
import { rupees as rs } from '../lib/locale';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { LocationPicker } from '../components/LocationPicker';
import { Btn, Card, Chip, Field } from '../components/UI';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { wrap } from '../screens/shop/bits';
import { S, T } from '../theme/tokens';

type Pack = { service: string; hours: number; km: number; price: number };
const e = encodeURIComponent;

export function RidesCard({ o, put, run }: { o: any; put: (o: any) => void; run: (f: () => Promise<void>) => void }) {
  const here = (p: string) => o.side !== 'person' || !o.parts || o.parts.includes(p); const hourly = useSwitch('liftHourly') && here('liftHourly'), stops = useSwitch('liftStops') && here('liftStops'), forOther = useSwitch('liftForOther') && here('liftForOther');
  const [packs, setPacks] = useState<Pack[]>([]); const [pick, setPick] = useState(false); const [name, setName] = useState('');
  const open = o.side === 'person' && (o.state === 'asking' || o.state === 'booked');
  useEffect(() => { if (hourly && open && o.state === 'asking' && o.from?.lat != null) call<{ packages: Pack[] }>('GET', `/lift/packages?lat=${o.from.lat}&lng=${o.from.lng}`).then(r => setPacks(r.packages)).catch(() => {}); }, [hourly, open, o.state, o.from?.lat, o.from?.lng]);
  if (!(hourly || stops || forOther) || (!open && !o.package && !o.stops && !o.forName)) return null;
  const all = packs.map((p, i) => ({ ...p, i })).filter(p => p.service === o.service);
  return <Card style={o.side === 'driver' ? { marginTop: S.md } : { marginBottom: S.md }}>
    {o.package ? <Text style={T.body}>{$t('app.lift.pack_on', 'Package: {h} hours, {k} km, {p}').replace('{h}', String(o.package.hours)).replace('{k}', String(o.package.km)).replace('{p}', rs(o.package.price))}</Text>
      : hourly && open && all.length ? <><Text style={[T.h3, { marginBottom: 6 }]}>{$t('app.lift.packs', 'Hour packages')}</Text><View style={wrap}>{all.map(p => <Chip key={p.i} label={`${p.hours} h · ${p.km} km · ${rs(p.price)}`} onPress={() => run(async () => put(await call('POST', `/lift/orders/${e(o.id)}/package`, { i: p.i })))} />)}</View></> : null}
    {stops ? <>{(o.stops ?? []).map((s: any, i: number) => <Text key={i} style={T.body}>{$t('app.lift.stop_n', 'Stop {n}: {a}').replace('{n}', String(i + 1)).replace('{a}', s.name)}</Text>)}
      {open ? <Btn small kind="ghost" icon="pin" title={$t('app.lift.stop_add', 'Add a stop')} onPress={() => setPick(true)} /> : null}
      <LocationPicker visible={pick} current={null} onClose={() => setPick(false)} onPick={p => { setPick(false); if (p?.lat != null && p?.lng != null) run(async () => put(await call('POST', `/lift/orders/${e(o.id)}/stops`, { name: p.place, lat: p.lat, lng: p.lng }))); }} /></> : null}
    {forOther ? o.forName ? <Text style={T.body}>{(o.side === 'driver' ? $t('app.lift.for_pick', '{a} is the one who gets in.') : $t('app.lift.for_on', 'For {a}. Pass the code on to them.')).replace('{a}', o.forName)}</Text>
      : open ? <View style={{ marginTop: S.sm }}><Field label={$t('app.lift.for', 'Booking for someone else? Their first name')} value={name} onChangeText={setName} maxLength={40} /><Btn small title={$t('app.lift.for_go', 'Book for them')} disabled={!name.trim()} onPress={() => run(async () => put(await call('POST', `/lift/orders/${e(o.id)}/for`, { name })))} /></View> : null : null}
  </Card>;
}

/** Busy hours line before booking (liftSurge). */
export function BusyLine({ at, more }: { at?: { lat: number; lng: number } | null; /** what else is drawn from the busy hours that come */ more?: (next?: number[]) => React.ReactNode }) {
  const on = useSwitch('liftSurge'); const [{ pct, next }, setPct] = useState<{ pct: number; next?: number[] }>({ pct: 0 });
  useEffect(() => { if (on && at) call<{ pct: number; next?: number[] }>('GET', `/lift/busy?lat=${at.lat}&lng=${at.lng}`).then(setPct).catch(() => {}); }, [on, at?.lat, at?.lng]);
  return on ? <>{pct ? <Text style={[T.small, { marginVertical: 6 }]}>{$t('app.lift.busy', 'Busy hours: drivers may ask up to {a}% more now.').replace('{a}', String(pct))}</Text> : null}{more?.(next)}</> : null;
}
