// The shop, after buying: my orders, one order with its steps, collecting with a code, something wrong, and the bill (features.shop, OFF).
import React, { useEffect, useRef, useState } from 'react';
import QRCode from 'react-native-qrcode-svg';
import { Text, View } from 'react-native';
import { C, S, T } from '../../theme/tokens';
import { Btn, Card, Chip, Choices, Field, Header, LoadState, Row, useToast } from '../../components/UI';
import { Icon } from '../../components/Icon';
import { confirm } from '../../lib/dialog';
import { downloadPdf } from '../../lib/downloadPdf';
import { date, dateTime, inr } from '../../lib/locale';
import { openLinkSafely } from '../../lib/linkSafety';
import { pickMedia } from '../../lib/media';
import { uploadMedia } from '../../lib/uploads';
import { t as $t, useSwitch } from '../../lib/config';
import { LEFT, stateWord, stepsOf, stepWord } from '../../shop/rules';
import { shop } from '../../shop/api';
import type { Order, OrderPart } from '../../shop/types';
import { askShop, bold, Costs, failed, gap, head, Pic, putLine, ShopPage, useLoad, wrap } from './bits';

type Show = 'all' | 'coming' | 'done' | 'returned';
export function ShopOrders({ route, navigation }: any) {
  const help = route?.params?.help === true; const [show, setShow] = useState<Show>('all'); const [q, setQ] = useState(''); const [d, setD] = useState<{ items: Order[]; next: string | null } | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const n = useRef(0);
  const load = async (more = false) => { const me = ++n.current; setErr(null); setBusy(true); try { const r = await shop.orders(show, q, more ? d?.next : null); if (me === n.current) setD(more && d ? { ...r, items: [...d.items, ...r.items] } : r); } catch (e) { if (me === n.current) setErr(failed(e)); } finally { if (me === n.current) setBusy(false); } };
  useEffect(() => { const t = setTimeout(() => load(), q ? 350 : 0); return () => { clearTimeout(t); n.current++; }; }, [show, q]);      // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => navigation.addListener?.('focus', () => load()), [show, q]);      // eslint-disable-line react-hooks/exhaustive-deps
  return <ShopPage kept onRefresh={() => load()} onEndReached={() => { if (d?.next && !busy) load(true); }}><Header title={$t("app.screens.shop.Orders.my_orders", "My orders")} sub={help ? $t('app.shop.help_which', 'Which order is it about?') : undefined} />
    <Field placeholder={$t("app.screens.shop.Orders.search_my_orders", "Search my orders")} value={q} onChangeText={setQ} maxLength={60} />
    <View style={{ marginBottom: S.md }}><Choices<Show> value={show} onChange={k => { setD(null); setShow(k); }} options={[{ key: 'all', label: $t('app.shop.o_all', 'All') }, { key: 'coming', label: $t('app.shop.o_coming', 'Coming') }, { key: 'done', label: $t('app.shop.o_done', 'Done') }, { key: 'returned', label: $t('app.shop.o_returned', 'Returned') }]} /></View>
    {err ? <LoadState err={err} onRetry={() => load()} /> : !d ? <LoadState loading /> : !d.items.length ? <LoadState empty={$t('app.shop.no_orders', 'No orders here.')} /> : null}
    {d?.items.map(o => <Card key={o.id} style={{ marginBottom: S.sm }} onPress={() => o.way === 'store' && o.id.startsWith('biz-') ? navigation.navigate('BizOrders') : navigation.navigate('ShopOrder', { id: o.id })}>
      <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.sm }}><Text style={T.small}>{o.number}, {date(o.at)}</Text><Text style={bold()}>{inr(o.total)}</Text></View>
      {o.parts.map(p => <View key={p.id} style={{ flexDirection: 'row', gap: S.md, alignItems: 'center', marginTop: S.sm }}><Pic uri={p.lines[0]?.picture ?? null} size={48} /><View style={{ flex: 1, minWidth: 0 }}><Text numberOfLines={1} style={bold()}>{p.lines.map(l => l.name).join(', ')}</Text><Text style={T.small}>{p.store.name}</Text></View><Text style={{ color: LEFT.includes(p.state) ? C.inkSoft : C.violet, fontWeight: '700', fontSize: 13, maxWidth: 110, textAlign: 'right' }}>{o.way === 'outside' ? $t('app.shop.their_page', 'Their page') : stateWord(p.state, $t, !!p.collect)}</Text></View>)}
    </Card>)}
    {busy && d ? <Text style={T.small}>{$t("app.screens.shop.Orders.loading", "Loading…")}</Text> : null}
  </ShopPage>;
}

