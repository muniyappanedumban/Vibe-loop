// Paying for a booked service (features.servicePay, OFF; server: service_pay.py). One question for the whole list; the server decides what can be paid and the
// price is its own. Paid only after the payment service confirms it; this never marks anything paid. Closed: no line and no button.
import { usePayShown } from '../lib/payShown';
import React, { useCallback, useEffect, useState } from 'react';
import { AppState, Text, View } from 'react-native';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { T } from '../theme/tokens';
import { Btn } from './UI';
import { PaySheet, type PayOrder } from './PaySheet';

type One = { amount: number; state: 'wait' | 'due' | 'begun' | 'paid' | 'back' | 'off'; mine: boolean; canPay: boolean };
const rupees = (p: number) => `₹${(p / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;

/** The payments of my bookings, by meeting. Asked again when the app comes back (the payment page is outside). `again`: anything that changes when the list does. */
export function useBookingPay(again?: unknown) {
  const on = useConfig(x => (x.cfg.features as any).servicePay === true); const [items, setItems] = useState<Record<string, One>>({});
  const load = useCallback(() => { if (on) call<{ items: Record<string, One> }>('GET', '/me/booking-pay').then(r => setItems(r.items ?? {})).catch(() => {}); else setItems({}); }, [on]);
  useEffect(load, [load, again]);
  useEffect(() => { if (!on) return; const s = AppState.addEventListener('change', x => { if (x === 'active') load(); }); return () => s.remove(); }, [on, load]);
  return { items, load };
}

const SAYS = (x: One) => ({
  wait: x.mine ? $t('app.components.BookingPay.wait', 'You pay after they say yes to the time') : $t('app.components.BookingPay.wait_host', 'They pay after you say yes'),
  due: x.mine ? $t('app.components.BookingPay.due', 'Agreed. Not paid yet') : $t('app.components.BookingPay.due_host', 'Not paid yet'),
  begun: $t('app.components.BookingPay.begun', 'Payment started, not confirmed yet'), paid: $t('app.components.BookingPay.paid', 'Paid'),
  back: x.mine ? $t('app.components.BookingPay.back', 'Money back: see Payments') : $t('app.components.BookingPay.back_host', 'Cancelled: the money goes back'), off: $t('app.components.BookingPay.off', 'Not paid'),
})[x.state];

export function BookingPay({ id, title, pay }: { id: string; title: string; pay: ReturnType<typeof useBookingPay> }) {
  const shown = usePayShown('booking'); const x = pay.items[id]; const [order, setOrder] = useState<PayOrder | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  if (!x || (!shown && !['begun', 'paid', 'back'].includes(x.state))) return null;
  const go = async () => { if (busy) return; setBusy(true); setMsg(null);
    try { const o = await call<PayOrder>('POST', `/meetings/${encodeURIComponent(id)}/pay`, {}); if (o.payUrl) setOrder({ ...o, amount: x.amount }); pay.load(); }
    catch (e: any) { setMsg(e.message); pay.load(); } finally { setBusy(false); } };
  return <View style={{ marginTop: 8 }}>
    <Text style={T.small}>{rupees(x.amount)} · {SAYS(x)}</Text>
    {x.canPay && shown ? <Btn small icon="cash" title={$t('app.components.BookingPay.pay', 'Pay {a}').replace('{a}', rupees(x.amount))} disabled={busy} onPress={go} style={{ marginTop: 6, alignSelf: 'flex-start' }} /> : null}
    {msg ? <Text style={[T.small, { marginTop: 6 }]} accessibilityRole="alert">{msg}</Text> : null}
    <PaySheet order={order} title={title} onClose={() => { setOrder(null); pay.load(); }} />
  </View>;
}
