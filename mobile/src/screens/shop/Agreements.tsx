// Agreements between LoopVib and a store, a delivery person or a partner (server: backend/app/shop_agreements.py, shopAgreements, OFF).
// Reading and answering stay open while the switch is off. Nothing counts before this person says yes to exactly the text on this page.
import React, { useCallback, useState } from 'react';
import { Text, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { C, S, T, vfs, vsp } from '../../theme/tokens';
import { Btn, Card, Field, Header, LoadState, Row, Screen, useToast } from '../../components/UI';
import { call } from '../../lib/api';
import { t as $t } from '../../lib/config';
import { downloadFile } from '../../lib/downloadPdf';
import { date, dateTime } from '../../lib/locale';
import { agreementDays, agreementNow, waitsForMe, type Agreement, type AgreementFull, type AgreementNow } from '../../lib/agreementRules';
import { useGet } from './Cases';

const wrap = { flexDirection: 'row' as const, flexWrap: 'wrap' as const, gap: S.sm };
const ink = { color: C.ink }; const head = { color: C.ink, fontWeight: '700' as const, fontSize: vfs(16) };
const failed = (e: any): string => e?.message ?? $t('app.shop.failed', 'That didn’t work. Try again.');
const nowText = (n: AgreementNow): string => ({
  ask: $t('app.shop.agr.n_ask', 'Waiting for your answer'), yes: $t('app.shop.agr.n_yes', 'You said yes'), later: $t('app.shop.agr.n_later', 'You said yes. It has not begun yet'), soon: $t('app.shop.agr.n_soon', 'You said yes. It ends soon'),
  no: $t('app.shop.agr.n_no', 'You said no'), newer: $t('app.shop.agr.n_newer', 'A newer version counts now'), over: $t('app.shop.agr.n_over', 'It has ended') })[n];
const daysText = (a: Agreement): string => { const d = agreementDays(a); const from = d.from ? $t('app.shop.agr.from', 'From {d}').replace('{d}', date(d.from)) : $t('app.shop.agr.from_yes', 'From your yes'); return `${from}. ${d.last ? $t('app.shop.agr.until', 'Last day {d}').replace('{d}', date(d.last)) : $t('app.shop.agr.no_end', 'No end')}`; };

export function ShopAgreements({ navigation }: any) {
  const { d, load, state } = useGet<{ items: Agreement[] }>('/shop/agreements'); const now = Date.now();
  return <Screen onRefresh={load}><Header title={$t('app.shop.agr.list', 'Agreements')} sub={$t('app.shop.agr.list_sub', 'What you and LoopVib agreed on')} />{state}
    {d && !d.items.length ? <LoadState empty={$t('app.shop.agr.none', 'No agreements yet.')} /> : null}
    {d?.items.length ? <Card style={{ paddingVertical: vsp(4) }}>{d.items.map(a => <Row key={a.id} icon={waitsForMe(a) ? 'bell' : 'shield'} title={a.title} sub={`${a.name}. ${nowText(agreementNow(a, now))}`} onPress={() => navigation.navigate('ShopAgreement', { id: a.id })} />)}</Card> : null}
  </Screen>;
}

/** On "Account standing": only for somebody who has one. */
export function ShopAgreementsRow({ navigation }: any) {
  const [l, setL] = useState<Agreement[]>([]); useFocusEffect(useCallback(() => { let on = true; call<{ items: Agreement[] }>('GET', '/shop/agreements').then(r => { if (on) setL(r.items); }).catch(() => {}); return () => { on = false; }; }, []));
  const n = l.filter(waitsForMe).length;
  return l.length ? <Card style={{ marginTop: S.md }}><Row icon="shield" title={$t('app.shop.agr.list', 'Agreements')} sub={n ? $t('app.shop.agr.n_ask', 'Waiting for your answer') : String(l.length)} onPress={() => navigation.navigate('ShopAgreements')} /></Card> : null;
}

export function ShopAgreement({ route }: any) {
  const id = encodeURIComponent(String(route?.params?.id ?? '')); const { d, put, load, state } = useGet<AgreementFull>(`/shop/agreements/${id}`); const { toast, show } = useToast();
  const [busy, setBusy] = useState(false); const [refuse, setRefuse] = useState(false); const [why, setWhy] = useState(''); const [opened, setOpened] = useState(false);
  const run = async (f: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await f(); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const open = () => run(async () => { await downloadFile(`/shop/agreements/${id}/file`, `agreement.${d?.file ?? 'pdf'}`); setOpened(true); });
  const yes = () => run(async () => { put(await call<AgreementFull>('POST', `/shop/agreements/${id}/yes`, { seen: d!.seen })); show($t('app.shop.agr.said_yes', 'Your yes is kept, with the day and the text')); });
  const no = () => run(async () => { put(await call<AgreementFull>('POST', `/shop/agreements/${id}/no`, { why: why.trim() })); setRefuse(false); setWhy(''); show($t('app.shop.agr.said_no', 'Sent. Nothing was agreed')); });
  const mustOpen = !!d?.file && !opened;
  return <View style={{ flex: 1 }}><Screen onRefresh={load}><Header title={d?.title ?? $t('app.shop.agr.one', 'Agreement')} sub={d?.name} />{state}
    {d ? <>
      <Card style={{ gap: S.xs, marginBottom: S.md }}><Text accessibilityLiveRegion="polite" style={head}>{nowText(agreementNow(d, Date.now()))}</Text>
        <Text style={ink}>{daysText(d)}</Text><Text style={T.small}>{`${d.kindName}. ${$t('app.shop.agr.version', 'Version {n}').replace('{n}', String(d.version))}. ${d.where}`}</Text>
        {d.acceptedAt ? <Text style={T.small}>{$t('app.shop.agr.when', 'You said yes on {d}').replace('{d}', dateTime(d.acceptedAt))}</Text> : null}</Card>
      {d.words ? <Card style={{ marginBottom: S.md }}><Text selectable style={ink}>{d.words}</Text></Card> : null}
      {d.file ? <Card style={{ gap: S.sm, marginBottom: S.md }}><Text style={head}>{$t('app.shop.agr.file', 'The paper')}</Text><View style={wrap}><Btn small kind={mustOpen && d.canAnswer ? undefined : 'ghost'} title={$t('app.shop.agr.open', 'Open the paper')} disabled={busy} onPress={open} /></View></Card> : null}
      {d.canAnswer && !refuse ? <Card style={{ gap: S.sm }}><Text style={ink}>{$t('app.shop.agr.ask', 'Read all of it first. Ask somebody you trust if a word is not clear. Nothing counts before your yes.')}</Text>
        {mustOpen ? <Text style={T.small}>{$t('app.shop.agr.open_first', 'Open the paper first, then you can say yes.')}</Text> : null}
        <View style={wrap}><Btn small title={$t('app.shop.agr.yes', 'I read it, yes')} disabled={busy || mustOpen} onPress={yes} /><Btn small kind="ghost" title={$t('app.shop.agr.no', 'No')} disabled={busy} onPress={() => setRefuse(true)} /></View></Card> : null}
      {d.canAnswer && refuse ? <Card style={{ gap: S.sm }}><Field label={$t('app.shop.agr.why', 'Why not? Our team reads it')} value={why} maxLength={500} multiline onChangeText={setWhy} />
        <View style={wrap}><Btn small title={$t('app.shop.agr.send', 'Send')} disabled={busy || why.trim().length < 5} onPress={no} /><Btn small kind="ghost" title={$t('app.shop.agr.back', 'Back')} disabled={busy} onPress={() => setRefuse(false)} /></View></Card> : null}
    </> : null}</Screen>{toast}</View>;
}
