// My tickets (owner 19 Dec; travelTickets, OFF): every ticket and stay booked anywhere in one list, the next journey first, and refunds of
// cancelled ones. The person types what the ticket says; nothing is booked here and no ID number is asked.
import { arrows } from '../lib/rtlRules';
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t, useSwitch } from '../lib/config';
import { S, T } from '../theme/tokens';
import { Btn, Card, Choices, Field, Header, LoadState, Row, Screen, useToast } from '../components/UI';
import { call } from '../lib/api';
import { useGet } from '../lib/useGet';
import { toIsoDate } from '../lib/whenField';
import { useTravelOn } from '../lib/travel';
import { date, inr } from '../lib/locale';

type Mode = 'flight' | 'bus' | 'train' | 'hotel' | 'other'; type Refund = 'none' | 'asked' | 'waiting' | 'got' | 'refused';
type Tix = { id: string; mode: Mode; title: string; frm: string; to: string; start: number; end: number | null; ref: string; seat: string; notes: string; refund: Refund; refund_paise: number; refund_by: number | null };
type View_ = { ahead: Tix[]; past: Tix[]; refunds: Tix[]; refund_waiting_paise: number; late: string[]; people: { name: string; age: number | null; relation: string }[] };
const K = 'app.screens.TripTickets.'; const w = (k: string, d: string) => $t(K + k, d);
const ICON: Record<Mode, any> = { flight: 'send', bus: 'compass', train: 'compass', hotel: 'home', other: 'bookmark' };
const day = (ms: number) => date(ms);
const rs = (p: number) => inr(p);

export function TripTickets({ route, navigation }: any) {
  const shine = useSwitch('livingTicket'), golden = useSwitch('goldenSeat');
  const side = route?.params?.side === 'hush' ? 'hush' : 'glow'; const { d, err, load, setD: set } = useGet<View_>(`/travel/tickets?side=${side}`); const { toast, show } = useToast();
  const [mode, setMode] = useState<Mode>('train'); const [frm, setFrm] = useState(''); const [to, setTo] = useState(''); const [when, setWhen] = useState(''); const [ref, setRef] = useState(''); const [seat, setSeat] = useState(''); const [busy, setBusy] = useState(false);
  const run = (f: () => Promise<View_>) => { if (busy) return; setBusy(true); f().then(v => set(v)).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const iso = toIsoDate(when.trim());
  // owner 20 Dec (travelPnr, OFF): live train status for a 10-digit PNR; no key yet = the server says "not connected yet", shown as a note.
  const pnrOn = useTravelOn('travelPnr', side); const pnrOf = (x: Tix) => (x.ref.match(/\d{10}/) || [])[0];
  const live = (p: string) => call<{ live: boolean; says?: string; data?: { status?: string } }>('GET', `/travel/pnr/${p}?side=${side}`)
    .then(r => show(r.live ? `${p}: ${r.data?.status ?? w('liveOk', 'status received')}` : (r.says ?? w('notYet', 'Live status is not connected yet')))).catch(e => show(e.message, 'err'));
  const add = () => run(async () => { const v = await call<View_>('POST', `/travel/tickets?side=${side}`, { mode, frm: frm.trim(), to: to.trim(), start: new Date(iso!).getTime(), ref: ref.trim(), seat: seat.trim() }); setFrm(''); setTo(''); setWhen(''); setRef(''); setSeat(''); return v; });
  const refund = (x: Tix, r: Refund) => run(() => call<View_>('PUT', `/travel/tickets/${x.id}?side=${side}`, { ...x, refund: r }));
  const drop = (x: Tix) => run(() => call<View_>('DELETE', `/travel/tickets/${x.id}?side=${side}`));
  const line = (x: Tix) => <View key={x.id} style={{ marginBottom: S.sm }}>
    <Row icon={ICON[x.mode]} title={arrows([x.frm, x.to].filter(Boolean).join(' → ')) || x.title || w('m_' + x.mode, x.mode)} sub={[day(x.start), x.ref, x.seat].filter(Boolean).join(' · ')} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
      {pnrOn && x.mode === 'train' && pnrOf(x) ? <Btn small kind="ghost" icon="compass" title={w('live', 'Live status')} onPress={() => live(pnrOf(x)!)} /> : null}
      {x.refund === 'none' ? <Btn small kind="ghost" title={w('cancelled', 'Cancelled: track the refund')} onPress={() => refund(x, 'waiting')} /> : null}
      {x.refund === 'waiting' || x.refund === 'asked' ? <Btn small kind="ghost" icon="check" title={w('got', 'Refund came')} onPress={() => refund(x, 'got')} /> : null}
      {shine ? <Btn small kind="ghost" icon="star" title={w('shine', 'Shiny keepsake')} onPress={() => navigation.navigate('Engines', { kind: 'livingTicket', ticket: x.id, side })} /> : null}
      {golden && x.mode !== 'hotel' && x.frm && x.to ? <Btn small kind="ghost" icon="bulb" title={w('golden', 'Which window?')} onPress={() => navigation.navigate('Engines', { kind: 'goldenSeat', from: x.frm, to: x.to, start: x.start, side })} /> : null}
      <Btn small kind="ghost" icon="trash" title={w('remove', 'Remove')} onPress={() => drop(x)} /></View></View>;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={w('title', 'My tickets')} sub={w('sub', 'Tickets and stays you booked anywhere, in one place. Only you see them.')} />
    <LoadState loading={!d && !err} err={err} onRetry={load} />
    {d?.refunds.length ? <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{w('refunds', 'Refunds waiting')} · {rs(d.refund_waiting_paise)}</Text>
      {d.late.length ? <Text style={T.small}>{w('late', '{n} past the date they said. Ask the seller again.').replace('{n}', String(d.late.length))}</Text> : null}{d.refunds.map(line)}</Card> : null}
    {d ? <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{w('ahead', 'Coming up')}</Text>{d.ahead.length ? d.ahead.map(line) : <Text style={T.small}>{w('none', 'Nothing yet. Add your next ticket below.')}</Text>}</Card> : null}
    {d ? <Card style={{ marginBottom: S.md }}><Text style={[T.h3, { marginBottom: S.sm }]}>{w('add', 'Add a ticket')}</Text>
      <Choices<Mode> options={(['flight', 'bus', 'train', 'hotel', 'other'] as Mode[]).map(k => ({ key: k, label: w('m_' + k, { flight: 'Flight', bus: 'Bus', train: 'Train', hotel: 'Hotel', other: 'Other' }[k]) }))} value={mode} onChange={setMode} />
      <Field label={mode === 'hotel' ? w('where', 'Hotel') : w('from', 'From')} value={frm} maxLength={60} onChangeText={setFrm} />
      {mode === 'hotel' ? null : <Field label={w('to', 'To')} value={to} maxLength={60} onChangeText={setTo} />}
      <Field label={w('when', 'Date (DD-MM-YYYY)')} value={when} maxLength={10} onChangeText={setWhen} />
      <Field label={w('ref', 'Booking code or PNR (optional)')} value={ref} maxLength={40} onChangeText={setRef} />
      <Field label={w('seat', 'Seat or room (optional)')} value={seat} maxLength={40} onChangeText={setSeat} />
      <Btn icon="plus" title={w('save', 'Save ticket')} disabled={busy || !iso || !frm.trim()} onPress={add} /></Card> : null}
    {d?.past.length ? <Card><Text style={T.h3}>{w('past', 'Past journeys')}</Text>{d.past.map(line)}</Card> : null}
  </Screen>{toast}</View>;
}
