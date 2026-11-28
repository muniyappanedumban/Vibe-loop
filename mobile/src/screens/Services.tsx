// #319 app side of the price book (#278/#318): pick services → server quote (frozen prices, GST, expiry) → hosted checkout
// (sandbox unless the owner turns live payments on server-side) → orders → receipt / tax invoice. No prices in the app:
// everything shown comes from GET /pricing and the quote. Refunds are shown per line from the server's status.
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, ActivityIndicator } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Tag, useToast } from '../components/UI';
import { call } from '../lib/api';
import { PaySheet, type PayOrder } from '../components/PaySheet';

type Item = { code: string; section: string; name: string; price: number; refundable: boolean; note?: string | null; slab?: any };
type Book = { version: number; currency: string; gstInclusive: boolean; minDirect: number; items: Item[] };
type QLine = { code: string; name: string; unitPrice: number; qty: number; amount: number; refundable: boolean; slab?: { type: string } };
type Quote = { id: string; lines: QLine[]; subtotal: number; discount: number; total: number; expiresAt: number; payDirect: boolean; message: string | null;
  gst: { applied: boolean; rateBps: number; taxable: number; tax: number } };
type OLine = QLine & { status: string };
type Order = { id: string; amount: number; status: string; at: number; paidAt?: number | null; testMode: boolean; lines: OLine[] };