function Steps({ p }: { p: OrderPart }) {
  const all = stepsOf(p); return <View style={gap}>{all.map((s, i) => <View key={`${s.state}${i}`} accessible accessibilityLabel={`${stepWord(s, $t, !!p.collect)}${s.at ? `, ${dateTime(s.at)}` : `, ${$t('app.shop.not_yet', 'not yet')}`}`} style={{ flexDirection: 'row', gap: S.md }}>
    <View style={{ alignItems: 'center' }}><View style={{ width: 22, height: 22, borderRadius: 11, borderWidth: 2, borderColor: C.violet, backgroundColor: s.at ? C.violet : 'transparent', alignItems: 'center', justifyContent: 'center' }}>{s.at ? <Icon name={LEFT.includes(s.state) ? 'close' : 'check'} size={12} color={C.bg} /> : null}</View>{i < all.length - 1 ? <View style={{ width: 2, flex: 1, minHeight: 16, backgroundColor: all[i + 1].at ? C.violet : C.line }} /> : null}</View>
    <View style={{ paddingBottom: S.md, flex: 1 }}><Text style={{ color: s.at ? C.ink : C.inkSoft, fontWeight: s.at ? '700' : '500' }}>{stepWord(s, $t, !!p.collect)}</Text>{s.at ? <Text style={T.small}>{dateTime(s.at)}</Text> : null}</View></View>)}</View>;
}
export function ShopOrder({ route, navigation }: any) {
  const id = String(route?.params?.id ?? ''); const { d, load, put, state } = useLoad(() => shop.order(id), [id]); const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const canRepeat = useSwitch('shopRepeat'); const live = !!d?.parts.some(p => ['placed', 'accepted', 'packed', 'picked_up'].includes(p.state));
  useEffect(() => { if (!live) return; const t = setInterval(load, 30_000); return () => clearInterval(t); }, [live, load]);
  const run = async (fn: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await fn(); } catch (e) { show(failed(e), 'err'); load(); } finally { setBusy(false); } };
  const cancel = (p: OrderPart) => run(async () => { if (await confirm({ title: $t('app.shop.cancel_q', 'Cancel this part?'), message: $t('app.shop.cancel_m', 'Nothing is charged. The shop is told at once.'), ok: $t('app.shop.cancel_ok', 'Cancel it'), destructive: true })) put(await shop.cancel(id, p.id)); });
  const again = (p: OrderPart) => run(async () => { for (const l of p.lines) await putLine(l.productId, l.variantId ?? null, l.qty); navigation.navigate('ShopCart'); });
  return <ShopPage kept onRefresh={load} toast={toast}><Header title={d ? d.number : $t('app.shop.order', 'Order')} sub={d ? date(d.at) : undefined} />{state}
    {d?.parts.map((p, i) => <Card key={p.id} style={{ marginBottom: S.md }}>
      <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.sm }}><Text style={[bold(), { flex: 1 }]}>{p.store.name}</Text>{d.parts.length > 1 ? <Text style={T.small}>{$t('app.shop.part_n', 'Part {a} of {b}').replace('{a}', String(i + 1)).replace('{b}', String(d.parts.length))}</Text> : null}</View>
      {p.lines.map((l, j) => <View key={j} style={{ flexDirection: 'row', gap: S.md, alignItems: 'center', marginTop: S.sm }}><Pic uri={l.picture} size={44} /><Text style={{ flex: 1, color: C.ink }}>{l.name}{l.variant ? `, ${l.variant}` : ''} × {l.qty}</Text><Text style={{ color: C.ink }}>{inr(l.price * l.qty)}</Text></View>)}
      {p.collect && !LEFT.includes(p.state) && p.state !== 'delivered' ? <View style={{ alignItems: 'center', marginTop: S.lg }}><View style={{ padding: 12, backgroundColor: '#fff', borderRadius: 16 }}><QRCode value={p.collect.code} size={180} /></View><Text style={[bold(), { marginTop: S.sm }]}>{$t("app.screens.shop.Orders.show_this_at_the_counter", "Show this at the counter")}</Text><Text selectable style={T.small}>{p.collect.code}</Text>{p.collect.until ? <Text style={T.small}>{$t('app.shop.kept_until', 'Kept until {t}').replace('{t}', dateTime(p.collect.until))}</Text> : null}</View> : null}
      <Steps p={p} />
      {p.driver && p.state === 'picked_up' ? <Text style={{ color: C.ink }}>{p.driver.minutes === null ? $t('app.shop.driver', '{n} is bringing it').replace('{n}', p.driver.name) : $t('app.shop.driver_m', '{n} is bringing it, about {m} minutes').replace('{n}', p.driver.name).replace('{m}', String(p.driver.minutes))}</Text> : null}
      {p.doorCode && p.state === 'picked_up' ? <View style={{ ...gap, borderWidth: 1, borderColor: C.line, borderRadius: 16, padding: S.md }}><Text style={T.small}>{$t("app.screens.shop.Orders.delivery_code_tell_it_only_at_your_door", "Delivery code. Tell it only at your door.")}</Text><Text selectable style={{ color: C.ink, fontSize: 26, fontWeight: '800', letterSpacing: 4 }}>{p.doorCode}</Text></View> : null}
      {p.problem ? <View style={{ ...gap, borderWidth: 1, borderColor: C.line, borderRadius: 16, padding: S.md }}><Text style={bold()}>{p.problem.what}</Text><Text style={T.small}>{p.problem.text}</Text></View> : null}
      <View style={[wrap, gap]}>
        {p.canCancel ? <Chip icon="close" label={$t("app.screens.shop.Orders.cancel", "Cancel")} onPress={() => cancel(p)} /> : null}
        {p.canReport ? <Chip icon="flag" label={$t("app.screens.shop.Orders.something_wrong", "Something wrong?")} onPress={() => navigation.navigate('ShopProblem', { id, part: p.id, name: p.lines.map(l => l.name).join(', ') })} /> : null}
        {p.hasBill ? <Chip icon="copy" label={$t("app.screens.shop.Orders.bill", "Bill")} onPress={() => navigation.navigate('ShopBill', { id, part: p.id })} /> : null}
        {p.lines.find(l => l.canReview) ? <Chip icon="star" label={$t("app.screens.shop.Orders.write_a_review", "Write a review")} onPress={() => navigation.navigate('ShopReviews', { id: p.lines.find(l => l.canReview)!.productId, name: p.lines.find(l => l.canReview)!.name, write: true })} /> : null}
        {d.way === 'loopvib' && (p.state === 'delivered' || LEFT.includes(p.state)) ? <Chip icon="redo" label={$t("app.screens.shop.Orders.order_again", "Order again")} onPress={() => again(p)} /> : null}
        {canRepeat && d.way === 'loopvib' && !LEFT.includes(p.state) ? <Chip icon="clock" label={$t('app.shop.repeat', 'Every day or week')} onPress={() => navigation.navigate('ShopRepeats', { service: p.service, lines: p.lines.map(l => ({ productId: l.productId, variantId: l.variantId ?? null, name: l.name, qty: l.qty })) })} /> : null}
        <Chip icon="chat" label={$t("app.screens.shop.Orders.ask_the_shop", "Ask the shop")} onPress={() => run(() => askShop(navigation, p.store.id, p.id))} />
      </View></Card>)}
    {d ? <>{d.url ? <Btn title={$t("app.screens.shop.Orders.open_their_page", "Open their page")} onPress={() => { if (d.url) openLinkSafely(d.url); }} /> : null}<Text style={head()}>{$t("app.screens.shop.Orders.what_it_cost", "What it cost")}</Text><Costs costs={d.costs} total={d.total} name={$t('app.shop.total', 'Total')} /><Text style={[T.small, gap]}>{d.payWay}{d.address ? `\n${d.address.name}, ${d.address.text}, ${d.address.pin}` : ''}</Text>
      <Card style={{ ...gap, paddingVertical: 4 }}><Row icon="bulb" title={$t("app.screens.shop.Orders.get_help_from_loopvib", "Get help from LoopVib")} onPress={() => navigation.navigate('ContactSupport', { about: d.number })} /></Card></> : null}
  </ShopPage>;
}

