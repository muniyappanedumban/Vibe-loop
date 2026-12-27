// Earn → Costs and profit: what came in, what it cost, who supports me, and an estimate. Every number is the server's. OFF: features.creatorBooks.
import { MoneyTop } from '../components/MoneyTop';
import { sayWith } from '../lib/sayWith';
import { ListLoading, EmptyNote } from '../components/ListStates';
import { vsp } from '../theme/tokens';
import { t as $t, useSwitch } from '../lib/config';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Field, Header, LoadError, Row, Screen, Section, Segmented, useToast } from '../components/UI';
import { call, useSession } from '../lib/api';
import { useFiles } from '../components/useFiles';
import { costReady, fyName, fyNow, monthBy, monthName, monthNow, type Cost, type Fan, type Forecast, type Month } from '../lib/creatorMoney';
import { day, rupees } from '../lib/earnTools';

type Tab = 'month' | 'year' | 'fans' | 'next';
/** Starts again for another account: one person's money never stays on the screen for the next. */
export function CreatorBooks(p: any) { const me = useSession(s => s.activeId); return <Books key={me} {...p} />; }
function Books({ navigation }: any) {
  const [tab, setTab] = useState<Tab>('month'); const { toast, show } = useToast(); const yearOn = useSwitch('creatorTaxDocs');
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.CreatorBooks.title", "Costs and profit")} sub={$t("app.screens.CreatorBooks.only_you_see_this", "Only you see this")} />
      <Segmented<Tab> value={tab} onChange={setTab} options={[{ key: 'month', label: $t("app.screens.CreatorBooks.month", "Month") }, ...(yearOn ? [{ key: 'year' as Tab, label: $t("app.screens.CreatorBooks.year", "Year") }] : []), { key: 'fans', label: $t("app.screens.CreatorBooks.supporters", "Supporters") }, { key: 'next', label: $t("app.screens.CreatorBooks.estimate", "Estimate") }]} />
      {tab === 'month' ? <MonthView show={show} /> : tab === 'year' && yearOn ? <YearView show={show} /> : tab === 'fans' ? <Fans navigation={navigation} /> : <Next />}
    </Screen>{toast}</View>
  );
}

/** One GET with its waiting, its error and a retry. An answer that comes after the next question is dropped. */
export function useGet<A>(path: string) {
  const [got, setGot] = useState<{ path: string; a: A } | null>(null); const [err, setErr] = useState<string | null>(null); const turn = useRef(0);
  const load = useCallback(() => { const n = ++turn.current; setErr(null); call<A>('GET', path).then(a => { if (n === turn.current) setGot({ path, a }); }).catch(e => { if (n === turn.current) setErr(e?.message ?? $t("app.screens.CreatorBooks.could_not_load", "Could not load this")); }); }, [path]);
  useEffect(() => { load(); return () => { turn.current++; }; }, [load]);
  const a = got?.path === path ? got.a : null;
  return { a, err, load, set: (x: A) => { turn.current++; setGot({ path, a: x }); }, wait: a ? null : err ? <LoadError msg={err} onRetry={load} style={{ marginTop: S.md }} /> : <ListLoading style={{ marginTop: 24 }} /> };
}

