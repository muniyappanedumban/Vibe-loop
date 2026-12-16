// L1495 creator affiliate links (features.creatorAffiliate, OFF). Real numbers from the server; nothing is paid from here.
import { t as $t } from '../lib/config';
import React, { useCallback, useEffect, useState } from 'react';
import { Text } from 'react-native';
import * as Clipboard from 'expo-clipboard';
import { Screen, Header, Card, Btn, Field, Row, Section, ToggleRow, useToast } from '../components/UI';
import { T } from '../theme/tokens';
import { call } from '../lib/api';
import { useConfig } from '../lib/config';

type Link = { code: string; product: string; title?: string | null; paused: boolean; opens: number; paidOrders: number; paidAmount: number; commission: number };
type Mine = { items: Link[]; percent: number; windowDays: number };
type Prod = { id: string; title: string; on: boolean };
const inr = (p: number) => `₹${(p / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;

export function AffiliateLinks({ route }: any) {
  const on = useConfig(x => { const f = x.cfg.features as any; return f.creatorAffiliate === true || (f.shop === true && f.shopCreators === true); }); const { toast, show } = useToast();
  const [mine, setMine] = useState<Mine | null>(null); const [prods, setProds] = useState<Prod[]>([]); const [pid, setPid] = useState<string>(route?.params?.productId ?? ''); const [code, setCode] = useState('');
  const load = useCallback(() => { call<Mine>('GET', '/affiliate/links').then(setMine).catch(() => setMine(null)); call<{ items: Prod[] }>('GET', '/affiliate/products').then(r => setProds(r.items)).catch(() => setProds([])); }, []);
  useEffect(() => { if (on) load(); }, [on, load]);
  if (!on) return <Screen><Header title={$t('app.screens.AffiliateLinks.title', 'Affiliate links')} /><Text style={T.small}>{$t('app.screens.AffiliateLinks.off', 'Affiliate links are not available right now.')}</Text></Screen>;
  const fail = (e: any) => show(e?.message ?? $t('app.screens.AffiliateLinks.not_done', 'Not done'));
  const make = () => call<{ code: string }>('POST', '/affiliate/links', { productId: pid.trim() }).then(async r => { await Clipboard.setStringAsync(r.code); show($t('app.screens.AffiliateLinks.copied', 'Link code copied')); setPid(''); load(); }).catch(fail);
  const allow = (p: Prod, v: boolean) => call('POST', `/affiliate/products/${encodeURIComponent(p.id)}`, { on: v }).then(load).catch(fail);
  const open = () => call<{ productId: string; disclosure: string }>('POST', '/affiliate/open', { code: code.trim() }).then(r => { show(r.disclosure); setCode(''); }).catch(fail);
  return <Screen>
    <Header title={$t('app.screens.AffiliateLinks.title', 'Affiliate links')} sub={mine ? `${$t('app.screens.AffiliateLinks.rate', 'Commission')} ${mine.percent}% · ${mine.windowDays} ${$t('app.screens.AffiliateLinks.days', 'days')}. ${$t('app.screens.AffiliateLinks.no_payout', 'A statement only: payouts are not switched on.')}` : undefined} />
    <Section title={$t('app.screens.AffiliateLinks.mine', 'My links')}>
      {mine?.items.length ? <Card>{mine.items.map(l => <Row key={l.code} icon="link" title={`${l.title ?? l.code}${l.paused ? ` · ${$t('app.screens.AffiliateLinks.paused', 'paused')}` : ''}`}
        sub={`${l.opens} ${$t('app.screens.AffiliateLinks.opens', 'opens')} · ${l.paidOrders} ${$t('app.screens.AffiliateLinks.orders', 'paid orders')} · ${inr(l.paidAmount)} · ${$t('app.screens.AffiliateLinks.rate', 'Commission')} ${inr(l.commission)}`}
        onPress={async () => { await Clipboard.setStringAsync(l.code); show($t('app.screens.AffiliateLinks.copied', 'Link code copied')); }} />)}</Card>
        : <Text style={T.small}>{$t('app.screens.AffiliateLinks.none', 'You have no links yet.')}</Text>}
      <Card><Field placeholder={$t('app.screens.AffiliateLinks.pid', 'Product code from the seller')} value={pid} onChangeText={setPid} autoCapitalize="none" />
        <Btn small title={$t('app.screens.AffiliateLinks.make', 'Make my link')} disabled={!pid.trim()} onPress={make} /></Card>
    </Section>
    <Section title={$t('app.screens.AffiliateLinks.got', 'I got a link')}>
      <Card><Field placeholder={$t('app.screens.AffiliateLinks.code', 'Link code')} value={code} onChangeText={setCode} autoCapitalize="none" />
        <Btn small kind="ghost" title={$t('app.screens.AffiliateLinks.use', 'Use this link')} disabled={code.trim().length < 4} onPress={open} /></Card>
    </Section>
    {prods.length ? <Section title={$t('app.screens.AffiliateLinks.sell', 'Let others recommend my products')}>
      <Card>{prods.map(p => <ToggleRow key={p.id} label={`${p.title} · ${p.id}`} value={p.on} onChange={v => allow(p, v)} />)}</Card></Section> : null}
    {toast}
  </Screen>;
}

/** The way in, shown on the seller's sales screen only while the switch is on. */
export function AffiliateEntry({ navigation }: { navigation: any }) {
  const on = useConfig(x => { const f = x.cfg.features as any; return f.creatorAffiliate === true || (f.shop === true && f.shopCreators === true); });
  return on ? <Card><Row icon="link" title={$t('app.screens.AffiliateLinks.title', 'Affiliate links')} sub={$t('app.screens.AffiliateLinks.entry', 'Recommend a product, or let others recommend yours')} onPress={() => navigation.navigate('AffiliateLinks')} /></Card> : null;
}
