// vl5 (owner yes 21 Dec, vl4 Business ideas 1, 4, 5, 11): store desk money helpers; server backend/app/biz_money.py.
// Every card shows only while its switch is on. Read-only totals; nothing is paid or filed here.
import React, { useCallback, useEffect, useState } from 'react';
import { Share, Text, View } from 'react-native';
import { Btn, Card, Row, Section } from '../components/UI';
import { RajiHelpRow } from '../components/RajiHelpRow';
import { call } from '../lib/api';
import { rupeeText } from '../lib/applyFee';
import { t as $t, useSwitch } from '../lib/config';
import { C, S, T } from '../theme/tokens';
import { failed } from './storeKit';

const K = 'app.bizmoney.'; const gap = { marginTop: S.sm };
const ym = () => new Date(Date.now() + 19_800_000).toISOString().slice(0, 7);
function useGet<X>(on: boolean, url: string) {
  const [v, setV] = useState<X | null>(null); const [e, setE] = useState<string | null>(null);
  const load = useCallback(() => { if (on) call<X>('GET', url).then(x => { setV(x); setE(null); }).catch(x => setE(failed(x))); }, [on, url]);
  useEffect(load, [load]); return { v, e, load };
}
type Morning = { ordersToday: number; waiting: number; creditOpen: number; cashYesterday: number; raji: string };
type Gst = { month: string; rates: { ratePct: number; taxable: number; gst: number; lines: number }[]; total: { taxable: number; gst: number }; note: string };
type Close = { orders: number; byWay: Record<string, number>; total: number; cashSales: number; cashWritten: number; gap: number; raji: string };

export function StoreOwnerMoney({ id, show }: { id: string; show: (m: string, k?: any) => void }) {
  const on = { m: useSwitch('bizMorning'), g: useSwitch('bizGstMonth'), c: useSwitch('bizClosing') };
  const u = `/shop/stores/${encodeURIComponent(id)}`; const m = ym();
  const mo = useGet<Morning>(on.m, `${u}/morning`), gs = useGet<Gst>(on.g, `${u}/gst-month?month=${m}`), cl = useGet<Close>(on.c, `${u}/closing`);
  if (!on.m && !on.g && !on.c) return null;
  const line = (k: string, v: string, warn = false) => <View key={k} style={{ flexDirection: 'row', justifyContent: 'space-between', paddingVertical: 3 }}><Text style={T.small}>{k}</Text><Text style={[T.small, { fontWeight: '700', color: warn ? C.danger : C.ink }]}>{v}</Text></View>;
  return <Section title={$t(K + 'title', 'Store money')}>
    {on.m ? <Card>{mo.e ? <Text style={[T.small, { color: C.danger }]}>{mo.e}</Text> : !mo.v ? <Text style={T.small}>…</Text> : <>
      <Text style={T.h3}>{$t(K + 'morning', 'This morning')}</Text>
      {line($t(K + 'today', 'Orders today'), String(mo.v.ordersToday))}{line($t(K + 'waiting', 'Waiting'), String(mo.v.waiting), mo.v.waiting > 0)}
      {line($t(K + 'credit', 'Open in credit book'), rupeeText(mo.v.creditOpen))}{line($t(K + 'cash_y', 'Cash written yesterday'), rupeeText(mo.v.cashYesterday))}
      <Text style={[T.small, gap]}>{`RAJI: ${mo.v.raji}`}</Text></>}</Card> : null}
    {on.c ? <Card style={gap}>{cl.e ? <Text style={[T.small, { color: C.danger }]}>{cl.e}</Text> : !cl.v ? <Text style={T.small}>…</Text> : <>
      <Text style={T.h3}>{$t(K + 'closing', 'Closing today')}</Text>
      {!cl.v.orders ? <Text style={T.small}>{$t(K + 'no_orders', 'No orders today yet.')}</Text> : Object.entries(cl.v.byWay).map(([w, n]) => line(w.replace(/_/g, ' '), rupeeText(n)))}
      {line($t(K + 'total', 'Total'), rupeeText(cl.v.total))}{line($t(K + 'cash_sales', 'Cash sales'), rupeeText(cl.v.cashSales))}{line($t(K + 'cash_written', 'Cash written'), rupeeText(cl.v.cashWritten))}
      {cl.v.gap ? line($t(K + 'gap', 'Difference'), rupeeText(cl.v.gap), true) : null}
      <Text style={[T.small, gap]}>{`RAJI: ${cl.v.raji}`}</Text>
      <Btn small kind="ghost" title={$t(K + 'refresh', 'Refresh')} style={{ marginTop: S.sm, alignSelf: 'flex-start' }} onPress={cl.load} /></>}</Card> : null}
    {on.g ? <Card style={gap}>{gs.e ? <Text style={[T.small, { color: C.danger }]}>{gs.e}</Text> : !gs.v ? <Text style={T.small}>…</Text> : <>
      <Text style={T.h3}>{$t(K + 'gst', 'GST this month')}</Text>
      {!gs.v.rates.length ? <Text style={T.small}>{$t(K + 'no_sales', 'No delivered sales this month yet.')}</Text> : gs.v.rates.map(r => <Row key={r.ratePct} icon="book" title={`${r.ratePct}% · ${r.lines} ${$t(K + 'lines', 'lines')}`} sub={`${$t(K + 'taxable', 'Taxable')} ${rupeeText(r.taxable)}`} right={<Text style={T.body}>{rupeeText(r.gst)}</Text>} />)}
      {line($t(K + 'gst_total', 'GST total'), rupeeText(gs.v.total.gst))}
      <Text style={[T.small, gap]}>{gs.v.note}</Text>
      <Btn small kind="ghost" title={$t(K + 'share', 'Share with my accountant')} style={{ marginTop: S.sm, alignSelf: 'flex-start' }}
        onPress={() => Share.share({ message: [`GST ${gs.v!.month}`, ...gs.v!.rates.map(r => `${r.ratePct}%: taxable ${rupeeText(r.taxable)}, GST ${rupeeText(r.gst)}`), `Total GST ${rupeeText(gs.v!.total.gst)}`].join('\n') }).catch(() => show($t(K + 'share_failed', 'Could not share'), 'err'))} /></>}</Card> : null}
  <RajiHelpRow screen="StoreMoney" />
  </Section>;
}

/** A credit-book row's reminder button (bizKhataNudge). */
export function KhataRemind({ id, buyer, show }: { id: string; buyer: string; show: (m: string, k?: any) => void }) {
  const on = useSwitch('bizKhataNudge'); const [busy, setBusy] = useState(false);
  if (!on) return null;
  return <Btn small kind="ghost" title={$t(K + 'remind', 'Remind')} disabled={busy} onPress={async () => { setBusy(true);
    try { await call('POST', `/shop/stores/${encodeURIComponent(id)}/khata/${encodeURIComponent(buyer)}/remind`); show($t(K + 'reminded', 'Reminder sent')); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } }} />;
}
