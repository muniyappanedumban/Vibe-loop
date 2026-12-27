// Pay to the company's UPI ID (owner 21 Dec; backend pay_direct.py, payDirectUpi OFF): open the person's own UPI app or show the QR,
// then type the 12-digit UTR the UPI app shows. Our team checks it against the bank; nothing here says "paid".
// Also: cancel a payment that isn't paid, and tell us about a problem with a UPI payment (company or store).
import React, { useEffect, useState } from 'react';
import { Linking, Text, TextInput, View } from 'react-native';
import QRCode from 'react-native-qrcode-svg';
import * as Clipboard from 'expo-clipboard';
import { Btn, Card } from './UI';
import { C, S, T } from '../theme/tokens';
import { call } from '../lib/api';
import { t as $t } from '../lib/config';
import { dateTime, rupees } from '../lib/locale';

export type Direct = { intent?: string; upiId?: string; payee?: string; accounts?: { id: string; upiId: string; name: string }[]; amount?: number; utr?: string | null; /** when an unpaid payment ends */ until?: number; /** it ended: only the number of a payment that was made can be sent */ late?: boolean };
type Show = (m: string, k?: 'ok' | 'err') => void;
const K = 'app.directPay.';

/** said: the page above has told the person already that their UTR was not found. */
export function DirectPay({ orderId, d: given, onDone, show, said }: { orderId: string; d: Direct; onDone: () => void; show: Show; said?: boolean }) {
  const [other, setOther] = useState<Direct | null>(null); const d: Direct = other && !given.utr ? { ...given, ...other } : given;      // another UPI ID of ours, chosen here; the server keeps the choice
  const pick = (id: string) => { setBusy(true); call<Direct>('POST', `/me/orders/${encodeURIComponent(orderId)}/upi-account`, { id }).then(setOther, e => show(e?.message ?? 'Something went wrong', 'err')).finally(() => setBusy(false)); };
  const [utr, setUtr] = useState(''); const [busy, setBusy] = useState(false); const [payNow, setPayNow] = useState(false);
  const send = async () => {
    if (!/^\d{12}$/.test(utr)) return show($t(K + 'twelve', 'A UTR is 12 digits'), 'err');
    setBusy(true); try { await call('POST', `/me/orders/${encodeURIComponent(orderId)}/utr`, { utr }); show($t(K + 'sent', 'Sent. Our team checks it with the bank'), 'ok'); onDone(); }
    catch (e: any) { show(e?.message ?? 'Something went wrong', 'err'); } finally { setBusy(false); }
  };
  const wrong = d.utr === 'refused' && !!d.intent;      // our team found no money with that number: it can be sent again. The code to pay comes only when asked for, so nobody pays twice
  const over = d.late === true && d.utr !== 'waiting' && d.utr !== 'paid';
  if (d.utr && !wrong && !over) return <Card><Text style={T.body}>{d.utr === 'waiting' ? $t(K + 'checking', 'We have your UTR and are checking it with the bank.') : d.utr === 'refused' ? $t(K + 'refused', 'We could not find this payment. Check the UTR in your UPI app, or tell us below.') : $t(K + 'done', 'Checked.')}</Text></Card>;
  if (!d.intent && !over) return null;
  const typeIt = <>
    <Text style={T.small}>{wrong ? $t(K + 'utr_again', 'Type the 12-digit UTR (reference) your UPI app shows for this payment') : $t(K + 'utr_line', 'After paying, type the 12-digit UTR (reference) your UPI app shows')}</Text>
    <TextInput value={utr} onChangeText={v => setUtr(v.replace(/\D/g, '').slice(0, 12))} keyboardType="number-pad" maxLength={12} placeholder="123456789012" placeholderTextColor={C.inkSoft}
      accessibilityLabel={$t(K + 'utr', 'UTR')} style={{ borderWidth: 1, borderColor: C.line, borderRadius: 10, padding: S.sm, marginVertical: S.sm, color: C.ink, minHeight: 44 }} />
    <Btn title={$t(K + 'send', 'Send UTR')} disabled={busy || utr.length !== 12} onPress={() => { void send(); }} />
  </>;
  if (over) return <Card><Text style={[T.body, { marginBottom: S.sm }]}>{d.utr === 'refused' ? $t(K + 'not_found', "We couldn't find a payment with the UTR you sent. Look at the 12 digits in your UPI app and send them again.") : $t(K + 'late', 'Did you pay? Send us the UTR and we look for the money.')}</Text>{typeIt}</Card>;
  if (wrong && !payNow) return <Card>
    {said ? null : <Text accessibilityRole="alert" style={[T.body, { marginBottom: S.sm }]}>{$t(K + 'not_found', "We couldn't find a payment with the UTR you sent. Look at the 12 digits in your UPI app and send them again.")}</Text>}
    {typeIt}
    <Btn small kind="ghost" title={$t(K + 'not_paid', "I haven't paid yet")} onPress={() => setPayNow(true)} style={{ marginTop: S.sm, alignSelf: 'flex-start' }} />
  </Card>;
  return <Card>
    <Text style={[T.body, { fontWeight: '700' }]}>{$t(K + 'title', 'Pay with your UPI app')}</Text>
    {d.amount ? <Text style={T.h1}>{rupees(d.amount)}</Text> : null}
    {(d.accounts?.length ?? 0) > 1 && !given.utr ? <View accessibilityRole="radiogroup" style={{ marginVertical: S.sm }}><Text style={T.small}>{$t(K + 'choose', 'Pay to')}</Text>{d.accounts!.map(a => <Btn key={a.id} small kind={a.upiId === d.upiId ? 'ink' : 'ghost'} disabled={busy} title={a.name && a.name !== a.upiId ? `${a.name} · ${a.upiId}` : a.upiId} onPress={() => { if (a.upiId !== d.upiId) pick(a.id); }} style={{ marginTop: S.xs }} />)}</View> : null}
    <Text style={[T.small, { marginBottom: S.sm }]}>{$t(K + 'to', 'To {id}. Your UPI app asks for your PIN; we never do.').replace('{id}', d.payee ? `${d.payee}, ${d.upiId ?? ''}` : d.upiId ?? '')}</Text>
    {d.upiId ? <Btn small kind="ghost" icon="copy" title={$t(K + 'copy_id', 'Copy the UPI ID')} style={{ alignSelf: 'flex-start', marginBottom: S.sm }} onPress={() => { Clipboard.setStringAsync(d.upiId!).then(() => show($t('app.pay.copied', 'Copied'), 'ok'), () => show($t('app.pay.not_copied', 'It could not be copied.'), 'err')); }} /> : null}
    <Btn title={$t(K + 'open', 'Open my UPI app')} disabled={busy} onPress={() => { void Linking.openURL(d.intent!).catch(() => show($t(K + 'noapp', 'No UPI app opened. Scan the code with another phone'), 'err')); }} />
    <View style={{ alignItems: 'center', marginVertical: S.md }} accessible accessibilityLabel={$t(K + 'qr', 'UPI code to scan with another phone')}><QRCode value={d.intent!} size={168} /></View>
    {typeIt}
    {d.until ? <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'until', 'You can pay until {d}.').replace('{d}', dateTime(new Date(d.until), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }))}</Text> : null}
  </Card>;
}

