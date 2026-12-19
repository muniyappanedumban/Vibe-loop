// Transactions (features.transactions, OFF; server: transactions.py): what was paid, came back, waits or was sent to this person, each with its bill. It is the Receipts tab of
// Plan and payments, not a list beside it (MyReceipts.tsx shows this while the switch is on). Bill as PDF or photo: save, share, send in a Hush chat.
import { vfs, vsp } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { ActivityIndicator, Text, View } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Segmented, ToggleRow, useToast } from '../components/UI';
import type { IconName } from '../components/Icon';
import { BillingDetails } from '../components/BillingDetails';
import { MoneyHead } from '../components/MoneyTabs';
import { t as $t, useSwitch } from '../lib/config';
import { useMoneyLook } from '../lib/moneyLook';
import { call, online } from '../lib/api';
import { date, inr } from '../lib/locale';
import { monthNow, monthStep } from '../lib/myBills';
import { listPath, takesBills, type Can, type Format, type Pay, type Pays, type State } from '../lib/bills';
import { saveBill, sendBill, shareBill, sharesFiles } from '../lib/billFile';
import { useChat } from '../chat/useChat';
import { PickChat } from './MyBills';
import { openPaymentResult } from './Payments';
import { bold, failed, gap, useLoad, wrap } from './shop/bits';

const STATES: State[] = ['paid', 'waiting', 'refunded', 'failed', 'received'];
const ICON: Record<State, IconName> = { paid: 'check', waiting: 'clock', refunded: 'undo', failed: 'close', received: 'cash' };
const stateName = (s: State): string => ({ paid: $t('app.pay.paid', 'Paid'), waiting: $t('app.pay.waiting', 'Waiting'), refunded: $t('app.pay.refunded', 'Money back'), failed: $t('app.pay.failed', 'Not paid'), received: $t('app.pay.received', 'Sent to you') })[s];
const sum = (p: Pick<Pay, 'amount' | 'currency'>): string => (p.amount === null ? $t('app.bills.unknown', 'Not told') : p.currency === 'INR' ? inr(p.amount) : `${p.currency} ${(p.amount / 100).toFixed(2)}`);
const about = (p: Pay): string => [stateName(p.state), date(p.at), p.test ? $t('app.bills.test', 'Test, not counted') : ''].filter(Boolean).join(', ');