const WHAT = (): [string, string][] => [['damaged', $t('app.shop.p_damaged', 'It is damaged')], ['wrong', $t('app.shop.p_wrong', 'Wrong product')], ['missing', $t('app.shop.p_missing', 'Something is missing')], ['spoilt', $t('app.shop.p_spoilt', 'Not fresh')], ['other', $t('app.shop.p_other', 'Something else')]];
export function ShopProblem({ route, navigation }: any) {
  const { id, part, name } = route?.params ?? {}; const { toast, show } = useToast(); const [what, setWhat] = useState<string | null>(null); const [text, setText] = useState(''); const [media, setMedia] = useState<string[]>([]); const [want, setWant] = useState<'money' | 'new'>('money'); const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await fn(); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const photo = () => run(async () => { const m = await pickMedia('gallery', 'all'); if (m) { const u = await uploadMedia(m.uri, m.mime, m.name); setMedia(x => [...x, u.url].slice(0, 5)); } });
  return <ShopPage kept toast={toast}><Header title={$t("app.screens.shop.Orders.something_wrong", "Something wrong?")} sub={name} />
    <Card style={{ paddingVertical: 4 }}>{WHAT().map(([k, l]) => <Row key={k} icon={what === k ? 'check' : 'flag'} title={l} onPress={() => setWhat(k)} right={what === k ? <Text style={{ color: C.violet, fontWeight: '700' }}>{$t("app.screens.shop.Orders.chosen", "Chosen")}</Text> : <View />} />)}</Card>
    <View style={gap}><Field label={$t("app.screens.shop.Orders.tell_the_shop_what_happened", "Tell the shop what happened")} value={text} onChangeText={setText} multiline maxLength={1000} /></View>
    <View style={wrap}>{media.map((u, i) => <Chip key={u} icon="image" label={$t('app.shop.photo_n', 'Photo {n}, take out').replace('{n}', String(i + 1))} onPress={() => setMedia(x => x.filter(y => y !== u))} />)}{media.length < 5 ? <Btn small kind="ghost" title={$t("app.screens.shop.Orders.add_a_photo_or_video", "Add a photo or video")} disabled={busy} onPress={photo} /> : null}</View>
    <Text style={head()}>{$t("app.screens.shop.Orders.i_want", "I want")}</Text><Choices value={want} onChange={setWant} options={[{ key: 'money', label: $t('app.shop.want_money', 'My money back') }, { key: 'new', label: $t('app.shop.want_new', 'A new one') }]} />
    <Text style={[T.small, gap]}>{$t("app.screens.shop.Orders.the_shop_answers_first_if_you_don_t_agre", "The shop answers first. If you don’t agree, LoopVib staff decide.")}</Text>
    <Btn style={gap} title={$t("app.screens.shop.Orders.send", "Send")} disabled={busy || !what || (what === 'other' && !text.trim())} onPress={() => run(async () => { await shop.problem(String(id), String(part), { what: what!, text: text.trim(), media, want }); navigation.goBack(); })} /></ShopPage>;
}

