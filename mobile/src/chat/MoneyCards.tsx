// Cards under a chat message: a UPI request (chatUpi, OFF) and how a shop order stands (bizCatalog; delivery with shopShipping, OFF).
// LoopVib holds no money here and never says "paid": the payer's own UPI app does the payment, and who asked closes the request.
import React, { useEffect, useState } from 'react';
import { Linking, Text, View } from 'react-native';
import { CBtn, CCard, CChip, CInput, ct } from './ui';
import { CC } from './theme';
import type { Msg } from './useChat';
import { ProofStrip } from './screens/OrderProof';
import { PhoneField, digitsOf, validPhone } from '../components/PhoneField';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { S } from '../theme/tokens';
import { paiseOf } from '../lib/chatToolRules';
import { rupees } from '../lib/locale';
import { SlowPay } from '../handy/live/Money';

type Show = (m: string, err?: boolean) => void;
const useOn = (k: string) => useConfig(x => (x.cfg.features as any)[k] === true);

/** Above the message box: ask this person for an amount. The first time, your UPI ID. */
export function UpiAsk({ cid, onClose, show }: { cid: string; onClose: () => void; show: Show }) {
  const [vpa, setVpa] = useState<string | null | undefined>(undefined); const [typed, setTyped] = useState(''); const [amount, setAmount] = useState(''); const [note, setNote] = useState(''); const [busy, setBusy] = useState(false);
  const split = useOn('splitBill');
  useEffect(() => { let live = true; call<{ upiId: string | null }>('GET', '/me/upi-id').then(r => { if (live) setVpa(r.upiId); }).catch(e => { if (live) { show(e.message, true); onClose(); } }); return () => { live = false; }; }, []);
  if (vpa === undefined) return null;
  const run = (p: Promise<any>, then: (r: any) => void) => { if (busy) return; setBusy(true); p.then(then).catch(e => show(e.message, true)).finally(() => setBusy(false)); };
  const paise = paiseOf(amount);
  return <CCard style={{ gap: S.sm, marginBottom: S.sm }}>
    <Text style={ct.h3}>{$t('app.chat.Upi.ask', 'Ask for money by UPI')}</Text>
    {vpa === null ? <>
      <CInput label={$t('app.chat.Upi.id', 'Your UPI ID')} placeholder={$t("app.chat.MoneyCards.name_bank", "name@bank")} autoCapitalize="none" autoCorrect={false} value={typed} onChangeText={setTyped} maxLength={320} />
      <Text style={ct.small}>{$t('app.chat.Upi.id_why', 'Only the person you ask gets it, inside their UPI app.')}</Text>
      <CBtn small title={$t('app.chat.Upi.id_save', 'Save')} disabled={busy || !typed.trim()} onPress={() => run(call('PUT', '/me/upi-id', { upiId: typed.trim() }), r => setVpa(r.upiId))} />
    </> : <>
      <CInput label={$t('app.chat.Upi.amount', 'Amount in rupees')} keyboardType="decimal-pad" value={amount} onChangeText={setAmount} maxLength={10} />
      <CInput label={$t('app.chat.Upi.note', 'What it is for (optional)')} value={note} onChangeText={setNote} maxLength={80} />
      <Text style={ct.small}>{$t('app.chat.Upi.to', 'Goes to {id}').replace('{id}', vpa)}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><CBtn small title={$t('app.chat.Upi.send', 'Send request')} disabled={busy || !paise} onPress={() => run(call('POST', `/conv/${cid}/upi-request`, { amount: paise, note: note.trim() }), onClose)} />
        {split ? <CBtn small kind="ghost" title={$t('app.chat.Upi.split', 'Split equally in this group')} disabled={busy || !paise} onPress={() => run(call('POST', `/conv/${cid}/upi-split`, { total: paise, note: note.trim() }), onClose)} /> : null}
        <CBtn small kind="ghost" title={$t('app.chat.Upi.other_id', 'Change UPI ID')} onPress={() => setVpa(null)} /></View>
    </>}
    <CBtn small kind="ghost" title={$t('app.chat.Upi.close', 'Close')} onPress={onClose} />
  </CCard>;
}