function MonthView({ show }: { show: any }) {
  const [m, setM] = useState(monthNow()); const { a, set, wait } = useGet<Month>(`/me/earn/costs?month=${m}`);
  const [amount, setAmount] = useState(''); const [note, setNote] = useState(''); const [busy, setBusy] = useState(false); const [ask, setAsk] = useState<Cost | null>(null);
  const shown = useRef(m); shown.current = m;       // the month may be changed while a save is on its way
  const send = async (method: string, path: string, body: any, done: string, after: () => void) => {
    if (busy) return; setBusy(true); const was = m;
    try { const r = await call<Month>(method, path, body); if (shown.current === was) set(r); after(); show(done); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  const add = () => { const r = costReady(m, amount, note); r.ok ? send('POST', '/me/earn/costs', r.body, $t("app.screens.CreatorBooks.cost_added", "Cost added"), () => { setAmount(''); setNote(''); }) : show(r.say, 'err'); };
  const sky = useSwitch('skyline');   // R190: under Skyline money is blue, so a positive total also says '+'
  const sum = (label: string, n: number, strong?: boolean) => <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: 12, paddingVertical: vsp(6) }}><Text style={[T.body, { flex: 1 }, strong && { fontWeight: '700' }]}>{label}</Text><Text style={{ fontWeight: '700', color: strong ? (n < 0 ? C.danger : C.money) : C.ink }}>{n < 0 ? '−' : sky && strong && n > 0 ? '+' : ''}{rupees(Math.abs(n))}</Text></View>;
  return <>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: S.md }}>
      <Btn small kind="ghost" title={$t("app.screens.CreatorBooks.earlier", "Earlier")} onPress={() => { setAsk(null); setM(monthBy(m, -1)); }} />
      <Text style={[T.h3, { flex: 1, textAlign: 'center' }]} accessibilityLiveRegion="polite">{monthName(m)}</Text>
      <Btn small kind="ghost" title={$t("app.screens.CreatorBooks.later", "Later")} disabled={m >= monthNow()} onPress={() => { setAsk(null); setM(monthBy(m, 1)); }} />
    </View>
    {wait ?? <>
      <MoneyTop who="creator books" label={$t("app.screens.CreatorBooks.left_over", "Left over")} amount={`${a!.net < 0 ? '−' : ''}${rupees(Math.abs(a!.net))}`} note={`${$t("app.screens.CreatorBooks.after_fee", "What you earned is after LoopVib’s fee and refunds. Fee this month:")} ${rupees(a!.fee)}`} parts={[{ name: $t("app.screens.CreatorBooks.you_earned", "You earned"), value: a!.revenue }, { name: $t("app.screens.CreatorBooks.your_costs", "Your costs"), value: a!.costs }]} style={{ marginTop: S.md }}><Card style={{ marginTop: S.md }}>
        {sum($t("app.screens.CreatorBooks.you_earned", "You earned"), a!.revenue)}
        {sum($t("app.screens.CreatorBooks.your_costs", "Your costs"), a!.costs)}
        {sum($t("app.screens.CreatorBooks.left_over", "Left over"), a!.net, true)}
        <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.CreatorBooks.after_fee", "What you earned is after LoopVib’s fee and refunds. Fee this month:")} {rupees(a!.fee)}</Text>
      </Card></MoneyTop>
      <Section title={$t("app.screens.CreatorBooks.costs_in_this_month", "Costs in this month")}>
        {a!.items.length ? a!.items.map(x => <Card key={x.at} style={{ marginBottom: 8 }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}><View style={{ flex: 1 }}><Text style={T.body}>{rupees(x.amount)}</Text>{x.note ? <Text style={T.small}>{x.note}</Text> : null}</View>
            {ask?.at === x.at ? null : <Btn small kind="ghost" title={$t("app.screens.CreatorBooks.remove", "Remove")} disabled={busy} onPress={() => setAsk(x)} />}</View>
          {ask?.at === x.at ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}><Btn small kind="danger" title={$t("app.screens.CreatorBooks.yes_remove", "Yes, remove it")} disabled={busy} onPress={() => send('DELETE', `/me/earn/costs/${x.at}`, undefined, $t("app.screens.CreatorBooks.removed", "Removed"), () => setAsk(null))} /><Btn small kind="ghost" title={$t("app.screens.CreatorBooks.keep", "Keep it")} disabled={busy} onPress={() => setAsk(null)} /></View> : null}
        </Card>) : <Text style={T.small}>{$t("app.screens.CreatorBooks.no_costs", "No costs written down for this month.")}</Text>}
      </Section>
      <Section title={$t("app.screens.CreatorBooks.add_a_cost", "Add a cost")}>
        <Field label={$t("app.screens.CreatorBooks.rupees", "Rupees")} value={amount} onChangeText={setAmount} keyboardType="decimal-pad" maxLength={14} />
        <Field label={$t("app.screens.CreatorBooks.what_for", "What for (optional)")} value={note} onChangeText={setNote} maxLength={120} />
        <Btn title={busy ? $t("app.screens.CreatorBooks.saving", "Saving…") : $t("app.screens.CreatorBooks.add_cost", "Add cost")} disabled={busy} onPress={add} />
      </Section>
    </>}
  </>;
}

