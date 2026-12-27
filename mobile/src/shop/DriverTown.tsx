// What a driver can do around their own PIN code, and how a fare is made (server city_driver.py; driverTown, driverCash, OFF). Only what staff set: an empty price isn't shown.
import React, { useCallback, useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { Card, Header, LoadState, Row, Screen, ToggleRow } from '../components/UI';
import { call, useSession } from '../lib/api';
import { rupeeText } from '../lib/applyFee';
import { t as $t, useSwitch } from '../lib/config';
import { S, T } from '../theme/tokens';

const K = 'app.shop.DriverTown.', gap = { marginBottom: S.md } as const;
type Fare = { service: string; start: number; least: number; most: number; minute: number; floor: number; night: { pct: number; from: string; until: string } | null; days: { day: string; name: string; pct: number }[]; waits: { free: number; per: number; most: number } | null };
type Town = { pin: string; town: string; work: { service: string; ok: boolean; why: string | null }[]; fares: Fare[]; duty?: boolean };
const NAME = (s: string): string => (({ bike: $t(K + 'bike', 'Bike lift'), auto: $t(K + 'auto', 'Auto lift'), car: $t(K + 'car', 'Car lift'), way: $t(K + 'on_way', 'Lift on your own way'), parcel: $t(K + 'parcel', 'Parcels'), quick: $t(K + 'quick', 'Quick delivery'), standard: $t(K + 'standard', 'Normal delivery') }) as Record<string, string>)[s] ?? s;

function FareCard({ f }: { f: Fare }) {
  const line = (a: string, b: string) => <View key={a} style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.md, marginTop: 6 }}><Text style={[T.body, { flex: 1 }]}>{a}</Text><Text style={[T.body, { fontWeight: '700', flexShrink: 1, textAlign: 'right' }]}>{b}</Text></View>;
  return <Card style={gap}><Text style={T.h3}>{NAME(f.service)}</Text>
    {line($t(K + 'start', 'Start'), rupeeText(f.start))}
    {line($t(K + 'km', 'For each km, you choose'), f.least === f.most ? rupeeText(f.least) : $t(K + 'between', '{a} to {b}').replace('{a}', rupeeText(f.least)).replace('{b}', rupeeText(f.most)))}
    {f.minute ? line($t(K + 'minute', 'For each minute'), rupeeText(f.minute)) : null}{f.floor ? line($t(K + 'floor', 'A ride never costs less than'), rupeeText(f.floor)) : null}
    {f.night ? line($t(K + 'night', 'Night, {a} to {b}').replace('{a}', f.night.from).replace('{b}', f.night.until), $t(K + 'more', '{n}% more').replace('{n}', String(f.night.pct))) : null}
    {f.days.map(d => line(`${d.name}, ${d.day}`, $t(K + 'more', '{n}% more').replace('{n}', String(d.pct))))}
    {f.waits ? line($t(K + 'wait', 'Waiting after {n} free minutes').replace('{n}', String(f.waits.free)), $t(K + 'a_minute', '{a} a minute').replace('{a}', rupeeText(f.waits.per))) : null}</Card>;
}

export function DriverTown() {
  const on = useSwitch('driverTown'), account = useSession(s => s.activeId); const [v, setV] = useState<Town | null>(null), [err, setErr] = useState<string | null>(null); const title = $t(K + 'title', 'My town and fares');
  const load = useCallback(() => { if (!on) return; setErr(null); call<Town>('GET', '/me/driver/town').then(setV).catch(e => setErr(e?.message ?? '')); }, [on]);
  useEffect(() => { setV(null); load(); }, [load, account]);
  if (!on) return <Screen><Header title={title} /><Text style={T.small}>{$t(K + 'off', "This isn't available yet.")}</Text></Screen>;
  if (!v) return <Screen><Header title={title} /><LoadState loading={err === null} err={err} onRetry={load} /></Screen>;
  return <Screen><Header title={title} sub={[v.town, v.pin].filter(Boolean).join(', ') || undefined} />
    {v.work.length && v.duty === false ? <Text style={[T.body, gap]}>{$t(K + 'no_duty', "You can't go on duty yet, because places aren't open on LoopVib. Only planned lifts can come.")}</Text> : null}
    {v.work.length ? <Card style={gap}><Text style={T.h3}>{$t(K + 'work', 'What you can do here')}</Text>{v.work.map(w => <Row key={w.service} icon={w.ok ? 'check' : 'clock'} title={NAME(w.service)} sub={w.ok ? $t(K + 'open', 'Open') : w.why ?? undefined} />)}</Card>
      : <Text style={[T.body, gap]}>{$t(K + 'empty', 'Choose your work and your PIN code on My papers and places. Then you see here what is open.')}</Text>}
    {v.fares.length ? <><Text style={[T.h3, { marginBottom: S.sm }]}>{$t(K + 'fares', 'How a fare is made today')}</Text>{v.fares.map(f => <FareCard key={f.service} f={f} />)}<Text style={T.small}>{$t(K + 'keeps', 'A ride that was agreed keeps its price.')}</Text></> : null}</Screen>;
}

/** Jobs with cash or without. It is saved on the server, so no such job is offered. */
export function NoCash({ show }: { show: (m: string, k?: 'err') => void }) {
  const on = useSwitch('driverCash'); const [v, setV] = useState<{ no: boolean; store: boolean } | null>(null), [busy, setBusy] = useState(false);
  useEffect(() => { let live = true; if (on) call<{ no: boolean; store: boolean }>('GET', '/me/driver/cash').then(x => { if (live) setV(x); }).catch(() => {}); return () => { live = false; }; }, [on]);
  if (!on || !v || v.store) return null;
  const set = async (take: boolean) => { if (busy) return; setBusy(true); try { setV(await call<{ no: boolean; store: boolean }>('PUT', '/me/driver/cash', { no: !take })); } catch (e: any) { show(e?.message ?? '', 'err'); } finally { setBusy(false); } };
  return <Card style={{ marginBottom: S.sm }}><ToggleRow label={$t(K + 'cash', 'Offer me jobs with cash')} value={!v.no} onChange={set} /><Text style={T.small}>{$t(K + 'cash_note', 'Off: only jobs that are paid already come to you.')}</Text></Card>;
}