export function ShopBill({ route }: any) {
  const { id, part } = route?.params ?? {}; const { d, load, state } = useLoad(() => shop.bill(String(id), String(part)), [id, part]); const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const pdf = async () => { if (busy || !d?.pdf) return; setBusy(true); try { show(await downloadPdf(d.pdf, d.number)); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  return <ShopPage kept onRefresh={load} toast={toast}><Header title={$t("app.screens.shop.Orders.bill", "Bill")} sub={d?.number} />{state}
    {d ? <><Card style={{ gap: 8 }}>{d.lines.map((l, i) => <View key={i} style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.md }}><Text style={{ color: C.ink, flex: 1 }}>{l.name} × {l.qty}</Text><Text style={{ color: C.ink }}>{inr(l.amount)}</Text></View>)}</Card>
      <View style={gap}><Costs costs={d.costs} total={d.total} name={$t('app.shop.total', 'Total')} /></View>
      <Card style={{ ...gap, paddingVertical: 4 }}><Row title={$t("app.screens.shop.Orders.sold_by", "Sold by")} sub={d.gstin ? `${d.soldBy}, GST ${d.gstin}` : d.soldBy} /><Row title={$t("app.screens.shop.Orders.order", "Order")} sub={d.order} /><Row title={$t("app.screens.shop.Orders.paid_with", "Paid with")} sub={d.payWay} /></Card>
      {d.pdf ? <Btn style={gap} title={$t("app.screens.shop.Orders.save_the_pdf", "Save the PDF")} disabled={busy} onPress={pdf} /> : null}</> : null}</ShopPage>;
}
