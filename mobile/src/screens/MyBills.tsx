// My bills (features.ownBills, OFF; server: own_bills.py): finished orders and rides of our apps and the shop, month by month. PDF, Excel, a list for the
// office, and one bill put on a chat's Hush Tab. No money moves here, and the list is not a tax invoice.
import { MoneyTop } from '../components/MoneyTop';
import { vsp } from '../theme/tokens';
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Bar, Btn, Card, Chip, Choices, Header, LoadState, Row, Screen, Segmented, useToast } from '../components/UI';
import { BillingDetails } from '../components/BillingDetails';
import { t as $t, useConfig, useSwitch } from '../lib/config';
import { call, online } from '../lib/api';
import { useFiles } from '../components/useFiles';
import { date, inr } from '../lib/locale';
import { useChat } from '../chat/useChat';
import { PartEnd } from '../chat/PartEnd';
import { useShown } from '../chat/vault';
import { bold, failed, gap, useLoad, wrap } from './shop/bits';
import { monthNow, monthStep, share } from '../lib/myBills';

type Item = { id: string; source: string; name: string; title: string; number: string; at: number; amount: number | null; test: boolean; office: boolean; shared: string | null; open: { screen: string; id: string } | null };
type Bills = { month: string; total: number; sources: { id: string; name: string; total: number; count: number }[]; items: Item[]; can: { files: boolean; office: boolean; share: boolean } };
const e = encodeURIComponent;

/** Which chat a cost goes to. Hidden chats aren't listed. */
export function PickChat({ onPick, busy, only = () => true }: { onPick: (id: string) => void; busy: boolean; only?: (c: any) => boolean }) {
  const shown = useShown(); const list = useChat(s => s.convs).filter(c => !c.request && !c.self && shown(c.id) && only(c)).slice(0, 40);
  if (!list.length) return <PartEnd part="convs" none={<Text style={T.small}>{$t('app.bills.no_chats', 'No chats yet. Start one in Hush first.')}</Text>} />;
  return <>{list.map(c => <Row key={c.id} icon={c.group ? 'users' : 'chat'} title={c.group ? c.title : c.members[0]?.name ?? ''} onPress={() => { if (!busy) onPick(c.id); }} />)}</>;
}

