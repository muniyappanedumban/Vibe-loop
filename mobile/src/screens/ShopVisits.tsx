// QR to shop visits (features.bizQrVisits) and Win back customers (features.bizWinBack); both OFF. The shop sees counts only; the customer says yes first, each time.
import { withParams } from '../components/RouteGuard';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import QRCode from 'react-native-qrcode-svg';
import { S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { call } from '../lib/api';
import { useNewest } from '../lib/newest';
import { t as $t, useSwitch } from '../lib/config';
import { savePng } from '../lib/savePng';
import { date } from '../lib/locale';

const V = 'app.screens.ShopVisits.', W = 'app.screens.WinBack.';
const failed = (e: any) => e?.message ?? $t(V + 'failed', 'Not done. Try again.');
const day = (ms: number) => date(new Date(ms), { timeZone: 'Asia/Kolkata', weekday: 'short', day: 'numeric', month: 'short' });
/** Loads `path` while `on`; `act` runs one request at a time and shows what went wrong. */
function useThing<D>(on: boolean, path: string) {
  const { toast, show } = useToast(); const [d, setD] = useState<D | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const ask = useNewest();
  const load = useCallback(() => { ask(call<D>('GET', path), x => { setD(x); setErr(null); }, e => setErr(failed(e))); }, [path]);
  useEffect(() => { if (on) load(); }, [on, load]);
  const act = async (f: () => Promise<void>) => { if (busy) return; setBusy(true); try { await f(); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  return { toast, show, d, setD, err, busy, load, act };
}
const Off = ({ title, of }: { title: string; of?: string[] }) => <Screen><Header title={title} /><OffNote text={$t(V + 'off', 'This isn’t available right now.')} of={of} /></Screen>;
const Code = ({ value, label, svg }: { value: string; label: string; svg?: React.RefObject<any> }) => <View accessible accessibilityLabel={label} style={{ alignSelf: 'center', padding: S.md, backgroundColor: '#fff', borderRadius: 16, marginVertical: S.sm }}><QRCode value={value} size={206} quietZone={8} color="#0E1838" backgroundColor="#fff" getRef={c => { if (svg) svg.current = c; }} /></View>;

type Visits = { codes: { code: string; name: string; link: string }[]; most: number; week: { id: string; name: string; visits: number }[]; note: string };
/** The shop: its codes for the counter, and this week's counts. */
export function ShopVisits() {
  const on = useSwitch('bizQrVisits'); const x = useThing<Visits>(on, '/me/shop-visits'); const [open, setOpen] = useState<string | null>(null); const [name, setName] = useState(''); const title = $t(V + 'title', 'Shop visits');
  const svg = useRef<any>(null);
  if (!on) return <Off title={title} of={['bizQrVisits']} />;
  const print = () => x.act(async () => { const png = await new Promise<string>((ok, no) => { const t = setTimeout(() => no(new Error(failed(null))), 10_000); svg.current?.toDataURL((p: string) => { clearTimeout(t); ok(p); }, { width: 1200, height: 1200 }); });
    if (await savePng(png.replace(/\s/g, '').replace(/^data:image\/png;base64,/, ''), 'loopvib-counter-code')) x.show($t(V + 'saved', 'Picture ready to print')); });
  const { d } = x; const add = () => x.act(async () => { x.setD(await call<Visits>('POST', '/me/shop-visits/codes', { name: name.trim() || $t(V + 'counter', 'Counter') })); setName(''); });
  return <View style={{ flex: 1 }}><Screen><Header title={title} sub={$t(V + 'sub', 'A code at the counter shows which ad brought people in')} />
    {!d ? <LoadState loading={!x.err} err={x.err ?? undefined} onRetry={x.load} /> : <>
      <Card style={{ marginBottom: S.md }}><Text style={T.h3} accessibilityRole="header">{$t(V + 'week', 'Visits this week')}</Text>
        {d.week.length ? d.week.map(w => <Row key={w.id} title={w.id === 'none' ? $t(V + 'no_ad', 'No ad') : w.name} right={<Text style={T.body}>{w.visits}</Text>} />) : <Text style={T.small}>{$t(V + 'none', 'No visits yet.')}</Text>}
        <Text style={T.small}>{$t(V + 'counts', 'Only counts. No names.')}</Text></Card>
      {d.codes.map(c => <Card key={c.code} style={{ marginBottom: S.md }}><Text style={T.h3}>{c.name}</Text>
        {open === c.code ? <><Text style={T.body}>{$t(V + 'scan', 'Scan for your offer')}</Text><Code value={c.link} label={$t(V + 'code_label', 'Code for the counter')} svg={svg} /><Text style={T.small}>{$t(V + 'ask_scan', 'Ask the customer to scan. Their phone asks before it counts.')}</Text></> : null}
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}><Btn small kind="ghost" title={open === c.code ? $t(V + 'hide', 'Hide the code') : $t(V + 'show', 'Show the code')} onPress={() => setOpen(open === c.code ? null : c.code)} />
          {open === c.code ? <Btn small kind="ghost" title={$t(V + 'print', 'Save to print')} disabled={x.busy} onPress={print} /> : null}
          <Btn small kind="ghost" title={$t(V + 'remove', 'Remove')} disabled={x.busy} onPress={() => x.act(async () => { x.setD(await call<Visits>('DELETE', `/me/shop-visits/codes/${c.code}`)); })} /></View></Card>)}
      {d.codes.length < d.most ? <Card><Field label={$t(V + 'where', 'Where the code will be')} placeholder={$t(V + 'counter', 'Counter')} value={name} onChangeText={setName} maxLength={30} />
        <Btn small title={$t(V + 'make', 'Make a code')} disabled={x.busy} onPress={add} style={{ alignSelf: 'flex-start' }} /></Card> : null}</>}
  </Screen>{x.toast}</View>;
}

/** The customer, after scanning. Nothing is counted until they tap yes. */
function ShopVisitPage({ route, navigation }: any) {
  const on = useSwitch('bizQrVisits'); const code = String(route?.params?.code ?? ''); const x = useThing<{ shop: { id: string; name: string }; from: { id: string; name: string }[]; counted: boolean }>(on && !!code, `/shop-visits/${encodeURIComponent(code)}`);
  const [from, setFrom] = useState('none'); const [done, setDone] = useState(false); const title = x.d?.shop.name ?? $t(V + 'visit', 'Your visit');
  if (!on) return <Off title={title} of={['bizQrVisits']} />;
  const { d } = x;
  return <View style={{ flex: 1 }}><Screen><Header title={title} sub={$t(V + 'ask', 'May the shop count your visit?')} />
    {!d ? <LoadState loading={!x.err} err={x.err ?? undefined} onRetry={x.load} /> : done || d.counted ? <Card><Text style={T.body} accessibilityLiveRegion="polite">{done ? $t(V + 'thanks', 'Counted. Thank you.') : $t(V + 'already', 'Your visit today is already counted.')}</Text></Card> : <Card>
      <Text style={T.h3}>{$t(V + 'what', 'What brought you here?')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginVertical: S.sm }}>{[...d.from, { id: 'none', name: $t(V + 'no_ad', 'No ad') }].map(f => <Chip key={f.id} label={f.name} active={from === f.id} onPress={() => setFrom(f.id)} />)}</View>
      <Text style={T.small}>{$t(V + 'no_name', 'The shop sees a number, never your name.')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}><Btn title={$t(V + 'yes', 'Yes, count it')} disabled={x.busy} onPress={() => x.act(async () => { await call('POST', `/shop-visits/${encodeURIComponent(code)}`, { from }); setDone(true); })} />
        <Btn kind="ghost" title={$t(V + 'no', 'No')} onPress={() => navigation.goBack()} /></View></Card>}
  </Screen>{x.toast}</View>;
}

type Offers = { people: number | string; perMonth: number; items: { id: string; percent: number; days: number; away: number; state: 'review' | 'sent' | 'refused'; sent: number | string; used: number }[] };
const num = (s: string, lo: number, hi: number) => { const n = parseInt(s, 10); return n >= lo && n <= hi ? n : null; };
/** The shop: one offer for customers who agreed and haven't written for a while. Staff read it first. */
export function WinBack() {
  const on = useSwitch('bizWinBack'); const [away, setAway] = useState(60); const x = useThing<Offers>(on, `/me/win-back?away=${away}`); const [pct, setPct] = useState('10'); const [days, setDays] = useState('7'); const [code, setCode] = useState(''); const title = $t(W + 'title', 'Come back offer');
  if (!on) return <Off title={title} of={['bizWinBack']} />;
  const { d } = x; const p = num(pct, 5, 90), n = num(days, 1, 30); const said = (s: string) => s === 'review' ? $t(W + 'review', 'Waiting for review') : s === 'sent' ? $t(W + 'sent', 'Sent') : $t(W + 'refused', 'Not approved');
  return <View style={{ flex: 1 }}><Screen><Header title={title} sub={$t(W + 'sub', 'Only people who agreed')} />
    {!d ? <LoadState loading={!x.err} err={x.err ?? undefined} onRetry={x.load} /> : <>
      <Card style={{ marginBottom: S.md }}><Text style={T.small}>{$t(W + 'since', 'Has not written to you for')}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginVertical: S.sm }}>{[30, 60, 90].map(a => <Chip key={a} label={$t(W + 'days', '{n} days').replace('{n}', String(a))} active={away === a} onPress={() => setAway(a)} />)}</View>
        <Row title={$t(W + 'agreed', 'Agreed to offers')} right={<Text style={T.body}>{d.people}</Text>} />
        <Field label={$t(W + 'percent', 'Percent off (5 to 90)')} keyboardType="number-pad" value={pct} onChangeText={setPct} maxLength={2} />
        <Field label={$t(W + 'for_days', 'Good for how many days (1 to 30)')} keyboardType="number-pad" value={days} onChangeText={setDays} maxLength={2} />
        <Text style={T.small}>{$t(W + 'rule', 'Each person gets at most {n} offer a month, in the app. They can stop it with one tap.').replace('{n}', String(d.perMonth))}</Text>
        <Btn title={$t(W + 'send', 'Send for review')} disabled={x.busy || !p || !n || d.people === 0 || d.items.some(i => i.state === 'review')} onPress={() => x.act(async () => { x.setD(await call<Offers>('POST', '/me/win-back', { percent: p, days: n, away })); })} style={{ marginTop: S.sm }} /></Card>
      <Card style={{ marginBottom: S.md }}><Field label={$t(W + 'their_code', 'The customer’s code')} value={code} onChangeText={setCode} autoCapitalize="characters" autoCorrect={false} maxLength={12} />
        <Btn small kind="ghost" title={$t(W + 'check', 'Check and use')} disabled={x.busy || code.trim().length < 6} onPress={() => x.act(async () => { const r = await call<{ percent: number }>('POST', '/me/win-back/use', { code: code.trim() }); setCode(''); x.show($t(W + 'good', 'Good code: {n}% off').replace('{n}', String(r.percent))); x.load(); })} style={{ alignSelf: 'flex-start' }} /></Card>
      {d.items.map(i => <Card key={i.id} style={{ marginBottom: S.sm }}><Row title={$t(W + 'off_n', '{n}% off').replace('{n}', String(i.percent))} sub={i.state === 'sent' ? $t(W + 'result', 'Sent to {a}, used by {b}').replace('{a}', String(i.sent)).replace('{b}', String(i.used)) : said(i.state)} />
        {i.state === 'review' ? <Btn small kind="ghost" title={$t(W + 'take_back', 'Take back')} disabled={x.busy} onPress={() => x.act(async () => { x.setD(await call<Offers>('DELETE', `/me/win-back/${i.id}`)); })} style={{ alignSelf: 'flex-start' }} /> : null}</Card>)}</>}
  </Screen>{x.toast}</View>;
}