export function TransactionsBody({ navigation }: any) {
  const bills = useSwitch('ownBills'); const { toast, show } = useToast();
  const [month, setMonth] = useState<string | null>(null); const [st, setSt] = useState<State | null>(null); const [kind, setKind] = useState<string | null>(null); const [word, setWord] = useState(''); const [q, setQ] = useState('');
  const [more, setMore] = useState<{ of: Pays; items: Pay[]; next: string | null } | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { const t = setTimeout(() => setQ(word.trim().length > 1 ? word : ''), 400); return () => clearTimeout(t); }, [word]);
  const pick = { month, state: st, kind, q }; const { d, load, put, state, err } = useLoad<Pays>(() => call('GET', listPath(pick)), [month, st, kind, q]);
  const older = d && more?.of === d ? more : null; const items = [...(d?.items ?? []), ...(older?.items ?? [])], next = older ? older.next : d?.next ?? null;
  const run = async (fn: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await fn(); } catch (x) { show(failed(x), 'err'); } finally { setBusy(false); } };
  const go = () => run(async () => { if (!d || !next) return; const r = await call<Pays>('GET', listPath({ ...pick, before: next })); setMore({ of: d, items: [...(older?.items ?? []), ...r.items], next: r.next }); });
  const auto = (on: boolean) => run(async () => { const r = await call<{ auto: boolean }>('PUT', '/me/transactions/auto', { on }); if (d) put({ ...d, auto: r.auto }); });
  const label = month ? date(Date.parse(`${month}-15T06:00:00Z`), { month: 'long', year: 'numeric' }) : ''; const any = !!(st || kind || q || month);
  const ml = useMoneyLook(), fg = ml ? C.money : C.white;
  return <View style={{ flex: 1 }}><Screen onRefresh={load}><MoneyHead sub={$t('app.pay.sub', 'Every payment with its bill, newest first')} />
    <Segmented options={[{ key: 'all', label: $t('app.pay.all_time', 'All') }, { key: 'month', label: $t('app.pay.by_month', 'By month') }]} value={month ? 'month' : 'all'} onChange={k => setMonth(k === 'month' ? monthNow() : null)} />
    {month ? <View style={[wrap, gap, { alignItems: 'center', justifyContent: 'space-between' }]}><Btn small kind="ghost" title={$t('app.bills.before', 'Month before')} onPress={() => setMonth(monthStep(month, -1))} /><Btn small kind="ghost" title={$t('app.bills.after', 'Next month')} disabled={month >= monthNow()} onPress={() => setMonth(monthStep(month, 1))} /></View> : null}
    <View style={gap}><Field label={$t('app.pay.find', 'Find a payment')} value={word} onChangeText={setWord} placeholder={$t('app.pay.find_hint', 'Name, amount or payment number')} maxLength={60} autoCapitalize="none" returnKeyType="search" /></View>
    <View style={[wrap, gap]}>{STATES.map(s => <Chip key={s} label={stateName(s)} active={st === s} onPress={() => setSt(st === s ? null : s)} />)}</View>
    {d && (d.kinds.length > 1 || kind) ? <View style={[wrap, gap]}>{d.kinds.map(k => <Chip key={k.id} label={k.name} active={kind === k.id} onPress={() => setKind(kind === k.id ? null : k.id)} />)}</View> : null}
    {state ?? (err ? <Text accessibilityRole="alert" style={[T.small, gap, { color: C.danger }]}>{err}</Text> : null)}
    {d ? <>
      {d.totals ? <LinearGradient colors={ml ? [C.white, C.white] : [C.violet, C.pink]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={[gap, { borderRadius: 22, padding: S.md }, ml?.total]}><Text style={[T.small, { color: fg }]}>{label || $t('app.pay.all_time', 'All')}</Text><Text style={{ color: fg, fontSize: vfs(ml ? 28 : 36), lineHeight: ml ? 34 : 44, fontWeight: '800', fontVariant: ['tabular-nums'], marginTop: 4 }}>{inr(d.totals.paid ?? 0)}</Text><Text style={[T.small, { color: fg }]}>{$t('app.pay.paid', 'Paid')}</Text>
        {(['refunded', 'received'] as const).filter(s => d.totals![s]).map(s => <View key={s} style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.md, marginTop: 8 }}><Text style={[bold(), { flex: 1, color: fg }]}>{stateName(s)}</Text><Text style={[bold(), { color: fg }]}>{inr(d.totals![s]!)}</Text></View>)}</LinearGradient> : null}
      {!items.length ? <LoadState empty={any ? $t('app.pay.none_here', 'Nothing here. Choose something else above.') : $t('app.pay.none', 'No payments yet. They appear here with their bill.')} />
        : <Card style={{ ...gap, paddingVertical: vsp(4), ...(ml?.card ?? {}) }}>{items.map(p => <Row key={p.id} icon={ICON[p.state]} title={p.what} sub={about(p)} right={<Text style={bold()}>{sum(p)}</Text>} onPress={() => (p.open ? navigation.navigate(p.open.screen, { id: p.open.id }) : navigation.navigate('Transaction', { id: p.id }))} />)}</Card>}
      {next ? <Btn kind="ghost" title={$t('app.pay.older', 'Older payments')} disabled={busy} onPress={go} style={{ marginTop: S.sm }} /> : null}
      {d.can.auto ? <Card style={gap}><ToggleRow label={$t('app.pay.auto', 'Payment news and bills in Hush')} value={d.auto} onChange={auto} /><Text style={T.small}>{$t('app.pay.auto_note', 'LoopVib writes to you by itself when a payment, a refund or an order changes. Only you see that chat.')}</Text></Card> : null}
    </> : null}
    {bills ? <Card style={{ ...gap, paddingVertical: vsp(4) }}><Row icon="archive" title={$t('app.bills.title', 'My bills')} sub={$t('app.pay.bills_sub', 'Month files, for the office, share a cost')} onPress={() => navigation.navigate('MyBills')} /></Card> : null}
    <BillingDetails /></Screen>{toast}</View>;
}

type One = Pay & { bill: { tax?: unknown } | null; shared: string[][]; can: Can };
/** The lines of a bill as they stand on it. */
const Lines = ({ of }: { of: string[][] }) => <>{of.map(([k, v], i) => <View key={i} style={{ flexDirection: 'row', gap: S.md, paddingVertical: vsp(3) }}><Text style={[T.small, { width: 110 }]}>{k}</Text><Text style={[T.body, { flex: 1 }]}>{v}</Text></View>)}</>;