/** The same for a page that knows only the order (the joining fee). Nothing is shown for a payment that has its own page. */
export function DirectFor({ orderId, onDone, show, said }: { orderId: string; onDone: () => void; show: Show; said?: boolean }) {
  const [d, setD] = useState<Direct | null>(null); const load = () => { call<{ direct?: Direct }>('GET', `/me/orders/${encodeURIComponent(orderId)}`).then(o => setD(o.direct ?? null), () => {}); };
  useEffect(load, [orderId]);
  return d ? <DirectPay orderId={orderId} d={d} show={show} said={said} onDone={() => { load(); onDone(); }} /> : null;
}

export function CancelPay({ orderId, onDone, show }: { orderId: string; onDone: () => void; show: Show }) {
  const [sure, setSure] = useState(false); const [busy, setBusy] = useState(false);
  return <Btn small kind={sure ? 'danger' : 'ghost'} disabled={busy} title={sure ? $t(K + 'cancel_yes', 'Yes, cancel this payment') : $t(K + 'cancel', 'Cancel this payment')}
    onPress={() => { if (!sure) return setSure(true); setBusy(true); call('POST', `/me/orders/${encodeURIComponent(orderId)}/cancel`, {}).then(() => { show($t(K + 'cancelled', 'Cancelled. Nothing more can be paid on it'), 'ok'); onDone(); }, e => show(e?.message ?? 'Something went wrong', 'err')).finally(() => setBusy(false)); }} />;
}