export function MyBills({ navigation }: any) {
  const on = useSwitch('ownBills'); const tab = useConfig(s => (s.cfg as any).addons?.hush?.tab !== false); const { toast, show } = useToast();
  const [month, setMonth] = useState(monthNow()); const [src, setSrc] = useState('all'); const [at, setAt] = useState<string | null>(null); const [pick, setPick] = useState(false); const [busy, setBusy] = useState(false);
  const { d: got, load, state } = useLoad<Bills | null>(() => (on && online() ? call<Bills>('GET', `/me/all-bills?month=${month}`) : Promise.resolve(null)), [on, month]);
  const d = got?.month === month ? got : null; const can = d?.can ?? { files: false, office: false, share: false }; const label = date(Date.parse(`${month}-15T06:00:00Z`), { month: 'long', year: 'numeric' });
  const source = d?.sources.some(s => s.id === src) ? src : 'all'; const list = d?.items.filter(x => source === 'all' || x.source === source) ?? []; const office = d?.items.filter(x => x.office && !x.test) ?? [];
  const run = async (fn: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await fn(); } catch (x) { show(failed(x), 'err'); } finally { setBusy(false); } };
  const step = (n: number) => { setMonth(monthStep(month, n)); setAt(null); setPick(false); };
  const files = useFiles(show), file = (format: 'pdf' | 'xlsx', forOffice: boolean) => files.get(`/me/all-bills/file?month=${month}&format=${format}${forOffice ? '&office=true' : source === 'all' ? '' : `&source=${e(source)}`}`, `${forOffice ? 'office' : 'bills'}-${month}.${format}`);
  const mark = (x: Item) => run(async () => { await call('PUT', '/me/all-bills/office', { on: !x.office, ids: [`${x.source}:${x.id}`] }); await load(); });
  const put = (x: Item, convId: string) => run(async () => { await call('POST', `/me/all-bills/${e(x.source)}/${e(x.id)}/share`, { convId }); setPick(false); await load(); navigation.navigate('HushTab', { convId }); });
  const title = $t('app.bills.title', 'My bills'); const options = [{ key: 'all', label: $t('app.bills.all', 'All') }, ...(d?.sources ?? []).map(s => ({ key: s.id, label: s.name }))];
  if (!on) return <Screen><Header title={title} /><LoadState empty={$t('app.shop.part_off', 'This part is turned off.')} /></Screen>;
  return <View style={{ flex: 1 }}><Screen onRefresh={load}><Header title={title} sub={$t('app.bills.sub', 'Our apps and the shop together')} />
    <View style={[wrap, { alignItems: 'center', justifyContent: 'space-between' }]}><Btn small kind="ghost" title={$t('app.bills.before', 'Month before')} onPress={() => step(-1)} /><Btn small kind="ghost" title={$t('app.bills.after', 'Next month')} disabled={month >= monthNow()} onPress={() => step(1)} /></View>
    {state}
    {d ? <>
      <MoneyTop who="my bills" label={label} amount={inr(d.total)} parts={d.sources.map(s => ({ name: s.name, value: s.total }))} style={gap}><Card style={gap}><Text style={T.small}>{label}</Text><Text style={[T.h2, { marginTop: 4 }]}>{inr(d.total)}</Text>
        {d.sources.map(s => <View key={s.id} style={{ marginTop: 10, gap: 5 }}><View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.md }}><Text style={[bold(), { flex: 1 }]}>{s.name}</Text><Text style={bold()}>{inr(s.total)}</Text></View><Bar pct={share(s.total, d.total)} /></View>)}</Card></MoneyTop>
      {d.sources.length > 1 ? <View style={gap}>{options.length < 5 ? <Segmented options={options} value={source} onChange={setSrc} /> : <Choices options={options} value={source} onChange={setSrc} />}</View> : null}
      {!list.length ? <LoadState empty={$t('app.bills.none', 'No bills in this month. An order shows here when it is finished.')} /> : <Card style={{ ...gap, paddingVertical: vsp(4) }}>{list.map(x => { const k = `${x.source}:${x.id}`; return <View key={k}>
        <Row icon={x.office ? 'check' : 'archive'} title={x.title} sub={[x.name, date(x.at), x.test ? $t('app.bills.test', 'Test, not counted') : x.office ? $t('app.bills.office_mark', 'For the office') : ''].filter(Boolean).join(', ')} right={<Text style={bold()}>{x.amount === null ? $t('app.bills.unknown', 'Not told') : inr(x.amount)}</Text>} onPress={() => { setAt(at === k ? null : k); setPick(false); }} />
        {at === k ? <View style={{ paddingBottom: S.md, gap: S.sm }}><View style={wrap}>
          {x.open ? <Chip icon="copy" label={$t('app.bills.see', 'See the bill')} onPress={() => navigation.navigate(x.open!.screen, { id: x.open!.id })} /> : null}
          {!x.test && can.office ? <Chip icon="archive" active={x.office} label={x.office ? $t('app.bills.office_off', 'Not for the office') : $t('app.bills.office_on', 'The office pays this')} onPress={() => mark(x)} /> : null}
          {x.shared && tab ? <Chip icon="users" label={$t('app.bills.open_tab', 'See who owes')} onPress={() => navigation.navigate('HushTab', { convId: x.shared })} /> : tab && can.share && !x.test && (x.amount ?? 0) > 0 ? <Chip icon="users" active={pick} label={$t('app.bills.split', 'Share the cost')} onPress={() => setPick(!pick)} /> : null}</View>
          {pick && !x.shared ? <><Text style={T.small}>{$t('app.bills.which_chat', 'Choose the chat. The cost is split equally and everyone there is told.')}</Text><PickChat busy={busy} onPick={id => put(x, id)} /></> : null}</View> : null}</View>; })}</Card>}
      {can.files && list.some(x => !x.test) ? <View style={[wrap, gap]}><Btn small icon="download" title={$t("app.screens.MyBills.pdf", "PDF")} disabled={files.busy} onPress={() => file('pdf', false)} /><Btn small kind="ghost" icon="download" title={$t("app.screens.MyBills.excel", "Excel")} disabled={files.busy} onPress={() => file('xlsx', false)} /></View> : null}
      {can.files && can.office && office.length ? <><Card style={gap}><Text style={bold()}>{$t('app.bills.office', 'For the office')}</Text><Text style={[T.small, { marginTop: 4 }]}>{$t('app.bills.office_n', '{n} chosen, {m}').replace('{n}', String(office.length)).replace('{m}', inr(office.reduce((a, x) => a + (x.amount ?? 0), 0)))}</Text>
        <View style={[wrap, gap]}><Btn small icon="download" title={$t("app.screens.MyBills.pdf", "PDF")} disabled={files.busy} onPress={() => file('pdf', true)} /><Btn small kind="ghost" icon="download" title={$t("app.screens.MyBills.excel", "Excel")} disabled={files.busy} onPress={() => file('xlsx', true)} /></View></Card><BillingDetails /></> : null}{files.note}
      <Text style={[T.small, gap, { color: C.inkSoft }]}>{$t('app.bills.note', 'This list is not a tax invoice. Each bill comes from the app or the shop. Orders of our other apps stay here for a limited time, so save the month you need.')}</Text>
    </> : null}</Screen>{toast}</View>;
}
