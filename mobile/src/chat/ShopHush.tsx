// Ordering in a store's Hush chat (owner 27 Dec; shopInHush, OFF). Server: shop_hush.py. The products, the cart, the checkout, the order's page and RAJI's help are the shop's own; here they are only shown in the chat.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, Text, useWindowDimensions, View } from 'react-native';
import { useFocusEffect, useNavigation } from '@react-navigation/native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Btn, Chip, Field } from '../components/UI';
import { call } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { t as $t, useSwitch } from '../lib/config';
import { clockTime, inr } from '../lib/locale';
import { MoModal } from '../lib/motion';
import { onEvent } from '../lib/realtime';
import { isShopCard, newQty, orderPage, payPage, toggle, type HushItem, type HushRoom, type OrderRef, type RowRef } from '../lib/shopHush';
import { Pic, bold, failed, putLine, rupees, wrap } from '../screens/shop/bits';
import { shop, useShop } from '../shop/api';
import { nextQty, notNow, stateWord, stepWord, stepsOf } from '../shop/rules';
import { keep, type HelpAnswer } from '../shop/storeApi';
import { goTo, hasPage } from '../shop/storeKit';
import type { PartState, ProductFull } from '../shop/types';
import { C, R, S, T } from '../theme/tokens';
import { vfs, vsp } from '../theme/scale';
import type { Conv } from './useChat';

const K = 'app.chat.ShopHush.', MOST = 10, e = encodeURIComponent;
type Show = (m: string, err?: boolean) => void;

/** A panel from below; the chat stays behind it. */
function Panel({ title, sub, onClose, children }: { title: string; sub?: string; onClose: () => void; children: React.ReactNode }) {
  const low = useSafeAreaInsets().bottom, { height } = useWindowDimensions();
  return <MoModal visible transparent animationType="slide" onRequestClose={onClose}>
    <KeyboardAvoidingView behavior={Platform.OS === 'ios' ? 'padding' : undefined} style={{ flex: 1, justifyContent: 'flex-end' }}>
      <Pressable accessibilityLabel={$t(K + 'close', 'Close')} onPress={onClose} style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, backgroundColor: 'rgba(11,16,34,0.5)' }} />
      <View style={{ backgroundColor: C.surface, borderTopLeftRadius: 28, borderTopRightRadius: 28, maxHeight: height * 0.86, width: '100%', maxWidth: 560, alignSelf: 'center', paddingBottom: Math.max(low, S.md) }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, padding: S.lg, paddingBottom: S.sm }}><View style={{ flex: 1 }}><Text accessibilityRole="header" style={[bold(), { fontSize: vfs(17) }]}>{title}</Text>{sub ? <Text style={T.small}>{sub}</Text> : null}</View>
          <Btn small kind="ghost" title={$t(K + 'close', 'Close')} onPress={onClose} /></View>
        <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ paddingHorizontal: S.lg, paddingBottom: S.lg, gap: S.md }}>{children}</ScrollView>
      </View>
    </KeyboardAvoidingView></MoModal>;
}

