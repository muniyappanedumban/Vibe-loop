// vl5 money next phase (owner yes 21 Dec): the person's own money tools. Every part shows only while its switch is on
// (admin + per person + per state through the Feature Center). Nothing here pays, holds or moves money.
import { MoneyTop } from '../components/MoneyTop';
import React, { useEffect, useState } from 'react';
import { plainState, plainKind } from '../lib/plainState';
import { RajiHelpRow } from '../components/RajiHelpRow';
import { openRoute } from '../lib/guard';
import { View, Text } from 'react-native';
import { Screen, Header, Card, LoadError, Row, Btn, Chip, Field, useToast } from '../components/UI';
import { MonthFiles } from '../components/MonthFiles';
import { ListLoading, EmptyNote } from '../components/ListStates';
import { C, T, S } from '../theme/tokens';
import { call } from '../lib/api';
import { useNewest } from '../lib/newest';
import { useSwitch, t as $t } from '../lib/config';
import { date, dateTime } from '../lib/locale';
import { payShort, paySay, phaseOf, stepWords } from '../lib/paySay';
import { creditAmount, creditWord, type ServiceCredits } from '../lib/serviceCredits';
import { openPaymentResult } from '../lib/payResult';
import { money } from './MyReceipts';
import QRCode from 'react-native-qrcode-svg';