/** April to March, as it is asked for a tax filing: the server's own totals, and the months in one file. OFF: features.creatorTaxDocs. */
function YearView({ show }: { show: any }) {
  type Y = { totals: Record<'gross' | 'commission' | 'tax' | 'earned' | 'paidOut', number>; /** held back from what was paid out (payoutTax) */ tds?: number; note: string };
  const now = fyNow(); const [y, setY] = useState(now); const files = useFiles(show); const { a, wait } = useGet<Y>(`/me/earnings/tax-summary?fy=${fyName(y)}`);
  const file = () => files.get(`/me/earnings/tax-summary?fy=${fyName(y)}&format=csv`, `loopvib-earnings-${fyName(y)}.csv`);
  const line = (label: string, n: number, strong?: boolean) => <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: 12, paddingVertical: vsp(6) }}><Text style={[T.body, { flex: 1 }, strong && { fontWeight: '700' }]}>{label}</Text><Text style={[T.body, strong && { fontWeight: '700' }]}>{rupees(n)}</Text></View>;
  return <>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: S.md }}>
      <Btn small kind="ghost" title={$t("app.screens.CreatorBooks.earlier", "Earlier")} onPress={() => setY(y - 1)} />
      <Text style={[T.h3, { flex: 1, textAlign: 'center' }]} accessibilityLiveRegion="polite">{monthName(`${y}-04`)} – {monthName(`${y + 1}-03`)}</Text>
      <Btn small kind="ghost" title={$t("app.screens.CreatorBooks.later", "Later")} disabled={y >= now} onPress={() => setY(y + 1)} />
    </View>
    {wait ?? <Card style={{ marginTop: S.md }}>
      {line($t("app.screens.CreatorBooks.people_paid", "People paid"), a!.totals.gross)}
      {line($t("app.screens.CreatorBooks.our_fee", "LoopVib’s fee"), a!.totals.commission)}
      {line($t("app.screens.CreatorBooks.tax", "Tax"), a!.totals.tax)}
      {line($t("app.screens.CreatorBooks.you_earned", "You earned"), a!.totals.earned, true)}
      {line($t("app.screens.CreatorBooks.sent_to_bank", "Sent to your bank"), a!.totals.paidOut - (a!.tds ?? 0))}
      {a!.tds ? line($t('app.payoutTax.held', 'Tax held back (TDS)'), a!.tds) : null}
      <Text style={[T.small, { marginTop: 6 }]}>{a!.tds ? $t('app.payoutTax.certificate', 'For your own records and your tax filing. This is not a tax certificate: that one comes from the income tax department.') : $t("app.screens.CreatorBooks.not_a_certificate", "For your own records and your tax filing. This is not a tax certificate, and LoopVib has not taken off or paid any tax for you.")}</Text>
      <Btn small kind="ghost" title={files.busy ? $t("app.screens.CreatorBooks.making_file", "Making the file…") : $t("app.screens.CreatorBooks.months_file", "Save all months as a file")} disabled={files.busy} onPress={file} style={{ marginTop: 8 }} />{files.note}
    </Card>}
  </>;
}

function Fans({ navigation }: any) {
  const { a, wait } = useGet<Fan[]>('/me/earn/fans');
  if (wait) return wait;
  return <Section title={$t("app.screens.CreatorBooks.who_has_paid_you", "Who has paid you")}>
    {a!.length ? <Card>{a!.map(f => <Row key={f.userId} icon="user" title={f.handle ? `@${f.handle.replace(/^@/, '')}` : $t("app.screens.CreatorBooks.someone_who_left", "Someone who has left")}
      sub={`${$t("app.screens.CreatorBooks.payments", "Payments")}: ${f.payments}${day(f.last) ? ` · ${$t("app.screens.CreatorBooks.last", "last")} ${day(f.last)}` : ''}`}
      right={<Text style={{ fontWeight: '700', color: C.money }}>{rupees(f.lifetime)}</Text>} onPress={f.handle ? () => navigation.navigate('CreatorProfile', { id: f.userId }) : undefined} />)}</Card>
      : <Text style={T.small}>{$t("app.screens.CreatorBooks.nobody_yet", "Nobody has paid you yet.")}</Text>}
    <Text style={[T.small, { marginTop: 8 }]}>{$t("app.screens.CreatorBooks.paid_in_all", "The amount is what they paid in all, before the fee. Supporters can’t see this list.")}</Text>
  </Section>;
}

function Next() {
  const { a, wait } = useGet<Forecast>('/me/earn/forecast');
  if (wait) return wait;
  const none = a!.history.every(h => !h.amount); const top = Math.max(1, ...a!.history.map(h => h.amount));
  if (none) return <Text style={[T.small, { marginTop: S.md }]}>{$t("app.screens.CreatorBooks.no_history", "There is no estimate yet: nothing was paid to you in the last 6 months.")}</Text>;
  return <>
    <Card style={{ marginTop: S.md }}>
      <Text style={T.small}>{monthName(a!.next.month)}</Text><Text style={[T.h2, { marginTop: 4 }]}>{sayWith($t('app.screens.CreatorBooks.about', "About {x}"), rupees(a!.next.estimate))}</Text>
      <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.CreatorBooks.basis", "An estimate, not a promise: the average of your last 3 full months, before the fee. They ranged from")} {sayWith($t('app.screens.CreatorBooks.to', "{y} to {x}"), rupees(a!.next.high), rupees(a!.next.low))}.</Text>
    </Card>
    <Section title={$t("app.screens.CreatorBooks.last_six", "The last 6 months")}><Card>{a!.history.map(h => <View key={h.month} style={{ paddingVertical: vsp(6) }}>
      <View style={{ flexDirection: 'row', justifyContent: 'space-between' }}><Text style={T.body}>{monthName(h.month)}</Text><Text style={{ fontWeight: '700', color: C.ink }}>{rupees(h.amount)}</Text></View>
      <View style={{ height: 6, borderRadius: 3, backgroundColor: C.line, marginTop: 4 }}><View style={{ width: `${Math.round(h.amount * 100 / top)}%`, height: 6, borderRadius: 3, backgroundColor: C.violet }} /></View></View>)}</Card></Section>
  </>;
}