/** One product: its size and choices, how many, into the cart or straight to the checkout. Everything is asked of the shop again. */
function ProductPanel({ id, onClose }: { id: string; onClose: () => void }) {
  const nav = useNavigation<any>(); const [d, setD] = useState<ProductFull | null>(null), [why, setWhy] = useState(''), [vid, setV] = useState<string | null>(null), [picks, setPicks] = useState<string[]>([]), [n, setN] = useState(1), [busy, setBusy] = useState(false), [said, setSaid] = useState('');
  const load = () => { const who = scope(); setWhy(''); shop.product(id).then(r => { if (same(who)) setD(r); }, x => { if (same(who)) setWhy(failed(x)); }); };
  useEffect(load, [id]);
  if (!d) return <Panel title={$t(K + 'product', 'Product')} onClose={onClose}><Text accessibilityLiveRegion="polite" style={T.small}>{why || $t(K + 'loading', 'Loading…')}</Text>{why ? <Btn small kind="ghost" title={$t(K + 'again', 'Try again')} onPress={load} /> : null}</Panel>;
  const v = d.variants.find(x => x.id === vid) ?? (d.variants.length === 1 ? d.variants[0] : null), stock = v ? v.stock : d.stock, choices = d.choices ?? [], extra = choices.filter(c => picks.includes(c.id)).reduce((a, c) => a + c.price, 0), base = v ? v.price : d.price, price = base === null ? null : base + extra;
  const shut = notNow({ way: d.way, stock, storeOpen: d.storeOpen, opensAt: d.opensAt, wait: d.wait }, $t), here = d.orderWays.includes('loopvib'), ready = here && !shut && price !== null && (!d.variants.length || !!v);
  const add = async (go: boolean) => { if (busy || !ready) return; setBusy(true); setSaid('');
    try { const c = await shop.cart(); const had = c.parts.flatMap(p => p.lines).find(l => l.productId === d.id && l.variantId === (v?.id ?? null) && !l.group)?.qty ?? 0; const now = await putLine(d.id, v?.id ?? null, newQty(had, n, go, stock), choices.length ? picks : undefined);
      if (go) { onClose(); nav.navigate(payPage(now.parts.length)); } else setSaid($t(K + 'added', 'In your cart: {n}').replace('{n}', String(now.count))); }
    catch (x) { setSaid(failed(x)); } finally { setBusy(false); } };
  return <Panel title={d.name} sub={$t(K + 'from', 'From {s}').replace('{s}', d.store.name)} onClose={onClose}>
    <Pic uri={d.picture} kind={d.kind} ratio={2} name={d.name} />
    <Text style={[bold(), { fontSize: vfs(22) }]}>{rupees(price)}</Text>
    {d.variants.length ? <View style={wrap}>{d.variants.map(x => <Chip key={x.id} label={x.stock === 0 ? `${x.name} (${$t('app.shop.sold_out', 'Sold out')})` : x.name} active={x.id === v?.id} onPress={() => { setV(x.id); setN(1); }} />)}</View> : null}
    {choices.length ? <View style={wrap}>{choices.map(c => <Chip key={c.id} label={c.price ? `${c.name} +${rupees(c.price)}` : c.name} active={picks.includes(c.id)} onPress={() => setPicks(p => toggle(p, c.id, 99))} />)}</View> : null}
    {here && !shut ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md }}><Text style={[bold(), { flex: 1 }]}>{$t(K + 'how_many', 'How many')}</Text>
      <Btn small kind="ghost" title="−" says={$t(K + 'less', 'One less')} disabled={n <= 1} onPress={() => setN(Math.max(1, nextQty(n, -1, stock)))} /><Text accessibilityLiveRegion="polite" style={[bold(), { minWidth: 28, textAlign: 'center' }]}>{n}</Text>
      <Btn small kind="ghost" title="+" says={$t(K + 'more', 'One more')} disabled={stock !== null && n >= stock} onPress={() => setN(nextQty(n, 1, stock))} /></View> : null}
    {shut ? <Text accessibilityLiveRegion="polite" style={bold()}>{shut}</Text> : here && d.variants.length > 1 && !v ? <Text style={T.small}>{$t(K + 'size_first', 'Choose a size first')}</Text> : null}
    {said ? <Text accessibilityLiveRegion="polite" style={bold()}>{said}</Text> : null}
    {here && !shut ? <View style={wrap}><Btn style={{ flexGrow: 1 }} kind="ghost" title={$t('app.screens.shop.Product.add_to_cart', 'Add to cart')} disabled={busy || !ready} onPress={() => add(false)} /><Btn style={{ flexGrow: 1 }} title={price === null ? $t(K + 'order', 'Order') : `${$t(K + 'order', 'Order')} · ${rupees(price * n)}`} disabled={busy || !ready} onPress={() => add(true)} /></View> : null}
    <Btn small kind="ghost" title={$t(K + 'details', 'See all details')} onPress={() => { onClose(); nav.navigate('ShopProduct', { id: d.id }); }} />
  </Panel>;
}