export const inr = (paise: number) => `₹${(paise / 100).toLocaleString('en-IN', { minimumFractionDigits: paise % 100 ? 2 : 0, maximumFractionDigits: 2 })}`;
const when = (ms?: number | null) => (ms ? new Date(ms).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' }) : '');
const STATUS: Record<string, [string, string]> = { paid: ['Paid', C.money], pending: ['Waiting for payment', C.warn], created: ['Waiting for payment', C.warn],
  refunded: ['Refunded', C.inkSoft], refund_requested: ['Refund requested', C.warn], failed: ['Failed', C.danger], expired: ['Expired', C.inkSoft] };
const Status = ({ s }: { s: string }) => { const [l, c] = STATUS[s] ?? [s, C.inkSoft]; return <Tag label={l} color={c} />; };

export function ServiceShop({ navigation, route }: any) {
  const section = route?.params?.section as string | undefined;
  const [book, setBook] = useState<Book | null>(null); const [err, setErr] = useState<string | null>(null);
  const [qty, setQty] = useState<Record<string, number>>({}); const [q, setQ] = useState<Quote | null>(null); const [busy, setBusy] = useState(false);
  const [payOrder, setPayOrder] = useState<PayOrder | null>(null);
  const { toast, show } = useToast();
  const load = () => { setErr(null); call<Book>('GET', `/pricing${section ? `?section=${encodeURIComponent(section)}` : ''}`).then(setBook).catch(e => setErr(e.message)); };
  useEffect(load, [section]);
  const picked = Object.entries(qty).filter(([, n]) => n > 0);
  const getQuote = async () => {
    setBusy(true);
    try { setQ(await call<Quote>('POST', '/pricing/quote', { items: picked.map(([code, n]) => ({ code, qty: n })) })); }
    catch (e: any) { show(e?.message ?? 'Could not get a quote', 'err'); } finally { setBusy(false); }
  };
  const pay = async () => {
    if (!q) return; setBusy(true);
    try {
      const r = await call<any>('POST', `/pricing/quotes/${q.id}/confirm`, {});
      if (r.payUrl) setPayOrder({ payUrl: r.payUrl, orderId: r.orderId, testMode: r.testMode, amount: q.total });  // shared UPI-first checkout (#348)
      else navigation.navigate('ServiceOrders');
    } catch (e: any) { show(e?.message ?? 'Could not start payment', 'err'); if (/expired|changed/i.test(e?.message ?? '')) setQ(null); }
    finally { setBusy(false); }
  };
  const sections = book ? [...new Set(book.items.map(i => i.section))] : [];
  return <View style={{ flex: 1 }}><Screen>
    <Header title="Services" sub="Prices come from VibeLoop's price list. You see the exact total before you pay." />
    {err ? <View><Text style={[T.small, { color: C.danger }]}>{err}</Text><Btn small kind="ghost" title="Try again" onPress={load} /></View>
      : !book ? <ActivityIndicator color={C.violet} style={{ marginTop: 24 }} />
      : !book.items.length ? <Text style={T.small}>No paid services are open right now.</Text>
      : q ? <QuoteCard q={q} gstInclusive={book.gstInclusive} busy={busy} onPay={pay} onBack={() => setQ(null)} />
      : <>
        {sections.map(s => <View key={s} style={{ marginBottom: S.md }}>
          <Text style={[T.h3, { marginBottom: 6, textTransform: 'capitalize' }]}>{s.replace(/_/g, ' ')}</Text>
          {book.items.filter(i => i.section === s).map(i => <Card key={i.code} style={{ marginBottom: 8 }}>
            <View style={{ flexDirection: 'row', alignItems: 'center' }}>
              <View style={{ flex: 1 }}><Text style={{ fontWeight: '700', color: C.ink }}>{i.name}</Text>
                <Text style={T.small}>{i.slab ? 'from ' : ''}{inr(i.price)}{i.refundable ? ' · refundable' : ''}{i.note ? ` · ${i.note}` : ''}</Text></View>
              <Pressable accessibilityLabel={`Less ${i.name}`} onPress={() => setQty({ ...qty, [i.code]: Math.max(0, (qty[i.code] ?? 0) - 1) })} style={{ padding: 8 }}><Text style={T.h3}>−</Text></Pressable>
              <Text style={{ minWidth: 22, textAlign: 'center', color: C.ink }}>{qty[i.code] ?? 0}</Text>
              <Pressable accessibilityLabel={`More ${i.name}`} onPress={() => setQty({ ...qty, [i.code]: Math.min(99, (qty[i.code] ?? 0) + 1) })} style={{ padding: 8 }}><Text style={T.h3}>+</Text></Pressable>
            </View></Card>)}
        </View>)}
        <Text style={T.small}>{book.gstInclusive ? 'Prices include GST where it applies.' : 'GST is added where it applies.'} Paid services are for adults (18+).</Text>
        <Btn title={busy ? 'Getting your total…' : 'See total'} disabled={!picked.length || busy} onPress={getQuote} style={{ marginTop: S.md }} />
        <Btn kind="ghost" title="My service orders" onPress={() => navigation.navigate('ServiceOrders')} style={{ marginTop: 8 }} />
      </>}
  </Screen>{toast}<PaySheet order={payOrder} title="Pay for VibeLoop services" amount={payOrder?.amount} onClose={() => { setPayOrder(null); navigation.navigate('ServiceOrders'); }} /></View>;
}

function QuoteCard({ q, gstInclusive, busy, onPay, onBack }: { q: Quote; gstInclusive: boolean; busy: boolean; onPay: () => void; onBack: () => void }) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(t); }, []);
  const left = Math.max(0, Math.round((q.expiresAt - now) / 1000));
  return <Card>
    <Text style={T.h3}>Your quote</Text>
    {q.lines.map(l => <View key={l.code} style={{ flexDirection: 'row', marginTop: 6 }}><Text style={{ flex: 1, color: C.ink }}>{l.name} × {l.qty}{l.slab ? ` (${l.slab.type} pricing)` : ''}</Text><Text style={{ color: C.ink }}>{inr(l.amount)}</Text></View>)}
    {q.discount > 0 && <View style={{ flexDirection: 'row', marginTop: 6 }}><Text style={{ flex: 1, color: C.ink }}>Discount</Text><Text style={{ color: C.money }}>−{inr(q.discount)}</Text></View>}
    {q.gst.applied && <Text style={[T.small, { marginTop: 6 }]}>Includes GST {q.gst.rateBps / 100}%: {inr(q.gst.tax)} on {inr(q.gst.taxable)}</Text>}
    {!q.gst.applied && <Text style={[T.small, { marginTop: 6 }]}>{gstInclusive ? 'No GST charged on this order.' : ''}</Text>}
    <View style={{ flexDirection: 'row', marginTop: 10 }}><Text style={[T.h3, { flex: 1 }]}>Total</Text><Text style={T.h3}>{inr(q.total)}</Text></View>
    <Text style={[T.small, { marginTop: 6 }]}>{left > 0 ? `This price is held for ${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}.` : 'This quote has expired — go back for a new one.'}</Text>
    {q.message && <Text style={[T.small, { color: C.warn, marginTop: 6 }]}>{q.message}</Text>}
    <Btn title={busy ? 'Starting checkout…' : `Pay ${inr(q.total)}`} disabled={busy || left <= 0 || !q.payDirect} onPress={onPay} style={{ marginTop: S.md }} />
    <Btn kind="ghost" title="Change items" onPress={onBack} style={{ marginTop: 8 }} />
  </Card>;
}