const WHAT: [string, string][] = [['paid_not_seen', 'I paid and it isn\'t shown'], ['no_refund', 'The store hasn\'t given my money back'], ['wrong_amount', 'I paid a different amount']];
export function PayProblem({ orderId, show }: { orderId: string; show: Show }) {
  const [open, setOpen] = useState(false); const [what, setWhat] = useState('paid_not_seen'); const [text, setText] = useState(''); const [busy, setBusy] = useState(false);
  if (!open) return <Btn small kind="ghost" title={$t(K + 'problem', 'A problem with this UPI payment?')} onPress={() => setOpen(true)} />;
  return <Card>
    {WHAT.map(([k, n]) => <Btn key={k} small kind={what === k ? 'ink' : 'ghost'} title={$t(K + k, n)} onPress={() => setWhat(k)} style={{ marginBottom: S.xs }} />)}
    <TextInput value={text} onChangeText={setText} multiline maxLength={500} placeholder={$t(K + 'tell', 'What happened? Time, amount, UTR')} placeholderTextColor={C.inkSoft}
      style={{ borderWidth: 1, borderColor: C.line, borderRadius: 10, padding: S.sm, marginVertical: S.sm, color: C.ink, minHeight: 72, textAlignVertical: 'top' }} accessibilityLabel={$t(K + 'tell_label', 'What happened')} />
    <Btn title={$t(K + 'tell_send', 'Send to our team')} disabled={busy || text.trim().length < 5} onPress={() => { setBusy(true); call('POST', '/me/pay-problems', { orderId, what, text: text.trim() }).then(() => { setOpen(false); show($t(K + 'told', 'Sent. We answer in your notices'), 'ok'); }, e => show(e?.message ?? 'Something went wrong', 'err')).finally(() => setBusy(false)); }} />
  </Card>;
}

/** A shop order paid straight to the store's own UPI ID (pay way seller_upi): the money goes to the store; refunds come from the store. */
export function SellerPay({ orderId, show }: { orderId: string; show: Show }) {
  const [d, setD] = useState<{ intent: string; store: string; note: string } | null>(null); const [busy, setBusy] = useState(false);
  const load = () => { setBusy(true); call<{ intent: string; store: string; note: string }>('GET', `/shop/orders/${encodeURIComponent(orderId)}/seller-upi`).then(setD, e => show(e?.message ?? 'Something went wrong', 'err')).finally(() => setBusy(false)); };
  if (!d) return <Btn title={$t(K + 'seller_open', 'Pay the store by UPI')} disabled={busy} onPress={load} />;
  return <Card>
    <Text style={[T.body, { fontWeight: '700' }]}>{$t(K + 'seller_title', 'Pay {s} with your UPI app').replace('{s}', d.store)}</Text>
    <Text style={[T.small, { marginBottom: S.sm }]}>{$t(K + 'seller_note', 'This money goes straight to the store. Refunds come from the store; we keep the record and step in if it doesn\'t.')}</Text>
    <Btn title={$t(K + 'open', 'Open my UPI app')} onPress={() => { void Linking.openURL(d.intent).catch(() => show($t(K + 'noapp', 'No UPI app opened. Scan the code with another phone'), 'err')); }} />
    <View style={{ alignItems: 'center', marginVertical: S.md }} accessible accessibilityLabel={$t(K + 'qr', 'UPI code to scan with another phone')}><QRCode value={d.intent} size={168} /></View>
    <PayProblem orderId={orderId} show={show} />
  </Card>;
}