/** One product in a row or in "Shop now". */
function Tile({ p, w, word, on, onPress }: { p: HushItem; w: number; word?: string; on?: boolean; onPress?: () => void }) {
  const shut = notNow(p, $t);
  return <Pressable accessibilityRole="button" accessibilityState={{ selected: !!on }} accessibilityLabel={[p.name, rupees(p.price), shut, word].filter(Boolean).join(', ')} disabled={!onPress} onPress={onPress} style={{ width: w, borderRadius: R.lg, borderWidth: on ? 2 : 1, borderColor: on ? C.violet : C.line, backgroundColor: C.surface, padding: vsp(8), gap: 4 }}>
    <Pic uri={p.picture} kind={p.kind} /><Text numberOfLines={2} style={[bold(), { fontSize: vfs(14) }]}>{p.name}</Text><Text style={bold()}>{rupees(p.price)}</Text>
    {shut ? <Text style={T.small}>{shut}</Text> : null}{word ? <Text style={{ color: C.violet, fontWeight: '700', fontSize: vfs(14), marginTop: 'auto' }}>{word}</Text> : null}</Pressable>;
}

/** The card in a message: a row of products, or one order whose steps move. */
export function ShopHushCard({ r }: { r: RowRef | OrderRef }) {
  const nav = useNavigation<any>(), w = Math.min(300, useWindowDimensions().width * 0.7); const [pick, setPick] = useState<string | null>(null), [ask, setAsk] = useState(false);
  if (r.k === 'row') return <View style={{ width: w }}>
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm }}>{r.items.map(p => <Tile key={p.id} p={p} w={132} word={r.mine ? undefined : $t(K + 'order', 'Order')} onPress={r.mine ? undefined : () => setPick(p.id)} />)}</ScrollView>
    {pick ? <ProductPanel id={pick} onClose={() => setPick(null)} /> : null}</View>;
  const to = orderPage(r), steps = stepsOf({ state: r.state as PartState, steps: r.steps as { state: PartState; at: number }[], collect: r.collect ? { code: '', until: null } : null }), last = steps.reduce((a, s, i) => (s.at ? i : a), -1);
  return <View style={{ width: w, backgroundColor: C.surface, borderRadius: R.lg, padding: S.md, gap: S.xs }}>
    <View style={{ flexDirection: 'row', gap: S.sm }}><View style={{ flex: 1 }}><Text style={bold()}>{$t(K + 'order_n', 'Order {n}').replace('{n}', r.number)}</Text><Text style={T.small}>{r.store.name}</Text></View><Text style={bold()}>{inr(r.total)}</Text></View>
    {r.lines.map((l, i) => <Text key={i} style={T.body}>{l.qty} × {[l.name, l.variant].filter(Boolean).join(', ')}</Text>)}
    {r.more ? <Text style={T.small}>{$t(K + 'and_more', 'and {n} more').replace('{n}', String(r.more))}</Text> : null}
    <View style={{ gap: 6, marginVertical: S.xs }}>{steps.map((s, i) => <View key={`${s.state}${i}`} accessible accessibilityLabel={`${stepWord(s, $t, r.collect)}, ${s.at ? clockTime(s.at) : $t('app.shop.not_yet', 'not yet')}`} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}>
      <View style={{ width: 12, height: 12, borderRadius: 6, borderWidth: 2, borderColor: s.at ? C.violet : C.line, backgroundColor: s.at ? C.violet : 'transparent' }} />
      <Text style={[T.body, { flex: 1 }, i === last && { fontWeight: '700' }, !s.at && { color: C.inkSoft }]}>{s.at ? stepWord(s, $t, r.collect) : stateWord(s.state, $t, r.collect)}</Text>{s.at ? <Text style={T.small}>{clockTime(s.at)}</Text> : null}</View>)}</View>
    <View style={wrap}><Btn small title={r.side === 'buyer' ? $t(K + 'track', 'Track order') : $t(K + 'open_order', 'Open order')} onPress={() => goTo(nav, to.name, to.params)} />{r.side === 'buyer' ? <Btn small kind="ghost" title={$t(K + 'help', 'Help')} onPress={() => setAsk(true)} /> : null}</View>
    {ask ? <AskPanel part={r.part} onClose={() => setAsk(false)} /> : null}</View>;
}

