// R149: the job posting fee and the meeting fee (fees.jobPostingFee, fees.meetingFee, OFF). Shown only after the server answered 402
// (the fee is asked): the admin's prices for this kind (GET /pricing?section=), one is chosen, a quote is made, small amounts are paid
// with service credits and the rest on the payment page (PaySheet). The form then sends again with the paid order. With payments not
// open, the server's own words say so; nothing is charged and nothing is posted.
import { payTitle, usePayShown } from '../lib/payShown';
import { VerifyCard, type VerifyKind } from './VerifyCard';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { call } from '../lib/api';
import { t as $t } from '../lib/config';
import { Btn, Card, Chip } from './UI';
import { PaySheet, type PayOrder } from './PaySheet';
import { S, T } from '../theme/tokens';

type Item = { code: string; name: string; price: number };
const rupees = (p: number) => `₹${(p / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;

export function WorkFee({ sections, title, onPaid, kind }: { sections: string[]; title: string; onPaid: (orderId: string) => void; kind?: VerifyKind }) {
  const shown = usePayShown('service'); const [items, setItems] = useState<Item[] | null>(null); const [pick, setPick] = useState<string | null>(null);
  const [order, setOrder] = useState<(PayOrder & { orderId?: string }) | null>(null); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { let live = true;
    Promise.all(sections.map(s => call<{ items: Item[] }>('GET', `/pricing?section=${encodeURIComponent(s)}`).then(r => r.items).catch(() => [] as Item[])))
      .then(all => { if (live) { const xs = all.flat(); setItems(xs); setPick(xs[0]?.code ?? null); } }); return () => { live = false; }; }, [sections.join(',')]);
  const pay = async () => {
    if (!pick) return; setBusy(true); setMsg(null);
    try {
      const q = await call<any>('POST', '/pricing/quote', { items: [{ code: pick }] });
      if (q.total < (q.minDirect ?? 1000)) { const r = await call<any>('POST', `/pricing/quotes/${q.id}/pay-credits`); onPaid(r.orderId); return; }
      const r = await call<any>('POST', `/pricing/quotes/${q.id}/confirm`, {}); setOrder({ ...r, amount: q.total });
    } catch (e: any) { setMsg(e?.status ? e.message : $t('app.components.WorkFee.not_open', 'Payment isn’t open yet, so this can’t be sent while the fee is asked. Nothing was charged.')); }
    finally { setBusy(false); }
  };
  const check = async () => {
    if (!order?.orderId) return; setBusy(true);
    try { const o = await call<any>('GET', `/me/orders/${encodeURIComponent(order.orderId)}`); if (o.status === 'paid') { setOrder(null); onPaid(order.orderId); } else setMsg($t('app.components.WorkFee.not_paid_yet', 'The payment hasn’t come through yet. Try again in a moment.')); }
    catch (e: any) { setMsg(e.message); } finally { setBusy(false); }
  };
  if (!shown && !order) return null;      // a payment under way can still be finished
  return <Card style={{ marginTop: S.md }}>
    {kind && items?.length ? <View style={{ marginBottom: S.sm }}><VerifyCard kind={kind} amount={items.find(i => i.code === pick)?.price ?? null} /></View> : null}
    <Text style={T.h3}>{title}</Text>
    <Text style={[T.small, { marginTop: 4 }]}>{$t('app.components.WorkFee.why', 'LoopVib asks a fee for this. Paying doesn’t mean it is approved. People you invite or who apply never pay.')}</Text>
    {items === null ? null : !items.length ? <Text style={[T.small, { marginTop: S.sm }]}>{$t('app.components.WorkFee.no_prices', 'No price is set for this yet, so it can’t be paid. Try again later.')}</Text>
      : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}>{items.map(i => <Chip key={i.code} label={`${i.name} · ${rupees(i.price)}`} active={pick === i.code} onPress={() => setPick(i.code)} />)}</View>}
    {items?.length ? <Btn title={payTitle(rupees(items.find(i => i.code === pick)?.price ?? 0))} disabled={busy || !pick} onPress={pay} style={{ marginTop: S.sm }} /> : null}
    {order?.orderId ? <Btn kind="ghost" title={$t('app.components.WorkFee.paid_check', 'I’ve paid: send it')} disabled={busy} onPress={check} style={{ marginTop: 6 }} /> : null}
    {msg ? <Text style={[T.small, { marginTop: 6 }]} accessibilityRole="alert">{msg}</Text> : null}
    <PaySheet order={order} title={title} onClose={() => setOrder(o => o ? { ...o, payUrl: undefined } : o)} />
  </Card>;
}
