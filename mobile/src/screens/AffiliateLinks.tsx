// L1495 creator affiliate links (features.creatorAffiliate, OFF). Real numbers from the server; nothing is paid from here.
import { t as $t } from '../lib/config';
import React, { useCallback, useEffect, useState } from 'react';
import { Linking, Text } from 'react-native';
import * as Clipboard from 'expo-clipboard';
import { Screen, Header, Card, Btn, Field, LoadState, Row, Section, ToggleRow, useToast } from '../components/UI';
import { S, T } from '../theme/tokens';
import { call } from '../lib/api';
import { useConfig, useSwitch } from '../lib/config';
import { date } from '../lib/locale';
import { monthNow } from '../lib/myBills';
import { EmptyNote } from '../components/ListStates';
import { MonthPick } from '../components/MonthFiles';

type Link = { code: string; product: string; title?: string | null; paused: boolean; opens: number; paidOrders: number; paidAmount: number; commission: number };
type Mine = { items: Link[]; percent: number; windowDays: number };
type Prod = { id: string; title: string; on: boolean };
const inr = (p: number) => `₹${(p / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;

type Owed = { code: string; creator: string | null; commission: number; paid: number; left: number; upiId: string | null; pay: string | null };
/** The seller pays the creator straight from their own UPI app (features.affiliateUpiDirect, OFF). LoopVib holds no money and does not check the payment. */
function DirectUpi({ show }: { show: (m: string, kind?: 'err') => void }) {
  const on = useSwitch('affiliateUpiDirect'); const [upi, setUpi] = useState(''); const [was, setWas] = useState<string | null>(null); const [owed, setOwed] = useState<Owed[]>([]);
  const [at, setAt] = useState<string | null>(null); const [utr, setUtr] = useState(''); const [busy, setBusy] = useState(false);
  const load = useCallback(() => { call<{ upiId: string }>('GET', '/affiliate/upi').then(r => { setUpi(r.upiId); setWas(r.upiId); }).catch(() => setWas(null)); call<{ items: Owed[] }>('GET', '/affiliate/owed').then(r => setOwed(r.items)).catch(() => setOwed([])); }, []);
  useEffect(() => { if (on) load(); }, [on, load]);
  if (!on || was === null) return null;
  const run = (p: Promise<unknown>, ok: string) => { if (busy) return; setBusy(true); p.then(() => { show(ok); setAt(null); setUtr(''); load(); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  return <>
    <Section title={$t('app.screens.AffiliateLinks.upi', 'Get paid by UPI')}><Card>
      <Field label={$t('app.screens.AffiliateLinks.upi_mine', 'My UPI ID')} value={upi} onChangeText={setUpi} autoCapitalize="none" autoCorrect={false} maxLength={320} />
      <Text style={[T.small, { marginVertical: S.sm }]}>{$t('app.screens.AffiliateLinks.upi_why', 'Sellers whose products you recommend see it and pay you from their own UPI app. LoopVib holds no money.')}</Text>
      <Btn small title={$t('app.screens.AffiliateLinks.save', 'Save')} disabled={busy || upi.trim() === was} onPress={() => run(call('PUT', '/affiliate/upi', { upiId: upi.trim() }), $t('app.screens.AffiliateLinks.saved', 'Saved successfully.'))} />
    </Card></Section>
    {owed.length ? <Section title={$t('app.screens.AffiliateLinks.owe', 'Creators I pay')}>{owed.map(x => <Card key={x.code} style={{ marginBottom: S.sm }}>
      <Row icon="user" title={`${x.creator ?? $t('app.screens.AffiliateLinks.gone', 'Deleted account')} · ${inr(x.left)}`} sub={$t('app.screens.AffiliateLinks.owe_sub', 'Commission {all}, you noted {paid} as paid').replace('{all}', inr(x.commission)).replace('{paid}', inr(x.paid))} />
      {!x.left ? null : !x.pay ? <Text style={T.small}>{$t('app.screens.AffiliateLinks.no_upi', 'They have not added a UPI ID yet.')}</Text> : <Btn small title={$t('app.screens.AffiliateLinks.pay', 'Pay in my UPI app')} onPress={() => Linking.openURL(x.pay!).catch(() => show($t('app.screens.AffiliateLinks.no_app', 'No UPI app was found on this phone.'), 'err'))} />}
      {!x.left ? null : at !== x.code ? <Btn small kind="ghost" style={{ marginTop: S.sm }} title={$t('app.screens.AffiliateLinks.i_paid', 'I have paid')} onPress={() => { setAt(x.code); setUtr(''); }} />
        : <><Field label={$t('app.screens.AffiliateLinks.utr', '12-digit number from your UPI app (optional)')} value={utr} onChangeText={v => setUtr(v.replace(/\D/g, ''))} keyboardType="number-pad" maxLength={12} />
          <Btn small style={{ marginTop: S.sm }} title={$t('app.screens.AffiliateLinks.note_paid', 'Note {n} as paid').replace('{n}', inr(x.left))} disabled={busy || (utr.length > 0 && utr.length !== 12)} onPress={() => run(call('POST', `/affiliate/owed/${encodeURIComponent(x.code)}/paid`, { amount: x.left, utr }), $t('app.screens.AffiliateLinks.noted', 'Noted. LoopVib does not check the payment.'))} /></>}
    </Card>)}</Section> : null}
  </>;
}

type Earned = { month: string; earned: number; reversed: number; held: number; net: number; items: { id: string; kind: string; sale: number; commission: number; status: string; at: number }[] };
/** What my links earned, month by month (affiliatePayout, OFF). A statement: the money itself stands in Earnings. */
function Commission() {
  const on = useSwitch('affiliatePayout'); const [m, setM] = useState(monthNow()), [d, setD] = useState<Earned | null>(null), [err, setErr] = useState<string | null>(null), [n, setN] = useState(0);
  useEffect(() => { if (!on) return; let live = true; setD(null); setErr(null);      // never last month's numbers under this month's name
    call<Earned>('GET', `/affiliate/statement?month=${m}`).then(r => live && setD(r)).catch(e => live && setErr(e?.message ?? $t('app.screens.AffiliateLinks.not_done', 'Not done'))); return () => { live = false; }; }, [on, m, n]);
  if (!on) return null;
  return <Section title={$t('app.screens.AffiliateLinks.commission', 'What my links earned')}><Card><MonthPick month={m} onChange={setM} />
    {!d ? <LoadState loading={!err} err={err} onRetry={() => setN(n + 1)} /> : !d.items.length ? <EmptyNote text={$t('app.screens.AffiliateLinks.commission_none', 'Nothing in this month. A sale counts when its return days are over.')} /> : <>
      <Row icon="cash" title={$t('app.screens.AffiliateLinks.commission_net', 'This month')} sub={d.held ? $t('app.screens.AffiliateLinks.commission_held', '{n} of it waits for a check by our team').replace('{n}', inr(d.held)) : undefined} right={<Text style={T.h3}>{inr(d.net)}</Text>} />
      {d.items.map(x => <Row key={x.id} title={x.kind === 'aff_reverse' ? $t('app.screens.AffiliateLinks.commission_back', 'Taken back, the order was refunded') : $t('app.screens.AffiliateLinks.commission_sale', 'Sale of {n}').replace('{n}', inr(x.sale))} sub={date(x.at)} right={<Text style={T.small}>{x.commission < 0 ? '−' : '+'}{inr(Math.abs(x.commission))}</Text>} />)}</>}
  </Card></Section>;
}

export function AffiliateLinks({ route }: any) {
  const on = useConfig(x => { const f = x.cfg.features as any; return f.creatorAffiliate === true || (f.shop === true && f.shopCreators === true); }); const { toast, show } = useToast(); const pays = useSwitch('affiliatePayout');
  const [mine, setMine] = useState<Mine | null>(null); const [prods, setProds] = useState<Prod[]>([]); const [pid, setPid] = useState<string>(route?.params?.productId ?? ''); const [code, setCode] = useState('');
  const [err, setErr] = useState<string | null>(null); const load = useCallback(() => { setErr(null); call<Mine>('GET', '/affiliate/links').then(setMine).catch(e => { setMine(null); setErr(e?.message ?? $t('app.screens.AffiliateLinks.not_done', 'Not done')); }); call<{ items: Prod[] }>('GET', '/affiliate/products').then(r => setProds(r.items)).catch(() => setProds([])); }, []);
  useEffect(() => { if (on) load(); }, [on, load]);
  if (!on) return <Screen><Header title={$t('app.screens.AffiliateLinks.title', 'Affiliate links')} /><Text style={T.small}>{$t('app.screens.AffiliateLinks.off', 'Affiliate links are not available right now.')}</Text></Screen>;
  const fail = (e: any) => show(e?.message ?? $t('app.screens.AffiliateLinks.not_done', 'Not done'));
  const make = () => call<{ code: string }>('POST', '/affiliate/links', { productId: pid.trim() }).then(async r => { await Clipboard.setStringAsync(r.code); show($t('app.screens.AffiliateLinks.copied', 'Link code copied')); setPid(''); load(); }).catch(fail);
  const allow = (p: Prod, v: boolean) => call('POST', `/affiliate/products/${encodeURIComponent(p.id)}`, { on: v }).then(load).catch(fail);
  const open = () => call<{ productId: string; disclosure: string }>('POST', '/affiliate/open', { code: code.trim() }).then(r => { show(r.disclosure); setCode(''); }).catch(fail);
  return <Screen>
    <Header title={$t('app.screens.AffiliateLinks.title', 'Affiliate links')} sub={mine ? `${$t('app.screens.AffiliateLinks.rate', 'Commission')} ${mine.percent}% · ${mine.windowDays} ${$t('app.screens.AffiliateLinks.days', 'days')}. ${pays ? $t('app.screens.AffiliateLinks.to_earnings', 'It goes to your Earnings when the return days are over.') : $t('app.screens.AffiliateLinks.no_payout', 'A statement only: payouts are not switched on.')}` : undefined} />
    <Section title={$t('app.screens.AffiliateLinks.mine', 'My links')}>
      {mine?.items.length ? <Card>{mine.items.map(l => <Row key={l.code} icon="link" title={`${l.title ?? l.code}${l.paused ? ` · ${$t('app.screens.AffiliateLinks.paused', 'paused')}` : ''}`}
        sub={`${l.opens} ${$t('app.screens.AffiliateLinks.opens', 'opens')} · ${l.paidOrders} ${$t('app.screens.AffiliateLinks.orders', 'paid orders')} · ${inr(l.paidAmount)} · ${$t('app.screens.AffiliateLinks.rate', 'Commission')} ${inr(l.commission)}`}
        onPress={async () => { await Clipboard.setStringAsync(l.code); show($t('app.screens.AffiliateLinks.copied', 'Link code copied')); }} />)}</Card>
        : mine ? <Text style={T.small}>{$t('app.screens.AffiliateLinks.none', 'You have no links yet.')}</Text> : <LoadState loading={!err} err={err} onRetry={load} />}
      <Card><Field placeholder={$t('app.screens.AffiliateLinks.pid', 'Product code from the seller')} value={pid} onChangeText={setPid} autoCapitalize="none" />
        <Btn small title={$t('app.screens.AffiliateLinks.make', 'Make my link')} disabled={!pid.trim()} onPress={make} /></Card>
    </Section>
    <Section title={$t('app.screens.AffiliateLinks.got', 'I got a link')}>
      <Card><Field placeholder={$t('app.screens.AffiliateLinks.code', 'Link code')} value={code} onChangeText={setCode} autoCapitalize="none" />
        <Btn small kind="ghost" title={$t('app.screens.AffiliateLinks.use', 'Use this link')} disabled={code.trim().length < 4} onPress={open} /></Card>
    </Section>
    {prods.length ? <Section title={$t('app.screens.AffiliateLinks.sell', 'Let others recommend my products')}>
      <Card>{prods.map(p => <ToggleRow key={p.id} label={`${p.title} · ${p.id}`} value={p.on} onChange={v => allow(p, v)} />)}</Card></Section> : null}
    <Commission /><DirectUpi show={show} />
    {toast}
  </Screen>;
}

/** The way in, shown on the seller's sales screen only while the switch is on. */
export function AffiliateEntry({ navigation }: { navigation: any }) {
  const on = useConfig(x => { const f = x.cfg.features as any; return f.creatorAffiliate === true || (f.shop === true && f.shopCreators === true); });
  return on ? <Card><Row icon="link" title={$t('app.screens.AffiliateLinks.title', 'Affiliate links')} sub={$t('app.screens.AffiliateLinks.entry', 'Recommend a product, or let others recommend yours')} onPress={() => navigation.navigate('AffiliateLinks')} /></Card> : null;
}