/** RAJI's answer about this order, from the shop's own help (shop_help.py). RAJI only reads: it orders, pays and cancels nothing. */
function AskPanel({ part, onClose }: { part?: string; onClose: () => void }) {
  const nav = useNavigation<any>(), raji = useSwitch('shopRaji'), H = 'app.shop.store.'; const [q, setQ] = useState(''), [busy, setBusy] = useState(false), [asked, setAsked] = useState(''), [a, setA] = useState<HelpAnswer | null>(null), [bad, setBad] = useState('');
  const go = (to: string, params?: object) => { onClose(); goTo(nav, to, params); };
  const ask = async (text: string) => { const x = text.trim().slice(0, 300); if (busy || x.length < 2) return; const who = scope(); setBusy(true); setBad(''); setA(null); setAsked(x); setQ(''); try { const r = await keep.ask({ text: x, side: 'buyer', partId: part }); if (same(who)) setA(r); } catch (y) { if (same(who)) { setBad(failed(y)); setQ(x); } } finally { setBusy(false); } };
  const person = () => go('ContactSupport', { subject: asked, details: [asked, a?.say ? `RAJI: ${a.say}` : ''].filter(Boolean).join('\n') });
  return <Panel title={raji ? $t(K + 'ask_raji', 'Ask RAJI') : $t(K + 'help', 'Help')} sub={raji ? $t(K + 'only_you', 'Only you see this. A person answers about money and complaints.') : undefined} onClose={onClose}>
    {!raji ? <Btn title={$t(H + 'help', 'Help')} onPress={() => go('ShopHelp', { part })} /> : <>
      {asked ? <Text style={[bold(), { textAlign: 'right' }]}>{asked}</Text> : null}
      {busy ? <Text style={T.small}>{$t(H + 'h_looking', 'Looking…')}</Text> : null}{bad ? <Text accessibilityRole="alert" style={T.body}>{bad}</Text> : null}
      {a ? <View accessibilityLiveRegion="polite" style={{ gap: S.sm, borderWidth: 1, borderColor: C.line, borderRadius: R.lg, padding: S.md }}><Text style={T.body}>{a.say}</Text>
        <View style={wrap}>{a.rows.filter(r => r.to && hasPage(nav, r.to)).map((r, i) => <Chip key={i} label={r.title} onPress={() => go(r.to, r.params)} />)}</View></View> : null}
      <View style={wrap}>{[$t(H + 'hq_where', 'Where is my order?'), $t(H + 'hq_bad', 'Something is wrong with my order'), $t(H + 'hq_back', 'I want my money back'), $t(H + 'hq_cancel', 'Cancel my order')].map(x => <Chip key={x} label={x} onPress={() => ask(x)} />)}</View>
      <Field label={$t(K + 'ask_about', 'Ask about this order, a product or delivery')} value={q} onChangeText={setQ} maxLength={300} onSubmitEditing={() => ask(q)} returnKeyType="send" />
      <View style={wrap}><Btn small title={$t(H + 'h_send', 'Ask')} disabled={busy || q.trim().length < 2} onPress={() => ask(q)} /><Btn small kind="ghost" title={$t(H + 'h_person', 'Write to a person')} onPress={person} /></View></>}
  </Panel>;
}

