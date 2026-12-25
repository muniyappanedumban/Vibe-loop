// Gift cards (owner 19 Dec, shopGifts OFF): the balance, buy one for yourself or send one by @ID. Paid on the usual payment page; it counts only
// when the server confirms the payment. It pays a whole shop order at checkout.
import React, { useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../../theme/tokens';
import { Btn, Card, Field, Header, Row } from '../../components/UI';
import { PaySheet } from '../../components/PaySheet';
import { LinearGradient } from 'expo-linear-gradient';
import { call } from '../../lib/api';
import { t as $t } from '../../lib/config';
import { inr, date } from '../../lib/locale';
import { usePayShown } from '../../lib/payShown';
import { gap, ShopPage, useLoad } from './bits';
const K = 'app.shop.gifts.';
type Gifts = { left: number; days: number; lines: { id: string; kind: string; amount: number; why: string; at: number }[] };
const newKey = () => `g${Date.now().toString(36)}${Math.random().toString(36).slice(2, 10)}`;

export function ShopGifts() {
  const { d, load, state } = useLoad(() => call<Gifts>('GET', '/shop/gifts'), []); const sold = usePayShown('shop_wallet');
  const [amt, setAmt] = useState(''); const [to, setTo] = useState(''); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null); const key = useRef(newKey());
  const [order, setOrder] = useState<any>(null);
  const buy = async () => { const n = Math.round(Number(amt) * 100); if (!n || busy) return; setBusy(true); setMsg(null);
    try { const r = await call<any>('POST', '/shop/gifts', { amount: n, key: key.current, ...(to.trim() ? { to: to.trim() } : {}) }); key.current = newKey(); setOrder({ ...r, amount: n }); }
    catch (e: any) { setMsg(e?.message ?? ''); } finally { setBusy(false); } };
  return <ShopPage onRefresh={load}><Header title={$t(K + 'title', 'Gift cards')} />{state}
    {d ? <>
      <LinearGradient colors={[C.money, C.violet]} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={{ borderRadius: 22, padding: S.md }}><Text style={[T.small, { color: C.white, fontWeight: '700' }]}>{$t(K + 'balance', 'Gift balance')}</Text><Text style={{ color: C.white, fontSize: 30, fontWeight: '800' }}>{inr(d.left)}</Text></LinearGradient>
      <Text style={[T.small, gap]}>{$t(K + 'left', 'Your gift balance pays a whole shop order. It lasts {n} days.').replace('{n}', String(d.days))}</Text>
      {sold ? <Card style={gap}><Text style={T.h3}>{$t(K + 'buy', 'Buy or send a gift card')}</Text>
        <Field label={$t(K + 'amount', 'Amount in ₹')} value={amt} onChangeText={v => setAmt(v.replace(/[^\d]/g, '').slice(0, 6))} keyboardType="number-pad" />
        <Field label={$t(K + 'to', 'Send to @ID (empty: for me)')} value={to} onChangeText={setTo} autoCapitalize="none" maxLength={40} />
        <Btn title={$t(K + 'pay', 'Pay')} disabled={busy || !amt} onPress={buy} />
        {msg ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: S.xs }]}>{msg}</Text> : null}</Card> : null}
      {d.lines.length ? <Card style={gap}>{d.lines.map(x => <Row key={x.id} icon={x.amount > 0 ? 'gift' : 'cash'} title={x.why || x.kind} sub={date(new Date(x.at), { day: 'numeric', month: 'numeric', year: 'numeric' })} right={<Text style={{ fontWeight: '700', color: x.amount > 0 ? C.money : C.ink }}>{inr(x.amount)}</Text>} />)}</Card> : null}
    </> : null}
    <PaySheet order={order} title={$t(K + 'title', 'Gift cards')} onClose={() => { setOrder(null); void load(); }} />
  </ShopPage>;
}