export function ServiceOrders({ navigation }: any) {
  const [xs, setXs] = useState<Order[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { setErr(null); call<Order[]>('GET', '/me/service-orders').then(setXs).catch(e => setErr(e.message)); };
  useEffect(load, []);
  return <View style={{ flex: 1 }}><Screen>
    <Header title="Service orders" sub="Payments for VibeLoop services, with receipts and refund status" />
    {err ? <View><Text style={[T.small, { color: C.danger }]}>{err}</Text><Btn small kind="ghost" title="Try again" onPress={load} /></View>
      : !xs ? <ActivityIndicator color={C.violet} style={{ marginTop: 24 }} />
      : !xs.length ? <Text style={T.small}>No service orders yet.</Text>
      : xs.map(o => <Card key={o.id} style={{ marginBottom: 8 }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}><Text style={[T.h3, { flex: 1 }]}>{inr(o.amount)}</Text>{o.testMode && <Tag label="TEST" color={C.warn} />}<Status s={o.status} /></View>
        <Text style={T.small}>{o.lines.map(l => `${l.name} × ${l.qty}`).join(', ')}</Text>
        <Text style={T.small}>{when(o.paidAt ?? o.at)}</Text>
        {o.lines.filter(l => l.status !== o.status && l.status !== 'pending').map(l => <Text key={l.code} style={T.small}>{l.name}: {(STATUS[l.status] ?? [l.status])[0]}</Text>)}
        {o.status === 'paid' && <Btn small kind="ghost" title="Receipt" style={{ marginTop: 6 }} onPress={() => navigation.navigate('ServiceReceipt', { id: o.id })} />}
      </Card>)}
  </Screen></View>;
}

export function ServiceReceipt({ route }: any) {
  const id = route?.params?.id as string; const [r, setR] = useState<any>(null); const [err, setErr] = useState<string | null>(null);
  useEffect(() => { call<any>('GET', `/me/service-orders/${encodeURIComponent(id)}/receipt`).then(setR).catch(e => setErr(e.message)); }, [id]);
  return <View style={{ flex: 1 }}><Screen>
    <Header title={r?.invoice ? 'Tax invoice' : 'Receipt'} sub={r ? r.receiptNo : undefined} />
    {err ? <Text style={[T.small, { color: C.danger }]}>{err}</Text> : !r ? <ActivityIndicator color={C.violet} style={{ marginTop: 24 }} /> : <Card>
      {r.testMode && <Tag label="TEST PAYMENT — not a real charge" color={C.warn} />}
      <Text style={[T.small, { marginTop: 6 }]}>{r.seller?.name}{r.seller?.gstin ? ` · GSTIN ${r.seller.gstin}` : ''}</Text>
      {r.seller?.address && <Text style={T.small}>{r.seller.address}</Text>}
      <Text style={T.small}>Paid {when(r.paidAt)} · {r.provider}</Text>
      {r.lines.map((l: OLine) => <View key={l.code} style={{ flexDirection: 'row', marginTop: 6 }}><Text style={{ flex: 1, color: C.ink }}>{l.name} × {l.qty}</Text><Text style={{ color: C.ink }}>{inr(l.amount)}</Text></View>)}
      {r.tax && <Text style={[T.small, { marginTop: 6 }]}>Taxable {inr(r.tax.taxable)} · {r.tax.igst ? `IGST ${inr(r.tax.igst)}` : `CGST ${inr(r.tax.cgst)} + SGST ${inr(r.tax.sgst)}`} ({r.tax.rateBps / 100}%) · place of supply {r.tax.placeOfSupply}</Text>}
      <View style={{ flexDirection: 'row', marginTop: 10 }}><Text style={[T.h3, { flex: 1 }]}>Total</Text><Text style={T.h3}>{inr(r.total)}</Text></View>
      <Text style={[T.small, { marginTop: 6 }]}>{r.note}</Text>
    </Card>}
  </Screen></View>;
}