type Share = { id: string; to: string; amount: number; status: 'open' | 'settled' | 'cancelled'; markedPaid: boolean; mine: boolean };
/** A bill split in a group chat (splitBill, OFF): each share, and "I paid my share" for the payer. The asker closes each share. */
export function SplitCard({ sid, me, show }: { sid: string; me: boolean; show: Show }) {
  const sb = useOn('splitBill'), cu = useOn('chatUpi'); const on = sb && cu; const [d, setD] = useState<{ total: number; note?: string; iAsked?: boolean; items?: Share[] } | null>(null); const [busy, setBusy] = useState(false);
  const load = () => call<any>('GET', `/upi-splits/${sid}`).then(setD).catch(() => setD(null)); useEffect(() => { if (on) load(); }, [on, sid]);
  if (!on || !d) return null;
  const rows = d.items ?? []; const act = (p: Promise<any>) => { if (busy) return; setBusy(true); p.catch(e => show(e.message, true)).finally(() => { setBusy(false); load(); }); };
  const done = rows.filter(r => r.status === 'settled').length;
  return <CCard style={{ gap: S.sm, marginTop: S.xs, alignSelf: me ? 'flex-end' : 'flex-start', maxWidth: 300 }}>
    <Text style={ct.h3}>{$t('app.chat.Split.title', 'Split bill')} {rupees(d.total)}</Text>
    <Text style={ct.small}>{$t('app.chat.Split.count', '{n} of {m} shares closed').replace('{n}', String(done)).replace('{m}', String(rows.length))}</Text>
    {rows.map(r => <View key={r.id} style={{ gap: S.xs }}><Text style={ct.small}>{rupees(r.amount)} · {r.status === 'settled' ? $t('app.chat.Split.settled', 'closed') : r.status === 'cancelled' ? $t('app.chat.Upi.cancelled', 'Cancelled') : r.markedPaid ? $t('app.chat.Split.marked', 'marked paid by them') : $t('app.chat.Split.open', 'open')}{r.mine ? ' · ' + $t('app.chat.Split.you', 'your share') : ''}</Text>
      {r.mine && r.status === 'open' ? <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: S.sm }}><CBtn small title={$t('app.chat.Upi.pay', 'Pay with my UPI app')} disabled={busy} onPress={() => act(call<{ url: string }>('GET', `/upi-requests/${r.id}/link`).then(x => Linking.openURL(x.url)))} />
        {!r.markedPaid ? <CChip label={$t('app.chat.Split.i_paid', 'I paid my share')} onPress={() => act(call('POST', `/upi-requests/${r.id}/marked-paid`))} /> : null}</View> : null}
      {d.iAsked && r.status === 'open' ? <CChip label={$t('app.chat.Upi.got', 'I received it')} onPress={() => act(call('POST', `/upi-requests/${r.id}/status`, { status: 'settled' }))} /> : null}</View>)}
  </CCard>;
}