/** The customer: offers from shops they said yes to. */
export function WinBackOffers() {
  const on = useSwitch('bizWinBack'); const x = useThing<{ items: { shop: { id: string; name: string }; code: string; percent: number; until: number }[] }>(on, '/win-back/offers'); const [open, setOpen] = useState<string | null>(null); const title = $t(W + 'offers', 'Offers for you');
  if (!on) return <Off title={title} of={['bizWinBack']} />;
  const { d } = x;
  return <View style={{ flex: 1 }}><Screen><Header title={title} />
    {!d ? <LoadState loading={!x.err} err={x.err ?? undefined} onRetry={x.load} /> : !d.items.length ? <LoadState empty={$t(W + 'no_offers', 'No offers now.')} /> : d.items.map(o => <Card key={o.code} style={{ marginBottom: S.md }}>
      <Text style={T.h3}>{o.shop.name}</Text><Text style={T.body}>{$t(W + 'until', '{n}% off until {day}').replace('{n}', String(o.percent)).replace('{day}', day(o.until))}</Text>
      {open === o.code ? <><Code value={o.code} label={$t(W + 'my_code', 'My code')} /><Text style={[T.h2, { textAlign: 'center' }]} selectable>{o.code}</Text></> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}><Btn small title={open === o.code ? $t(W + 'hide_code', 'Hide my code') : $t(W + 'show_code', 'Show my code')} onPress={() => setOpen(open === o.code ? null : o.code)} />
        <Btn small kind="ghost" title={$t(W + 'stop', 'Stop offers from this shop')} disabled={x.busy} onPress={() => x.act(async () => { await call('PUT', `/businesses/${o.shop.id}/broadcasts`, { on: false }); x.show($t(W + 'stopped', 'Stopped. This shop can’t send you offers.')); x.load(); })} /></View></Card>)}
  </Screen>{x.toast}</View>;
}
export const ShopVisit = withParams(ShopVisitPage, ['code'], 'Your visit');