/** What the store sells now. The buyer opens one; the store chooses some and sends them as a row. */
function ShelfPanel({ cid, side, name, onClose, onPick, show }: { cid: string; side: 'buyer' | 'store'; name: string; onClose: () => void; onPick: (id: string) => void; show: Show }) {
  const [list, setList] = useState<HushItem[] | null>(null), [bad, setBad] = useState(''), [ids, setIds] = useState<string[]>([]), [busy, setBusy] = useState(false), [w, setW] = useState(0);
  const load = () => { const who = scope(); setBad(''); call<{ items: HushItem[] }>('GET', `/conv/${e(cid)}/shop/products`).then(r => { if (same(who)) setList(r.items); }, x => { if (same(who)) setBad(failed(x)); }); };
  useEffect(load, [cid]);
  const send = async () => { if (busy || !ids.length) return; setBusy(true); try { await call('POST', `/conv/${e(cid)}/shop/row`, { ids }); onClose(); } catch (x) { setBad(failed(x)); } finally { setBusy(false); } };
  return <Panel title={side === 'store' ? $t(K + 'send_products', 'Send products') : name} sub={side === 'store' ? $t(K + 'send_sub', 'Choose up to {n}. The buyer sees today’s price and stock.').replace('{n}', String(MOST)) : undefined} onClose={onClose}>
    {bad ? <><Text accessibilityRole="alert" style={T.body}>{bad}</Text>{list ? null : <Btn small kind="ghost" title={$t(K + 'again', 'Try again')} onPress={load} />}</> : !list ? <Text style={T.small}>{$t(K + 'loading', 'Loading…')}</Text> : !list.length ? <Text style={T.small}>{$t(K + 'nothing', 'Nothing is for sale here now.')}</Text> : null}
    {side === 'store' && list?.length ? <Btn title={ids.length ? $t(K + 'send_n', 'Send {n}').replace('{n}', String(ids.length)) : $t(K + 'send', 'Send')} disabled={busy || !ids.length} onPress={send} /> : null}
    <View onLayout={x => setW(Math.floor(x.nativeEvent.layout.width))} style={wrap}>{w ? (list ?? []).map(p => <Tile key={p.id} p={p} w={Math.floor((w - S.sm * (w > 460 ? 2 : 1)) / (w > 460 ? 3 : 2))} on={ids.includes(p.id)} word={side === 'buyer' ? $t(K + 'order', 'Order') : undefined} onPress={() => (side === 'buyer' ? onPick(p.id) : setIds(x => toggle(x, p.id, MOST)))} />) : null}</View>
  </Panel>;
}

/** Above the message box: what is in the cart from this store, and the ways in. */
export function ShopDock({ c, show }: { c: Conv; show: Show }) {
  const nav = useNavigation<any>(), x = c.shopChat!, inCart = useShop(s => s.cart); const [d, setD] = useState<HushRoom | null>(null), [shelf, setShelf] = useState(false), [pick, setPick] = useState<string | null>(null), [ask, setAsk] = useState(false); const live = useRef(true);
  const load = useCallback(() => { const who = scope(); call<HushRoom>('GET', `/conv/${e(c.id)}/shop`).then(r => { if (live.current && same(who)) setD(r); }, () => { if (live.current && same(who)) setD(null); }); }, [c.id]);
  useEffect(() => { live.current = true; return () => { live.current = false; }; }, []);
  useFocusEffect(useCallback(() => { load(); }, [load, inCart]));
  useEffect(() => { const off = onEvent('message.new', ev => { if (ev?.convId === c.id) load(); }); return () => { off(); }; }, [c.id, load]);
  const cart = x.side === 'buyer' ? d?.cart : null, o = d?.order;
  return <View style={{ gap: S.xs, paddingHorizontal: S.md, paddingVertical: S.xs }}>
    {cart ? <Btn title={`${(cart.count === 1 ? $t(K + 'item', '1 item') : $t(K + 'items', '{n} items').replace('{n}', String(cart.count)))} · ${inr(cart.total)} · ${$t(K + 'order_now', 'Order now')}`} onPress={() => nav.navigate(payPage(cart.others ? 2 : 1))} /> : null}
    <ScrollView horizontal showsHorizontalScrollIndicator={false} keyboardShouldPersistTaps="handled" contentContainerStyle={{ gap: S.sm }}>
      {x.side === 'store' ? <Chip icon="shop" label={$t(K + 'send_products', 'Send products')} onPress={() => setShelf(true)} /> : <><Chip icon="shop" label={$t(K + 'shop_now', 'Shop now')} onPress={() => setShelf(true)} />
        {o ? <Chip label={$t(K + 'my_order', 'My order')} onPress={() => goTo(nav, 'ShopOrder', { id: o.order })} /> : null}<Chip label={$t(K + 'help', 'Help')} onPress={() => setAsk(true)} /></>}</ScrollView>
    {shelf ? <ShelfPanel cid={c.id} side={x.side} name={x.name} show={show} onClose={() => setShelf(false)} onPick={id => { setShelf(false); setPick(id); }} /> : null}
    {pick ? <ProductPanel id={pick} onClose={() => setPick(null)} /> : null}{ask ? <AskPanel part={o?.part} onClose={() => setAsk(false)} /> : null}</View>;
}
export { isShopCard };
