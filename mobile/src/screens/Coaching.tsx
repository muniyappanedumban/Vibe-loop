// The paid sessions I booked, and who of the people I follow has free times. Booking is on the creator's profile, the coach's side in CreatorSales.
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Header, Row, Screen, Section, Tag, useToast } from '../components/UI';
import { call } from '../lib/api';
import { confirm } from '../lib/dialog';
import { slotWhen, type Slot } from '../lib/creatorMoney';
import { rupees } from '../lib/earnTools';
import { useGet } from './CreatorBooks';

type Who = { id: string; name: string } | null;
type Mine = { booked: (Slot & { coach: Who; moved: boolean })[]; hosts: { coach: Who; free: number }[]; paymentsOpen: boolean };
export function Coaching({ navigation }: any) {
  const { a: d, load, wait } = useGet<Mine>('/me/coaching'); const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  useEffect(() => navigation.addListener?.('focus', () => load()), []);
  const cancel = async (s: Mine['booked'][number]) => {
    const message = s.state === 'held' ? $t("app.screens.Coaching.nothing_paid", "Nothing was paid yet. The time is free for others again.") : s.moved ? $t("app.screens.Coaching.moved_money_back", "Your coach moved this session, so your money is asked back for you.")
      : $t("app.screens.Coaching.ask_money_next", "The time is free for others again. You can ask for your money back next; the coach’s refund rules apply.");
    if (busy || !await confirm({ title: $t("app.screens.Coaching.cancel_session", "Cancel this session?"), message, ok: $t("app.screens.Coaching.cancel_it", "Cancel session"), cancel: $t("app.screens.Coaching.keep_it", "Keep it"), destructive: true })) return;
    setBusy(true);
    try { const r = await call<any>('POST', `/creators/${s.coach?.id}/coaching/${s.id}/cancel`); show($t("app.screens.Coaching.cancelled", "Cancelled")); load();
      if (r.paid && !r.refundAsked) navigation.navigate('RefundRequests', { orderId: r.orderId, title: s.title }); } catch (e: any) { show(e.message, 'err'); load(); } finally { setBusy(false); }
  };
  return <View style={{ flex: 1 }}><Screen><Header title={$t("app.screens.Coaching.my_sessions", "My sessions")} sub={$t("app.screens.Coaching.one_to_one", "1:1 time you booked")} />
    {wait ?? <>
      {!d!.paymentsOpen ? <Card style={{ marginBottom: S.sm }}><Text style={T.small}>{$t("app.screens.Coaching.payments_closed", "Payments aren’t open yet, so sessions can’t be booked. Nothing is charged.")}</Text></Card> : null}
      {d!.booked.map(s => <Card key={s.id} style={{ marginBottom: S.sm }}><Text style={T.h3}>{s.title}</Text><Text style={T.small}>{s.coach?.name} · {slotWhen(s)} · {rupees(s.price)}</Text>
        <Tag label={s.moved ? $t("app.screens.Coaching.new_time", "New time") : s.state === 'held' ? $t("app.screens.Coaching.waiting_for_payment", "Waiting for your payment") : $t("app.screens.Coaching.booked", "Booked")} />
        {s.startAt > Date.now() ? <Btn small kind="ghost" title={$t("app.screens.Coaching.cancel_it", "Cancel session")} disabled={busy} onPress={() => cancel(s)} style={{ marginTop: S.sm, alignSelf: 'flex-start' }} /> : null}</Card>)}
      {!d!.booked.length ? <Text style={T.small}>{$t("app.screens.Coaching.none", "You haven’t booked a session.")}</Text> : null}
      <Section title={$t("app.screens.Coaching.free_times", "Free times from people you follow")}>
        {d!.hosts.map(h => <Row key={h.coach?.id} icon="user" title={h.coach?.name ?? ''} right={<Tag label={String(h.free)} />} onPress={() => navigation.navigate('CreatorProfile', { id: h.coach?.id })} />)}
        {!d!.hosts.length ? <Text style={T.small}>{$t("app.screens.Coaching.no_free_times", "Nobody you follow has free times now.")}</Text> : null}</Section></>}
  </Screen>{toast}</View>;
}
