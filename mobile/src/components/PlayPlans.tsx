// Plans paid through Google Play (features.playBilling, OFF; only the app from the Play Store: lib/playBilling). On the pages that already sell and show plans.
// The price is Google's own. A plan that somebody has there is also shown on any other phone, with the way to Google's page where it is changed or stopped.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Linking, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { online } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { date } from '../lib/locale';
import { buy, catchUp, plans, playHere, prices, type PlayPlans as Got } from '../lib/playBilling';
import { onSale, periodWords, standing, type PlayMine, type PlayPrice } from '../lib/playRule';
import { Btn } from './UI';
import { Card } from './CompactCard';

const K = 'app.components.PlayPlans.';
const day = (ms: number) => date(ms, { day: 'numeric', month: 'long', year: 'numeric' });
function per(p: string): string {
  const x = periodWords(p); if (!x) return '';
  const one = { day: $t(K + 'a_day', 'a day'), week: $t(K + 'a_week', 'a week'), month: $t(K + 'a_month', 'a month'), year: $t(K + 'a_year', 'a year') }[x.unit];
  return x.n === 1 ? one : $t(K + 'every_n', 'every {n} {unit}').replace('{n}', String(x.n)).replace('{unit}', { day: $t(K + 'days', 'days'), week: $t(K + 'weeks', 'weeks'), month: $t(K + 'months', 'months'), year: $t(K + 'years', 'years') }[x.unit]);
}
function line(m: PlayMine): string {
  const s = standing(m);
  return s === 'waiting' ? $t(K + 'waiting', 'The app store is waiting for your payment. The plan opens by itself when it is paid.')
    : s === 'hold' ? $t(K + 'hold', 'On hold: the app store couldn’t take the payment. It opens again when the payment goes through there.')
    : (s === 'grace' ? $t(K + 'grace', 'The app store couldn’t take the payment yet and tries again. Your plan is open until {day}.') : s === 'renews' ? $t(K + 'renews', 'The app store renews it on {day}.') : $t(K + 'ends', 'It ends on {day}. Nothing more is charged.')).replace('{day}', day(m.until));
}

/** changed: called when a plan opened, so the page around it reads the plan again. */
export function PlayPlans({ kind, changed }: { kind: 'plan' | 'rji'; changed?: () => void }) {
  const on = useSwitch('playBilling'); const [d, setD] = useState<Got | null>(null); const [cost, setCost] = useState<PlayPrice[]>([]); const [err, setErr] = useState(''); const [say, setSay] = useState('');
  const [busy, setBusy] = useState(''); const live = useRef(true); const tell = useRef(changed); tell.current = changed;
  const load = useCallback(async (look = false) => {
    if (!online()) return;
    try {
      if (look && (await catchUp()) > 0) { if (live.current) setSay($t(K + 'opened', 'Your plan is open.')); tell.current?.(); }
      const r = await plans(); if (!live.current) return; setD(r); setErr('');
      if (playHere()) setCost(await prices(r.items).catch(() => { if (live.current) setErr($t(K + 'no_prices', 'The app store gave no prices. Check your internet and try again.')); return [] as PlayPrice[]; }));
    } catch (e: any) { if (live.current && e?.status !== 404) setErr(e?.message ?? $t(K + 'failed', 'That did not work. Try again.')); }
  }, []);
  useEffect(() => { live.current = true; if (on) void load(true); return () => { live.current = false; }; }, [on, load]);
  if (!on || !d) return err ? <Card style={{ marginBottom: S.md }}><Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginBottom: S.sm }]}>{err}</Text><Btn small kind="ghost" title={$t(K + 'again', 'Try again')} onPress={() => void load(true)} style={{ alignSelf: 'flex-start' }} /></Card> : null;
  const mine = d.mine.filter(m => m.item.startsWith(`${kind}:`)), sale = playHere() && !mine.length ? onSale(d.items, cost, kind) : [];
  if (!mine.length && !sale.length && !err && !say) return null;
  const pay = async (item: string) => {
    if (busy) return; setBusy(item); setErr(''); setSay('');
    try { const a = await buy(item); if (!live.current) return; if (a) { setSay(a.message); if (a.open) tell.current?.(); } await load(); }
    catch (e: any) { if (live.current) setErr(e?.message ?? $t(K + 'failed', 'That did not work. Try again.')); } finally { if (live.current) setBusy(''); }
  };
  return <Card style={{ marginBottom: S.md }}>
    <Text style={T.h3}>{mine.length ? $t(K + 'yours', 'Paid through the app store') : $t(K + 'title', 'Pay through the app store')}</Text>
    {mine.map(m => <View key={m.item} style={{ marginTop: S.sm }}><Text style={T.body}>{m.name}</Text><Text style={[T.small, { marginBottom: S.sm }]}>{line(m)}</Text>
      <Btn small kind="ghost" title={$t(K + 'manage', 'Change or stop it in the app store')} onPress={() => { Linking.openURL(m.manageUrl).catch(() => setErr($t(K + 'no_open', 'The app store couldn’t open. Open it yourself, then Payments and subscriptions.'))); }} style={{ alignSelf: 'flex-start' }} /></View>)}
    {sale.map(i => <View key={i.item} style={{ marginTop: S.sm }}><Text style={T.body}>{i.name}</Text><Text style={[T.small, { marginBottom: S.sm }]}>{i.price} {per(i.period)}</Text>
      <Btn small title={busy === i.item ? $t(K + 'busy', 'Please wait…') : $t(K + 'pay', 'Pay {price}').replace('{price}', i.price)} disabled={!!busy} onPress={() => void pay(i.item)} style={{ alignSelf: 'flex-start' }} /></View>)}
    {sale.length ? <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'note', 'The app store takes the payment and renews the plan until you stop it there.')}</Text> : null}
    {say ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginTop: S.sm }]}>{say}</Text> : null}
    {err ? <><Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: S.sm }]}>{err}</Text><Btn small kind="ghost" title={$t(K + 'again', 'Try again')} onPress={() => void load(true)} style={{ alignSelf: 'flex-start', marginTop: S.sm }} /></> : null}
  </Card>;
}