export function Transaction({ route, navigation }: any) {
  const id = String(route?.params?.id ?? ''); const { toast, show } = useToast(); const [busy, setBusy] = useState(false); const [fmt, setFmt] = useState<Format>('pdf');
  const { d, load, state } = useLoad<One>(() => call('GET', `/me/transactions/${encodeURIComponent(id)}`), [id]);
  const run = async (fn: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { const r = await fn(); if (typeof r === 'string') show(r); } catch (x) { show(failed(x), 'err'); } finally { setBusy(false); } };
  const f: Format = d?.can.photo ? fmt : 'pdf';
  return <View style={{ flex: 1 }}><Screen onRefresh={load}><Header title={d?.what ?? $t('app.pay.one', 'Payment')} sub={d ? about(d) : undefined} />{state}
    {d ? <><Card><Text style={T.h2}>{sum(d)}</Text><Text style={[T.small, { marginTop: 4 }]}>{stateName(d.state)}</Text></Card>
      {d.state === 'waiting' ? <Text style={[T.body, gap]}>{$t('app.pay.wait_note', 'This isn’t finished yet. The bill comes once it is.')}</Text> : null}
      {(d.state === 'waiting' || d.state === 'failed') && d.id.startsWith('ord_') ? <Btn small title={$t('app.pay.look', 'Check or try again')} style={{ ...gap, alignSelf: 'flex-start' }} onPress={() => openPaymentResult(d.id)} /> : null}
      {d.hasBill && d.can.file ? <Card style={gap}><Text style={bold()}>{$t('app.pay.bill', 'Bill')}</Text>
        {d.can.photo ? <View style={gap}><Segmented options={[{ key: 'pdf', label: 'PDF' }, { key: 'png', label: $t('app.pay.photo', 'Photo') }]} value={f} onChange={setFmt} /></View> : null}
        <View style={[wrap, gap]}><Btn small icon="download" title={$t('app.pay.save', 'Save')} disabled={busy} onPress={() => run(() => saveBill(d.id, f))} />
          <Btn small kind="ghost" title={sharesFiles() ? $t('app.pay.share', 'Share') : $t('app.pay.open', 'Open')} disabled={busy} onPress={() => run(() => shareBill(d.id, f))} />
          {d.can.send ? <Btn small kind="ghost" icon="chat" title={$t('app.pay.send', 'Send in Hush')} disabled={busy} onPress={() => navigation.navigate('BillSend', { id: d.id })} /> : null}</View>
        <Text style={[T.small, gap]}>{$t('app.pay.copy_note', 'Save keeps your own copy. A copy for others has no payment number.')}</Text></Card> : null}
      {d.hasBill && d.id.startsWith('ord_') ? <Btn small kind="ghost" title={$t('app.pay.details', 'Details and refunds')} style={{ ...gap, alignSelf: 'flex-start' }} onPress={() => navigation.navigate('MyReceipt', { oid: d.id })} /> : null}
    </> : null}</Screen>{toast}</View>;
}

/** First what the other person will see, then the chat. Nothing leaves before the last tap. */
export function BillSend({ route, navigation }: any) {
  const id = String(route?.params?.id ?? ''); const { toast, show } = useToast(); const [busy, setBusy] = useState(false); const [fmt, setFmt] = useState<Format>('png'); const [note, setNote] = useState(''); const [to, setTo] = useState<string | null>(null);
  const { d, load, state } = useLoad<One>(() => call('GET', `/me/transactions/${encodeURIComponent(id)}`), [id]); const c = useChat(s => s.convs).find(x => x.id === to); const f: Format = d?.can.photo ? fmt : 'pdf';
  const send = async () => { if (busy || !to) return; if (!online()) { show($t('app.pay.offline', 'Connect to the internet first.'), 'err'); return; } setBusy(true); try { await sendBill(to, id, f, note); navigation.replace('ChatRoom', { id: to }); } catch (x) { show(failed(x), 'err'); } finally { setBusy(false); } };
  return <View style={{ flex: 1 }}><Screen onRefresh={load}><Header title={$t('app.pay.send', 'Send in Hush')} sub={d?.what} />{state}
    {d && (!d.hasBill || !d.can.send) ? <LoadState empty={$t('app.shop.part_off', 'This part is turned off.')} /> : d ? <>
      <Card><Text style={bold()}>{$t('app.pay.they_see', 'This is what they will see')}</Text><View style={{ marginTop: S.sm }}><Lines of={d.shared} /></View></Card>
      {d.can.photo ? <View style={gap}><Segmented options={[{ key: 'png', label: $t('app.pay.photo', 'Photo') }, { key: 'pdf', label: 'PDF' }]} value={f} onChange={setFmt} /></View> : null}
      {c ? <Card style={gap}><Row icon={c.group ? 'users' : 'chat'} title={c.group ? c.title : c.members[0]?.name ?? ''} sub={$t('app.pay.change', 'Tap to choose another chat')} onPress={() => setTo(null)} />
        <Field label={$t('app.pay.note', 'Add a note')} value={note} onChangeText={setNote} maxLength={300} /><Btn title={$t('app.pay.send_now', 'Send')} disabled={busy} onPress={send} style={{ marginTop: S.sm }} />{busy ? <ActivityIndicator color={C.violet} style={{ marginTop: S.sm }} /> : null}</Card>
        : <Card style={gap}><Text style={bold()}>{$t('app.pay.to_whom', 'Choose the chat')}</Text><PickChat busy={busy} only={takesBills} onPick={setTo} /></Card>}
    </> : null}</Screen>{toast}</View>;
}