export function UpiCard({ rid, cid, me, show }: { rid: string; cid?: string; me: boolean; show: Show }) {
  const on = useOn('chatUpi'); const [d, setD] = useState<{ status: 'open' | 'settled' | 'cancelled'; amount: number; mine: boolean; known?: boolean; wait?: number } | null>(null); const [busy, setBusy] = useState(false);
  const load = () => call<any>('GET', `/upi-requests/${rid}`).then(setD).catch(() => setD(null)); useEffect(() => { if (on) load(); }, [on, rid]);
  if (!on || !d) return null;
  const pay = async () => { if (busy) return; setBusy(true); try { const r = await call<{ url: string }>('GET', `/upi-requests/${rid}/link`); await Linking.openURL(r.url).catch(() => show($t('app.chat.Upi.no_app', 'No UPI app was found on this phone'), true)); } catch (e: any) { show(e.message, true); load(); } setBusy(false); };
  const close = (status: 'settled' | 'cancelled') => { if (busy) return; setBusy(true); call('POST', `/upi-requests/${rid}/status`, { status }).catch(e => show(e.message, true)).finally(() => { setBusy(false); load(); }); };
  return <CCard style={{ gap: S.sm, marginTop: S.xs, alignSelf: me ? 'flex-end' : 'flex-start', maxWidth: 280 }}>
    <Text style={ct.h3}>{rupees(d.amount)}</Text>
    {d.status !== 'open' ? <Text style={ct.small}>{d.status === 'settled' ? $t('app.chat.Upi.settled', 'Closed by the person who asked') : $t('app.chat.Upi.cancelled', 'Cancelled')}</Text>
      : d.mine ? <><Text style={ct.small}>{$t('app.chat.Upi.check', 'Check your bank app for the money, then close this.')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><CChip label={$t('app.chat.Upi.got', 'I received it')} onPress={() => close('settled')} /><CChip label={$t('app.chat.Upi.cancel', 'Cancel request')} onPress={() => close('cancelled')} /></View></>
      : <SlowPay rid={rid} cid={cid} paise={d.amount} known={d.known} wait={d.wait}><CBtn small title={$t('app.chat.Upi.pay', 'Pay with my UPI app')} disabled={busy} onPress={pay} /><Text style={ct.small}>{$t('app.chat.Upi.pay_why', 'Pay only people you know. Check the name in your UPI app before you enter your PIN.')}</Text></SlowPay>}
  </CCard>;
}

type Order = { kind?: 'order' | 'booking'; status: string; role: 'shop' | 'buyer'; moves: string[] }; type Delivery = { state?: 'address' | 'shipped' | 'received'; name?: string; phone?: string; address?: string; courier?: string; tracking?: string; sellerVerified: boolean; couriers: string[] };
/** Under the newest message of an order: what each side can do next. */
export function OrderCard({ oid, me, show }: { oid: string; me: boolean; show: Show }) {
  const ship = useOn('shopShipping'); const [o, setO] = useState<Order | null>(null); const [d, setD] = useState<Delivery | null>(null); const [open, setOpen] = useState(false); const [busy, setBusy] = useState(false);
  const [name, setName] = useState(''); const [phone, setPhone] = useState(''); const [address, setAddress] = useState(''); const [courier, setCourier] = useState(''); const [track, setTrack] = useState('');
  const load = () => { call<Order>('GET', `/biz-orders/${oid}`).then(setO).catch(() => setO(null)); if (ship) call<Delivery>('GET', `/biz-orders/${oid}/delivery`).then(setD).catch(() => setD(null)); }; useEffect(load, [oid, ship]);
  if (!o) return null;
  const run = (p: Promise<any>) => { if (busy) return; setBusy(true); p.then(() => setOpen(false)).catch(e => show(e.message, true)).finally(() => { setBusy(false); load(); }); };
  const WORDS: Record<string, string> = { accepted: $t('app.chat.Order.accept', 'Accept order'), ready: $t('app.chat.Order.ready', 'Mark ready'), done: $t('app.chat.Order.done', 'Complete order'), cancelled: $t('app.chat.Order.cancel', 'Cancel order') };
  if (o.kind === 'booking') Object.assign(WORDS, { accepted: $t('app.chat.Order.accept_booking', 'Accept booking'), done: $t('app.chat.Order.done_booking', 'Complete booking'), cancelled: $t('app.chat.Order.cancel_booking', 'Cancel booking') });
  const buyer = o.role === 'buyer'; const early = ['new', 'accepted'].includes(o.status); const canAddress = ship && o.kind !== 'booking' && d && buyer && early && (!d.state || d.state === 'address'); const canShip = ship && o.kind !== 'booking' && d && !buyer && d.state === 'address' && ['accepted', 'ready'].includes(o.status);
  const proof = o.kind === 'booking' ? null : <ProofStrip key={o.status} oid={oid} me={me} show={show} />;      // a new status: what can be added is asked again
  if (!o.moves.length && !d?.state) return proof;
  return <>{proof}<CCard style={{ gap: S.sm, marginTop: S.xs, alignSelf: me ? 'flex-end' : 'flex-start', width: 280, maxWidth: '100%' }}>
    {d?.state ? <Text style={{ color: CC.ink }}>{d.state === 'address' ? $t('app.chat.Order.to', 'Deliver to: {a}').replace('{a}', `${d.name}, ${d.phone}, ${d.address}`) : `${d.state === 'received' ? $t('app.chat.Order.got', 'Received') : $t('app.chat.Order.sent', 'Shipped')} · ${d.courier} · ${d.tracking}`}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
      {o.moves.map(m => <CChip key={m} label={WORDS[m] ?? m} onPress={() => run(call('POST', `/biz-orders/${oid}/status`, { status: m }))} />)}
      {canAddress ? <CChip label={d!.state ? $t('app.chat.Order.change_address', 'Change address') : $t('app.chat.Order.add_address', 'Add delivery address')} active={open} onPress={() => { setName(d!.name ?? ''); setPhone(d!.phone ?? ''); setAddress(d!.address ?? ''); setOpen(!open); }} /> : null}
      {canShip ? <CChip label={$t('app.chat.Order.ship', 'Mark shipped')} active={open} onPress={() => d!.sellerVerified ? setOpen(!open) : show($t('app.chat.Order.verify', 'Verify your business first: add your PAN, GSTIN or Udyam in Trust'), true)} /> : null}
      {buyer && d?.state === 'shipped' ? <CChip label={$t('app.chat.Order.received', 'I received it')} onPress={() => run(call('POST', `/biz-orders/${oid}/received`))} /> : null}
    </View>
    {open && canAddress ? <>
      <CInput label={$t('app.chat.Order.name', 'Name')} value={name} onChangeText={setName} maxLength={80} /><PhoneField label={$t('app.chat.Order.phone', 'Mobile number')} value={phone} onChange={setPhone} />
      <CInput label={$t('app.chat.Order.address', 'Address, ending with the 6-digit PIN code')} value={address} onChangeText={setAddress} maxLength={300} multiline />
      <Text style={ct.small}>{$t('app.chat.Order.address_why', 'Only this shop sees your address.')}</Text>
      <CBtn small title={$t('app.chat.Order.save', 'Save address')} disabled={busy || !name.trim() || !validPhone(phone) || !address.trim()} onPress={() => run(call('PUT', `/biz-orders/${oid}/address`, { name: name.trim(), phone: digitsOf(phone), address: address.trim() }))} /></> : null}
    {open && canShip ? <>
      {d!.couriers.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{d!.couriers.map(c => <CChip key={c} label={c} active={courier === c} onPress={() => setCourier(c)} />)}</View> : <CInput label={$t('app.chat.Order.courier', 'Courier')} value={courier} onChangeText={setCourier} maxLength={60} />}
      <CInput label={$t('app.chat.Order.tracking', 'Tracking number')} autoCapitalize="characters" value={track} onChangeText={setTrack} maxLength={40} />
      <CBtn small title={$t('app.chat.Order.ship', 'Mark shipped')} disabled={busy || !courier.trim() || track.trim().length < 4} onPress={() => run(call('POST', `/biz-orders/${oid}/shipped`, { courier: courier.trim(), tracking: track.trim() }))} /></> : null}
  </CCard></>;
}