const month = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`; };
const rs = (v: string) => Math.round(Number(v || 0) * 100);

function useGet<X>(on: boolean, path: string): [X | null, string | null, () => void] {
  const [d, setD] = useState<X | null>(null); const [e, setE] = useState<string | null>(null); const ask = useNewest();
  const load = () => { setE(null); if (on) ask(call<X>('GET', path), x => { setD(x); setE(null); }, x => setE(x.message)); };
  useEffect(load, [on, path]); return [d, e, load];
}
function Part({ title, err, loading, retry, children }: { title: string; err?: string | null; loading?: boolean; retry?: () => void; children?: React.ReactNode }) {
  return <Card style={{ marginBottom: S.sm }}><Text accessibilityRole="header" style={[T.h3, { marginBottom: 6 }]}>{title}</Text>
    {err ? <LoadError msg={err} onRetry={retry} /> : loading ? <ListLoading /> : children}</Card>;
}

function Unpaid({ show }: { show: (m: string, k?: any) => void }) {
  const on = useSwitch('payReminder'); const doc = useSwitch('payDoctor');
  const [d, e, load] = useGet<{ items: { id: string; kind: string; amount: number; at: number }[] }>(on, '/me/wallet/unpaid'); const [why, setWhy] = useState<Record<string, any>>({});
  if (!on) return null;
  return <Part title={$t('app.wallet.unpaid', 'Not paid yet')} err={e} retry={load} loading={!d}>
    {d && !d.items.length ? <EmptyNote text={$t('app.wallet.unpaid_none', 'Nothing waiting to be paid.')} /> : d?.items.map(o => <View key={o.id}>
      <Row icon="clock" title={`${money(o.amount)} · ${plainKind(o.kind, $t)}`} sub={date(o.at)} onPress={() => openPaymentResult(o.id)} right={<View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
        {doc ? <Btn small kind="ghost" title={$t('app.wallet.why', 'Why?')} onPress={() => call<any>('GET', `/me/orders/${o.id}/why`).then(w => setWhy(x => ({ ...x, [o.id]: w }))).catch(x => show(x.message, 'err'))} /> : null}
        <Btn small kind="ghost" title={$t('app.wallet.not_now', 'Not now')} onPress={() => call('POST', `/me/wallet/unpaid/${o.id}/later`).then(load).catch(x => show(x.message, 'err'))} /></View>} />
      {why[o.id] ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginLeft: S.lg, marginBottom: 6 }]}>{why[o.id].phase ? paySay({ ...o, phase: why[o.id].phase }, $t, money) : why[o.id].reason}</Text> : null}
    </View>)}
  </Part>;
}

function Limit({ show }: { show: (m: string, k?: any) => void }) {
  const on = useSwitch('selfSpendLimit'); const [d, e, load] = useGet<{ day?: number; week?: number; usedDay: number; usedWeek: number }>(on, '/me/wallet/limit');
  const [day, setDay] = useState(''); const [week, setWeek] = useState('');
  if (!on) return null;
  const save = () => call('PUT', '/me/wallet/limit', { day: day ? rs(day) : null, week: week ? rs(week) : null }).then(() => { show($t('app.wallet.saved', 'Saved')); load(); }).catch(x => show(x.message, 'err'));
  return <Part title={$t('app.wallet.limit', 'My spending limit')} err={e} retry={load} loading={!d}>{d ? <>
    <Text style={T.small}>{$t('app.wallet.used_today', 'Today')} {money(d.usedDay)}{d.day ? ` / ${money(d.day)}` : ''} · {$t('app.wallet.used_week', 'This week')} {money(d.usedWeek)}{d.week ? ` / ${money(d.week)}` : ''}</Text>
    <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: S.sm, marginTop: S.sm }}>
      <View style={{ flex: 1 }}><Field label={$t('app.wallet.per_day', 'Per day (₹)')} keyboardType="numeric" value={day} onChangeText={setDay} placeholder={d.day ? String(d.day / 100) : ''} /></View>
      <View style={{ flex: 1 }}><Field label={$t('app.wallet.per_week', 'Per week (₹)')} keyboardType="numeric" value={week} onChangeText={setWeek} placeholder={d.week ? String(d.week / 100) : ''} /></View>
    </View>
    <Text style={[T.small, { color: C.inkSoft }]}>{$t('app.wallet.limit_note', 'A higher limit starts 24 hours after your last change.')}</Text>
    <Btn small kind="ink" title={$t('app.wallet.save', 'Save')} onPress={save} style={{ alignSelf: 'flex-start', marginTop: S.sm }} />
  </> : null}</Part>;
}

function Freeze({ show }: { show: (m: string, k?: any) => void }) {
  const on = useSwitch('walletFreeze'); const [d, e, load] = useGet<{ on: boolean }>(on, '/me/wallet/freeze');
  if (!on) return null;
  return <Part title={$t('app.wallet.freeze', 'Freeze my payments')} err={e} retry={load} loading={!d}>{d ? <>
    <Text style={T.small}>{d.on ? $t('app.wallet.frozen', 'Payments are frozen. No new payment can start from this account.') : $t('app.wallet.freeze_note', 'Lost your phone? Freeze payments in one tap.')}</Text>
    <Btn small kind={d.on ? 'ghost' : 'danger'} title={d.on ? $t('app.wallet.unfreeze', 'Unfreeze') : $t('app.wallet.freeze_now', 'Freeze now')} style={{ alignSelf: 'flex-start', marginTop: S.sm }}
      onPress={() => call('PUT', '/me/wallet/freeze', { on: !d.on }).then(load).catch(x => show(x.message, 'err'))} />
  </> : null}</Part>;
}

function Goals({ show }: { show: (m: string, k?: any) => void }) {
  const on = useSwitch('walletGoals'); const [d, e, load] = useGet<{ items: { name: string; target: number; saved: number }[] }>(on, '/me/wallet/goals');
  const [name, setName] = useState(''); const [target, setTarget] = useState('');
  if (!on) return null;
  const put = (items: any[]) => call('PUT', '/me/wallet/goals', { items }).then(load).catch(x => show(x.message, 'err'));
  return <Part title={$t('app.wallet.goals', 'Saving goals')} err={e} retry={load} loading={!d}>{d ? <>
    {!d.items.length ? <EmptyNote text={$t('app.wallet.goals_none', 'No goals yet. Add one below.')} /> : d.items.map((g, i) => <Row key={i} icon="star" title={g.name}
      sub={`${money(g.saved)} / ${money(g.target)}`} right={<Btn small kind="ghost" title="+ ₹100" onPress={() => put(d.items.map((x, j) => j === i ? { ...x, saved: x.saved + 10000 } : x))} />} />)}
    <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: S.sm, marginTop: S.sm }}>
      <View style={{ flex: 2 }}><Field label={$t('app.wallet.goal_name', 'Goal')} value={name} onChangeText={setName} maxLength={40} /></View>
      <View style={{ flex: 1 }}><Field label="₹" keyboardType="numeric" value={target} onChangeText={setTarget} /></View>
    </View>
    <Btn small kind="ink" disabled={!name.trim() || !target} title={$t('app.wallet.add_goal', 'Add goal')} style={{ alignSelf: 'flex-start' }}
      onPress={() => { put([...d.items, { name: name.trim(), target: rs(target), saved: 0 }]); setName(''); setTarget(''); }} />
  </> : null}</Part>;
}

function Month({ show }: { show: (m: string, k?: any) => void }) {
  const cat = useSwitch('spendCategories'); const st = useSwitch('moneyStatement'); const m = month();
  const [d, e, load] = useGet<{ items: { group: string; amount: number }[] }>(cat, `/me/wallet/categories?month=${m}`);
  if (!cat && !st) return null;
  const files = st ? <><Text style={[T.body, { marginTop: cat ? S.md : 0, marginBottom: 6, fontWeight: '700' }]}>{$t('app.wallet.statement_title', 'Statement of my payments')}</Text><MonthFiles path={(x, end) => `/me/wallet/statement?month=${x}&fmt=${end}`} name="loopvib-payments" show={show} /></> : null;
  const total = (d?.items ?? []).reduce((s, x) => s + x.amount, 0) || 1;
  return <Part title={cat ? $t('app.wallet.this_month', 'This month') : $t('app.wallet.my_month', 'My payments, month by month')} err={cat ? e : null} retry={load} loading={cat && !d}>
    {cat && d ? !d.items.length ? <EmptyNote text={$t('app.wallet.no_spend', 'No payments this month.')} /> : d.items.map(x => <View key={x.group} style={{ marginBottom: 6 }}>
      <View style={{ flexDirection: 'row', justifyContent: 'space-between' }}><Text style={T.small}>{x.group}</Text><Text style={[T.small, { fontWeight: '700' }]}>{money(x.amount)}</Text></View>
      <View style={{ height: 6, borderRadius: 3, backgroundColor: C.line ?? '#ddd' }}><View style={{ height: 6, borderRadius: 3, width: `${Math.round(x.amount * 100 / total)}%`, backgroundColor: C.money }} /></View>
    </View>) : null}
    {files}
  </Part>;
}

function Payees() {
  const on = useSwitch('savedPayees'); const [d, e, load] = useGet<{ items: { kind: string; ref: string; times: number; lastAmount?: number; lastAt: number }[] }>(on, '/me/wallet/payees');
  if (!on) return null;
  return <Part title={$t('app.wallet.payees', 'Paid before')} err={e} retry={load} loading={!d}>
    {d && !d.items.length ? <EmptyNote text={$t('app.wallet.payees_none', 'People and stores you pay will show here.')} /> : d?.items.slice(0, 10).map(p => <Row key={p.kind + p.ref} icon="user"
      title={p.kind.replace(/_/g, ' ')} sub={`${p.times}× · ${p.lastAmount != null ? money(p.lastAmount) : ''} · ${date(p.lastAt)}`} />)}
  </Part>;
}

const APPS = ['gpay', 'phonepe', 'paytm', 'bhim', 'amazonpay', 'cred', 'other'];
function UpiApp({ show }: { show: (m: string, k?: any) => void }) {
  const on = useSwitch('upiAppMemory'); const [d, e, load] = useGet<{ app: string | null }>(on, '/me/wallet/upi-app');
  if (!on) return null;
  return <Part title={$t('app.wallet.upi_app', 'My UPI app')} err={e} retry={load} loading={!d}>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{APPS.map(a => <Chip key={a} label={a === 'gpay' ? 'Google Pay' : a === 'phonepe' ? 'PhonePe' : a === 'amazonpay' ? 'Amazon Pay' : a[0].toUpperCase() + a.slice(1)}
      active={d?.app === a} onPress={() => call('PUT', '/me/wallet/upi-app', { app: a }).then(load).catch(x => show(x.message, 'err'))} />)}</View>
  </Part>;
}

function Family({ show }: { show: (m: string, k?: any) => void }) {
  const on = useSwitch('familySpends'); const [d, e, load] = useGet<{ items: { handle: string; spent30d: number }[]; sharedWith?: string[] }>(on, '/me/wallet/family'); const [h, setH] = useState('');
  if (!on) return null;
  return <Part title={$t('app.wallet.family', 'Family')} err={e} retry={load} loading={!d}>
    {d && !d.items.length ? <EmptyNote text={$t('app.wallet.family_none', 'Nobody has shared their spending with you.')} /> : d?.items.map(x => <Row key={x.handle} icon="users" title={x.handle} sub={`${$t('app.wallet.last_30', 'Last 30 days')} ${money(x.spent30d)}`} />)}
    {d?.sharedWith?.map(x => <Row key={'to' + x} icon="eye" title={x} sub={$t('app.wallet.sees_mine', 'Sees my spending total')}
      right={<Btn small kind="ghost" title={$t('app.wallet.stop_share', 'Stop')} onPress={() => call('POST', '/me/wallet/family/share', { handle: x, on: false }).then(load).catch(y => show(y.message, 'err'))} />} />)}
    <Field label={$t('app.wallet.share_with', 'Share my spending totals with (@name)')} value={h} onChangeText={setH} autoCapitalize="none" />
    <Btn small kind="ghost" disabled={!h.trim()} title={$t('app.wallet.share', 'Share')} style={{ alignSelf: 'flex-start' }}
      onPress={() => call('POST', '/me/wallet/family/share', { handle: h.trim(), on: true }).then(() => { show($t('app.wallet.shared', 'Shared. You can stop it any time.')); setH(''); load(); }).catch(x => show(x.message, 'err'))} />
  </Part>;
}


function CounterQr({ show }: { show: (m: string, k?: any) => void }) {
  const on = useSwitch('counterQr'); const [amt, setAmt] = useState(''); const [q, setQ] = useState<{ upi: string; payee: string; amount: number } | null>(null);
  if (!on) return null;
  return <Part title={$t('app.wallet.counter_qr', 'Counter QR for my store')}>
    <Text style={[T.small, { color: C.inkSoft }]}>{$t('app.wallet.counter_note', 'The buyer scans it and pays your store\'s own UPI ID directly.')}</Text>
    <Field label={$t('app.wallet.amount', 'Amount (₹)')} keyboardType="numeric" value={amt} onChangeText={setAmt} />
    <Btn small kind="ink" disabled={!amt} title={$t('app.wallet.make_qr', 'Show QR')} style={{ alignSelf: 'flex-start' }}
      onPress={() => call<any>('GET', `/shop/stores/mine/counter-qr?amount=${rs(amt)}`).then(setQ).catch(x => show(x.message, 'err'))} />
    {q ? <View style={{ alignItems: 'center', marginTop: S.md }} accessible accessibilityLabel={`${q.payee} ${money(q.amount)}`}><QRCode value={q.upi} size={200} />
      <Text style={[T.h3, { marginTop: S.sm }]}>{money(q.amount)}</Text><Text style={T.small}>{q.payee}</Text></View> : null}
  </Part>;
}

function Cashback() {
  const on = useSwitch('cashbackList'); const [d, e, load] = useGet<{ items: { amount: number; why: string; at: number; kind: string }[] }>(on, '/me/wallet/cashback');
  if (!on) return null;
  return <Part title={$t('app.wallet.cashback', 'Money paid back to me')} err={e} retry={load} loading={!d}>
    {d && !d.items.length ? <EmptyNote text={$t('app.wallet.cashback_none', 'Nothing paid back yet.')} /> : d?.items.map((x, i) => <Row key={i} icon="download" title={money(x.amount)} sub={`${plainKind(x.kind, $t)} · ${x.why || ''} · ${date(x.at)}`} />)}
  </Part>;
}

/** Paid in advance for small services (switch myServiceCredits, OFF). Only shown here: they are bought and spent where the service is. */
function Credits() {
  const on = useSwitch('myServiceCredits'); const [d, e, load] = useGet<ServiceCredits>(on, '/me/service-credits');
  if (!on) return null;
  return <Part title={$t('app.svcCredits.title', 'My service credits')} err={e} retry={load} loading={!d}>{d ? <>
    <MoneyTop who="service credits" label={$t('app.svcCredits.to_spend', 'To spend')} amount={money(d.available)}><Row icon="star" title={$t('app.svcCredits.to_spend', 'To spend')} right={<Text style={T.h3}>{money(d.available)}</Text>} /></MoneyTop>
    {d.reserved ? <Row icon="clock" title={$t('app.svcCredits.reserve', 'Held for a service')} right={<Text style={T.h3}>{money(d.reserved)}</Text>} /> : null}
    <Text style={[T.small, { color: C.inkSoft }]}>{d.frozen ? $t('app.svcCredits.frozen', "They can't be spent now. Write to our team if you think this is a mistake.") : $t('app.svcCredits.note', "Paid in advance for small services. They can't be sent to anybody or paid out.")}</Text>
    {d.entries.length ? d.entries.slice(0, 10).map(x => <Row key={x.id} title={creditWord(x.kind, $t)} sub={date(x.at)} right={<Text style={T.small}>{creditAmount(x, money)}</Text>} />) : <EmptyNote text={$t('app.svcCredits.none', 'You have not had any yet.')} />}
  </> : null}</Part>;
}

function Seller() {
  const on = useSwitch('sellerStatement'); const m = month(); const [d, e, load] = useGet<{ sales: number; refunds: number; paidOut: number }>(on, `/me/wallet/statement/seller?month=${m}`);
  if (!on) return null;
  return <Part title={$t('app.wallet.seller', 'My sales this month')} err={e} retry={load} loading={!d}>{d ? <>
    <MoneyTop who="my sales" label={$t('app.wallet.sales', 'Sales')} amount={money(d.sales)}><Row icon="star" title={$t('app.wallet.sales', 'Sales')} right={<Text style={T.h3}>{money(d.sales)}</Text>} /></MoneyTop>
    <Row icon="clock" title={$t('app.wallet.refunds', 'Refunded')} right={<Text style={T.h3}>{money(d.refunds)}</Text>} />
    <Row icon="download" title={$t('app.wallet.paid_out', 'Paid out to me')} right={<Text style={T.h3}>{money(d.paidOut)}</Text>} />
  </> : null}</Part>;
}

function GstTools() {
  const chk = useSwitch('gstinCheck'); const split = useSwitch('supplySplit'); const [g, setG] = useState(''); const [r, setR] = useState<any>(null);
  const [st, setSt] = useState(''); const [am, setAm] = useState(''); const [sp, setSp] = useState<any>(null);
  if (!chk && !split) return null;
  return <Part title={$t('app.wallet.gst', 'GST helper')}>
    {chk ? <><Field label={$t("app.screens.MyWallet.gstin", "GSTIN")} autoCapitalize="characters" maxLength={15} value={g} onChangeText={v => { setG(v); setR(null); }} />
      <Btn small kind="ghost" disabled={g.length !== 15} title={$t('app.wallet.check', 'Check')} style={{ alignSelf: 'flex-start' }} onPress={() => call('GET', `/gst/check-gstin?g=${encodeURIComponent(g)}`).then(setR).catch(() => {})} />
      {r ? <Text style={[T.small, { color: r.ok ? C.ink : C.danger }]}>{r.why}</Text> : null}</> : null}
    {split ? <><View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: S.sm, marginTop: S.sm }}>
      <View style={{ flex: 1 }}><Field label={$t('app.wallet.state', 'Buyer state')} value={st} onChangeText={setSt} placeholder={$t("app.screens.MyWallet.tn", "TN")} /></View>
      <View style={{ flex: 1 }}><Field label="₹" keyboardType="numeric" value={am} onChangeText={setAm} /></View></View>
      <Btn small kind="ghost" disabled={!st || !am} title={$t('app.wallet.split', 'Show tax split')} style={{ alignSelf: 'flex-start' }} onPress={() => call('GET', `/gst/split?buyerState=${encodeURIComponent(st)}&amount=${rs(am)}`).then(setSp).catch(() => {})} />
      {sp ? <Text style={T.small}>{sp.why}: {sp.igst != null ? `IGST ${money(sp.igst)}` : `CGST ${money(sp.cgst)} + SGST ${money(sp.sgst)}`} · {$t('app.wallet.taxable', 'taxable')} {money(sp.taxable)}</Text> : null}</> : null}
  </Part>;
}

type Help = { orders: { id: string; kind: string; amount: number; status: string; at: number; why?: string | null; phase?: string; back?: number }[]; refunds: { id: string; ticket?: string; status: string; orderAmount?: number; message?: string | null; at: number }[]; invoices: string[] };
const refundWord = (s: string): string => ({ requested: $t('app.wallet.rf_requested', 'Our team is looking at it'), approved: $t('app.wallet.rf_approved', 'On its way back to you'), refunded: $t('app.wallet.rf_refunded', 'Money given back'), rejected: $t('app.wallet.rf_rejected', 'Turned down'), failed: $t('app.wallet.rf_failed', 'Not sent back yet') } as Record<string, string>)[s] ?? s;
const ticketWord = (s: string): string => ({ open: $t('app.wallet.tk_open', 'Our team is looking at it'), solved: $t('app.wallet.tk_solved', 'Solved'), turned_down: $t('app.wallet.tk_turned_down', 'Turned down') } as Record<string, string>)[s] ?? s;
/** What happened to the payment that was picked, step by step. */
function Steps({ id }: { id: string }) {
  const [d, e, load] = useGet<{ steps: { from?: string | null; to: string; at: number }[] }>(true, `/me/orders/${encodeURIComponent(id)}/history`); const rows = d ? stepWords(d.steps, $t) : [];
  return e ? <LoadError msg={e} onRetry={load} /> : !d ? <ListLoading /> : rows.length ? <View style={{ marginTop: S.sm }}><Text style={[T.small, { fontWeight: '700' }]}>{$t('app.wallet.steps', 'What happened')}</Text>{rows.map((x, i) => <Text key={i} style={T.small}>{dateTime(x.at)} · {x.word}</Text>)}</View> : null;
}
/** Payment help centre (payHelpDesk): own records only, plain reasons, refunds, invoices, and "write to finance". */
function PayHelp({ show }: { show: (m: string, k?: any) => void }) {
  const on = useSwitch('payHelpDesk'); const raji = [useSwitch('rajiPayHelp'), useSwitch('rji')].every(Boolean); const [d, e, load] = useGet<Help>(on, '/me/pay/help'); const [tk, , reTk] = useGet<{ items: { orderId: string; what: string; state: string; answer?: string | null; at: number }[] }>(on, '/me/pay-problems'); const [txt, setTxt] = useState(''); const [pick, setPick] = useState<string | null>(null);
  if (!on) return null;
  const send = () => call('POST', '/me/pay-problems', { orderId: pick, what: 'paid_not_seen', text: txt.trim() }).then(() => { setPick(null); setTxt(''); reTk(); show($t('app.wallet.help_sent', 'Sent to finance. You will get an answer in Notices.')); }).catch((x: any) => show(x?.message ?? 'Error', 'err'));
  return <Part title={$t('app.wallet.help', 'Payment help')} err={e} retry={load} loading={!d}>{d ? <>
    {d.orders.length ? d.orders.map(o => { const x = { ...o, back: { done: o.back ?? 0, coming: 0 } }; return <Row key={o.id} title={`${money(o.amount)} · ${o.phase ? payShort(phaseOf(o), $t) : plainState(o.status, $t)}`} sub={o.phase ? paySay(x, $t, money) : o.why ?? date(o.at)} onPress={() => setPick(o.id)} />; }) : <EmptyNote text={$t('app.wallet.help_none', 'No payments yet.')} />}
    {d.refunds.map(r => <Row key={r.id} title={`${$t('app.wallet.refund', 'Refund')} ${r.ticket ?? ''} · ${refundWord(r.status)}`} sub={r.message ?? date(r.at)} />)}
    {tk?.items.map(x => <Row key={'t' + x.orderId} title={`${plainKind(x.what, $t)} · ${ticketWord(x.state)}`} sub={x.answer ?? date(x.at)} />)}
    {raji ? <Btn small kind="ghost" icon="spark" title={$t('app.wallet.help_raji', 'Ask RAJI about my payments')} onPress={() => openRoute('RajiAsk', { text: $t('app.wallet.help_raji_q', 'Help me with my payments') })} /> : null}
    {pick ? <><Steps key={pick} id={pick} /><Field label={$t('app.wallet.help_what', 'What went wrong with this payment?')} value={txt} onChangeText={setTxt} maxLength={500} />
      <Btn small title={$t('app.wallet.help_send', 'Write to finance')} disabled={txt.trim().length < 5} onPress={send} /></> : <Text style={T.small}>{$t('app.wallet.help_tap', 'Tap a payment to write to finance about it.')}</Text>}
  </> : null}</Part>;
}
/** The company bank account, only for people payBankTransfer is on for. */
function BankTransfer() {
  const on = useSwitch('payBankTransfer'); const [d] = useGet<{ payee: string; accountNo: string; ifsc: string; bank: string; note: string }>(on, '/me/pay/bank-transfer');
  if (!on || !d) return null;
  return <Part title={$t('app.wallet.bank', 'Pay by bank transfer')}><Row title={d.payee || d.bank} sub={`${d.accountNo} · ${d.ifsc}`} /><Text style={T.small}>{d.note}</Text></Part>;
}

export function MyWallet() {
  const { toast, show } = useToast();
  const any = ['myServiceCredits', 'payHelpDesk', 'payBankTransfer', 'payReminder', 'selfSpendLimit', 'walletFreeze', 'walletGoals', 'spendCategories', 'moneyStatement', 'savedPayees', 'upiAppMemory', 'familySpends', 'counterQr', 'cashbackList', 'sellerStatement', 'gstinCheck', 'supplySplit'].map(k => useSwitch(k)).some(Boolean);
  return <Screen><Header title={$t('app.wallet.title', 'My money tools')} sub={$t('app.wallet.sub', 'Limits, goals and your month. Nothing here pays or holds money.')} />
    {!any ? <EmptyNote text={$t('app.wallet.none_on', 'These tools are not switched on yet.')} /> : <>
      <Unpaid show={show} /><Limit show={show} /><Freeze show={show} /><Month show={show} /><Goals show={show} /><Payees /><UpiApp show={show} /><Family show={show} /><Seller /><CounterQr show={show} /><Cashback /><Credits /><GstTools /><PayHelp show={show} /><BankTransfer /><RajiHelpRow screen="MyWallet" />
    </>}{toast}
  </Screen>;
}
