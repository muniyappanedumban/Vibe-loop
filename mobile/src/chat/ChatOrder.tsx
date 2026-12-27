// Chat orders (server: backend/app/shop_chat_order.py; switches shopChatCart, shopChatCard, shopChatMenu, shopChatRaji, all OFF, each under shopInHush).
// Ordering from a store without leaving its own Hush chat: a sheet over the chat for one product, the store's cart bar in that chat, the live order card,
// RAJI help that only the buyer sees, and the store's menu on hello (set from the owner's own chat bar). The cart, the pay page and the order are the
// Shop's own; nothing is a second shop. Every colour is a chat token (CC), so light, dark and glass follow the person's look and the admin's rules.
import React, { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Image, Pressable, ScrollView, Text, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { create } from 'zustand';
import { MoModal } from '../lib/motion';
import { onLeave } from '../lib/accountScope';
import { CBtn, CChip, CInput, ct } from './ui';
import { CC } from './theme';
import { S } from '../theme/tokens';
import { Icon } from '../components/Icon';
import { call } from '../lib/api';
import { t as $t } from '../lib/config';
import { mediaUri } from '../lib/mediaUri';
import { rupeesOf } from '../lib/bizShopRules';
import { plural } from '../lib/plural';
import { inkOn } from '../lib/contrast';
import { clockTime } from '../lib/locale';
import { shop, useShop } from '../shop/api';
import type { ProductFull } from '../shop/types';
import type { ShopCard } from './ShopCards';

const K = 'app.chat.ChatOrder.';
export type StoreChip = { id: 'shop' | 'order' | 'help'; label: string; orderId?: string; partId?: string | null };
/** A store as its buyer's 1:1 chat sees it (biz_shop.in_chat → shop.store): which chat-order parts are on there for this buyer. */
export type StoreInChat = { id: string; name: string; chips: StoreChip[]; cart?: boolean; card?: boolean; raji?: boolean };
/** The store of each open chat, put here by the chat bar so a card inside a message knows what is on. */
export const useChatStore = create<Record<string, StoreInChat | undefined>>(() => ({}));
onLeave(() => useChatStore.setState({}, true));      // another account on this phone sees none of these
/** The buyer goes from a store's chat into its Shop: the order placed there names this chat (Buy sends it; the server checks the store and the chat). */
export const fromChat = (conv: string, store: string) => useShop.setState({ chat: { conv, store } });
const failed = (e: any) => e?.message ?? $t(K + 'failed', 'That didn’t work. Try again.');
const OVER = ['delivered', 'refused', 'cancelled', 'came_back'];

/** The bottom sheet every chat-order part opens in: a dimmed chat above, the sheet in the person's own look. */
function Sheet({ open, onClose, title, sub, children }: { open: boolean; onClose: () => void; title: string; sub?: string; children: React.ReactNode }) {
  return <MoModal visible={open} transparent animationType="slide" onRequestClose={onClose}>
    <View style={{ flex: 1, justifyContent: 'flex-end' }}>
      <Pressable style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, backgroundColor: 'rgba(5,7,13,.45)' }} onPress={onClose} accessibilityRole="button" accessibilityLabel={$t('app.chat.Upi.close', 'Close')} />
      <View style={{ backgroundColor: CC.bg, borderTopLeftRadius: 26, borderTopRightRadius: 26, paddingHorizontal: S.lg, paddingBottom: S.lg, paddingTop: S.sm, maxHeight: '88%' }}>
        <View style={{ alignSelf: 'center', width: 44, height: 5, borderRadius: 3, backgroundColor: CC.line, marginBottom: S.md }} />
        <View style={{ flexDirection: 'row', alignItems: 'flex-start', gap: S.sm, marginBottom: S.sm }}>
          <View style={{ flex: 1 }}><Text style={ct.h3} accessibilityRole="header">{title}</Text>{sub ? <Text style={ct.small}>{sub}</Text> : null}</View>
          <Pressable onPress={onClose} accessibilityRole="button" accessibilityLabel={$t('app.chat.Upi.close', 'Close')} hitSlop={8} style={{ width: 40, height: 40, borderRadius: 20, alignItems: 'center', justifyContent: 'center', backgroundColor: CC.surface }}><Icon name="close" size={18} color={CC.ink} /></Pressable>
        </View>
        <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={{ gap: S.md, paddingBottom: S.sm }}>{children}</ScrollView>
      </View>
    </View>
  </MoModal>;
}

/** One product, ordered inside the chat: its picture, size, how many and the price; Add to cart, or Order now into the Shop's own pay page. */
export function OrderSheet({ card, store, convId, onClose, show }: { card: ShopCard | null; store: StoreInChat; convId: string; onClose: () => void; show: (m: string, k?: 'err') => void }) {
  const nav = useNavigation<any>(); const [p, setP] = useState<ProductFull | null>(null); const [vid, setVid] = useState<string | null>(null); const [n, setN] = useState(1); const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  useEffect(() => { if (!card) return; let live = true; setP(null); setN(1); setVid(null); setErr('');
    shop.product(card.id).then(x => { if (live) { setP(x); setVid(x.variants.find(v => v.stock !== 0)?.id ?? null); } }).catch(e => { if (live) setErr(failed(e)); }); return () => { live = false; }; }, [card]);
  const v = p?.variants.find(x => x.id === vid) ?? null; const price = v ? v.price : p?.price ?? card?.price ?? null; const was = v ? v.was : p?.was ?? card?.was ?? null;
  const stock = v ? v.stock : card?.stock ?? null; const most = Math.max(0, Math.min(20, stock ?? 20)); const out = most === 0 || (!!card && !card.storeOpen);
  const add = async (pay: boolean) => {
    if (!p || busy || out) return; setBusy(true);
    try {
      const c = await shop.cart(); const had = c.parts.flatMap(x => x.lines).find(l => l.productId === p.id && (l.variantId ?? null) === (v?.id ?? null))?.qty ?? 0;      // the cart line keeps its own count: add to it
      const now = await shop.line(p.id, v?.id ?? null, had + n); useShop.setState({ cart: now.count }); fromChat(convId, store.id); onClose();
      if (pay) nav.navigate('ShopCart'); else show($t(K + 'added', 'Added to your cart'));
    } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); }
  };
  const pic = p?.pictures?.[0] ?? card?.picture ?? null; const [noPic, setNoPic] = useState(false); useEffect(() => setNoPic(false), [pic]);
  return <Sheet open={!!card} onClose={onClose} title={card?.name ?? ''} sub={$t(K + 'from', 'From {store}').replace('{store}', store.name)}>
    {pic && !noPic ? <Image source={{ uri: mediaUri(pic) ?? pic }} onError={() => setNoPic(true)} style={{ width: '100%', height: 200, borderRadius: 18, backgroundColor: CC.line }} accessible={false} />
      : <View style={{ height: 120, borderRadius: 18, backgroundColor: CC.tealSoft, alignItems: 'center', justifyContent: 'center' }}><Text style={{ fontSize: 44, fontWeight: '800', color: CC.teal }}>{(card?.name.trim()[0] ?? '•').toUpperCase()}</Text></View>}
    <View style={{ flexDirection: 'row', alignItems: 'baseline', gap: S.sm }}>
      <Text style={{ fontSize: 24, fontWeight: '800', color: CC.ink, flexShrink: 1 }}>{price !== null ? rupeesOf(price) : $t('app.chat.ShopCards.ask', 'Ask for the price')}</Text>
      {was && price && was > price ? <Text style={{ color: CC.inkSoft, textDecorationLine: 'line-through' }}>{rupeesOf(was)}</Text> : null}
      <View style={{ flex: 1 }} />
      <Text style={{ color: out ? CC.coral : CC.inkSoft, fontWeight: '700', flexShrink: 1, textAlign: 'right' }}>{out ? (card && !card.storeOpen ? $t('app.chat.ShopCards.closed', 'Store closed now') : $t('app.chat.ShopCards.sold_out', 'Sold out')) : stock !== null && stock <= 5 ? $t(K + 'few', 'Only {n} left').replace('{n}', String(stock)) : card?.reach ?? ''}</Text>
    </View>
    {err ? <Text style={[ct.small, { color: CC.coral }]}>{err}</Text> : !p ? <ActivityIndicator color={CC.aqua} accessibilityLabel={$t('app.chat.BizChatTools.loading', 'Loading…')} /> : null}
    {p && p.variants.length > 1 ? <View style={{ gap: S.xs }}><Text style={{ fontWeight: '700', color: CC.ink }}>{$t(K + 'size', 'Size or kind')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>{p.variants.map(x => <CChip key={x.id} active={x.id === vid} label={`${x.name}${x.price !== null ? ` · ${rupeesOf(x.price)}` : ''}${x.stock === 0 ? ` · ${$t('app.chat.ShopCards.sold_out', 'Sold out')}` : ''}`} onPress={() => { if (x.stock !== 0) { setVid(x.id); setN(1); } }} />)}</View></View> : null}
    {p ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md }}>
      <Text style={{ fontWeight: '700', color: CC.ink, flex: 1 }}>{$t(K + 'how_many', 'How many')}</Text>
      <Pressable disabled={n <= 1} onPress={() => setN(x => Math.max(1, x - 1))} accessibilityRole="button" accessibilityLabel={$t(K + 'less', 'One less')} style={{ width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center', backgroundColor: CC.surface, borderWidth: 1, borderColor: CC.line, opacity: n <= 1 ? 0.45 : 1 }}><Text style={{ fontSize: 22, fontWeight: '800', color: CC.ink }}>−</Text></Pressable>
      <Text style={{ minWidth: 28, textAlign: 'center', fontSize: 18, fontWeight: '800', color: CC.ink }} accessibilityLabel={$t(K + 'count', '{n} chosen').replace('{n}', String(n))}>{n}</Text>
      <Pressable disabled={n >= most} onPress={() => setN(x => Math.min(most, x + 1))} accessibilityRole="button" accessibilityLabel={$t(K + 'more', 'One more')} style={{ width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center', backgroundColor: CC.surface, borderWidth: 1, borderColor: CC.line, opacity: n >= most ? 0.45 : 1 }}><Text style={{ fontSize: 22, fontWeight: '800', color: CC.ink }}>+</Text></Pressable>
    </View> : null}
    <View style={{ flexDirection: 'row', gap: S.sm }}>
      <View style={{ flex: 1 }}><CBtn kind="ghost" icon="plus" title={$t(K + 'add', 'Add to cart')} disabled={!p || busy || out} onPress={() => add(false)} /></View>
      <View style={{ flex: 1 }}><CBtn title={price !== null && !out ? $t(K + 'order_now_price', 'Order · {p}').replace('{p}', rupeesOf(price * n) ?? '') : $t(K + 'order_now', 'Order now')} disabled={!p || busy || out} onPress={() => add(true)} /></View>
    </View>
    {card ? <Pressable onPress={() => { onClose(); fromChat(convId, store.id); nav.navigate('ShopProduct', { id: card.id }); }} accessibilityRole="link" style={{ minHeight: 44, justifyContent: 'center', alignItems: 'center' }}><Text style={{ color: CC.aqua, fontWeight: '700' }}>{$t(K + 'details', 'See all details')}</Text></Pressable> : null}
  </Sheet>;
}

/** This store's part of the buyer's cart, as a bar in the store's chat; it opens the Shop's own cart and pay page. */
export function CartBar({ convId, store }: { convId: string; store: StoreInChat }) {
  const nav = useNavigation<any>(); const count = useShop(s => s.cart); const [mine, setMine] = useState<{ n: number; total: number } | null>(null);
  useEffect(() => { let live = true; shop.cart().then(c => { if (!live) return; const part = c.parts.find(x => x.store.id === store.id);
    const n = part ? part.lines.reduce((a, l) => a + l.qty, 0) : 0; setMine(n && part ? { n, total: part.lines.reduce((a, l) => a + l.price * l.qty, 0) } : null); }).catch(() => {}); return () => { live = false; }; }, [count, store.id]);
  if (!mine) return null;
  const items = plural(mine.n, $t(K + 'item', '{n} item'), $t(K + 'items', '{n} items')).replace('{n}', String(mine.n));
  return <Pressable onPress={() => { fromChat(convId, store.id); nav.navigate('ShopCart'); }} accessibilityRole="button" accessibilityLabel={`${items}, ${rupeesOf(mine.total) ?? ''}, ${$t(K + 'order_now', 'Order now')}`}
    style={({ pressed }) => ({ flexDirection: 'row', alignItems: 'center', gap: S.sm, marginBottom: S.xs, paddingHorizontal: S.md, minHeight: 50, borderRadius: 16, backgroundColor: CC.aqua, opacity: pressed ? 0.88 : 1 })}>
    <Icon name="shop" size={18} color={inkOn(CC.aqua)} />
    <Text style={{ color: inkOn(CC.aqua), fontWeight: '800', flex: 1 }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.8}>{`${items} · ${rupeesOf(mine.total) ?? ''}`}</Text>
    <Text style={{ color: inkOn(CC.aqua), fontWeight: '800' }}>{`${$t(K + 'order_now', 'Order now')} ›`}</Text>
  </Pressable>;
}

type Step = { key: string; name: string; done: boolean; at: number | null; now?: boolean; end?: boolean };
type OrderView = { id: string; number: string; part: string; store: { id: string; name: string }; state: string; total: number | null; items: { name: string; variant: string | null; qty: number; price: number; picture: string | null }[]; more: number; steps: Step[]; buyer: boolean };
const hm = (at: number | null) => (at ? clockTime(at) : '');      // India time, as every time in the app (lib/locale)
const STEP_WORDS: Record<string, [string, string]> = { placed: ['placed', 'Placed'], accepted: ['accepted', 'Store said yes'], packed: ['packed', 'Packed'], picked_up: ['picked_up', 'On the way'], delivered: ['delivered', 'Delivered'], refused: ['refused', 'Store can’t take it'], cancelled: ['cancelled', 'Cancelled'], came_back: ['came_back', 'Back at the store'] };

/** The live order card: an order placed from this chat, step by step, for its buyer and its store. It looks again every 20 s until the order is over. */
export function ShopOrderCard({ cid, oid, text, show }: { cid: string; oid: string; text: string; show: (m: string, k?: 'err') => void }) {
  const nav = useNavigation<any>(); const [d, setD] = useState<OrderView | null>(null); const [gone, setGone] = useState(false); const [help, setHelp] = useState(false);
  const store = useChatStore(s => s[cid]);
  const load = useCallback(() => call<OrderView>('GET', `/conv/${encodeURIComponent(cid)}/shop/orders/${encodeURIComponent(oid)}`).then(setD).catch(() => setGone(true)), [cid, oid]);
  useEffect(() => { load(); }, [load]);
  useEffect(() => { if (!d || OVER.includes(d.state)) return; const t = setInterval(load, 20_000); return () => clearInterval(t); }, [d, load]);
  if (gone) return <Text style={{ color: CC.ink }}>{text}</Text>;      // the card is switched off since: the line as it was written
  if (!d) return <View style={{ minWidth: 240, minHeight: 80, justifyContent: 'center' }}><ActivityIndicator color={CC.aqua} accessibilityLabel={$t('app.chat.BizChatTools.loading', 'Loading…')} /></View>;
  const over = d.state === 'refused' || d.state === 'cancelled' || d.state === 'came_back';
  return <View style={{ minWidth: 248, maxWidth: 300, borderRadius: 18, backgroundColor: CC.surface, borderWidth: 1, borderColor: CC.line, padding: S.md, gap: S.sm }}>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}>
      <View style={{ width: 38, height: 38, borderRadius: 12, alignItems: 'center', justifyContent: 'center', backgroundColor: over ? CC.coralSoft : CC.aquaSoft }}><Icon name="shop" size={18} color={over ? CC.coral : CC.aqua} /></View>
      <View style={{ flex: 1 }}><Text style={{ fontWeight: '800', color: CC.ink }} numberOfLines={2}>{$t(K + 'order_n', 'Order {n}').replace('{n}', d.number)}</Text><Text style={ct.small} numberOfLines={2}>{d.store.name}</Text></View>
      {d.total !== null ? <Text style={{ fontWeight: '800', color: CC.ink }}>{rupeesOf(d.total)}</Text> : null}
    </View>
    <View style={{ gap: 2 }}>{d.items.slice(0, 3).map((x, i) => <Text key={i} style={{ color: CC.ink }} numberOfLines={2}>{`${x.qty} × ${x.name}${x.variant ? ` · ${x.variant}` : ''}`}</Text>)}
      {d.items.length > 3 || d.more ? <Text style={ct.small}>{$t(K + 'and_more', 'and {n} more').replace('{n}', String(d.items.length - 3 + d.more))}</Text> : null}</View>
    <View style={{ gap: 0, marginTop: 2 }} accessible accessibilityLabel={d.steps.filter(s => s.done).map(s => $t(K + 'st_' + (STEP_WORDS[s.key]?.[0] ?? s.key), STEP_WORDS[s.key]?.[1] ?? s.name)).join(', ')}>
      {d.steps.map((s, i) => { const last = i === d.steps.length - 1; const tint = s.end ? CC.coral : s.done ? CC.aqua : CC.line;
        return <View key={s.key} style={{ flexDirection: 'row', gap: S.sm, minHeight: 26 }}>
          <View style={{ alignItems: 'center', width: 16 }}><View style={{ width: s.now || s.end ? 14 : 10, height: s.now || s.end ? 14 : 10, borderRadius: 7, backgroundColor: s.done ? tint : 'transparent', borderWidth: 2, borderColor: tint, marginTop: 3 }} />
            {!last ? <View style={{ flex: 1, width: 2, backgroundColor: d.steps[i + 1]?.done ? CC.aqua : CC.line, marginVertical: 2 }} /> : null}</View>
          <Text style={{ flex: 1, color: s.done ? CC.ink : CC.inkSoft, fontWeight: s.now || s.end ? '800' : '500' }}>{$t(K + 'st_' + (STEP_WORDS[s.key]?.[0] ?? s.key), STEP_WORDS[s.key]?.[1] ?? s.name)}</Text>
          <Text style={ct.small}>{hm(s.at)}</Text></View>; })}
    </View>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>
      <CChip active label={d.buyer ? $t(K + 'track', 'Track order') : $t(K + 'open_order', 'Open order')} onPress={() => (d.buyer ? nav.navigate('ShopOrder', { id: d.id }) : nav.navigate('ShopStoreOrder', { id: d.store.id, part: d.part }))} />
      {d.buyer && store?.raji ? <CChip label={$t(K + 'help', 'Help')} onPress={() => setHelp(true)} /> : null}
    </View>
    {d.buyer && store?.raji ? <RajiSheet open={help} onClose={() => setHelp(false)} store={store} partId={d.part} show={show} /> : null}
  </View>;
}

type Answer = { say: string; chips: string[]; person: boolean };
/** RAJI help inside the store's chat, in a sheet only the buyer sees: the Shop's own help (/shop/help/ask) with this order's part. Never posted in the chat. */
export function RajiSheet({ open, onClose, store, partId, show, toStore }: { open: boolean; onClose: () => void; store: StoreInChat; partId?: string | null; show: (m: string, k?: 'err') => void; /** puts words in the chat box for the store (the person sends them) */ toStore?: (text: string) => void }) {
  const nav = useNavigation<any>(); const [q, setQ] = useState(''); const [a, setA] = useState<Answer | null>(null); const [busy, setBusy] = useState(false); const [asked, setAsked] = useState('');
  const ask = (text: string) => { const w = text.trim(); if (w.length < 2 || busy) return; setBusy(true); setAsked(w);
    call<Answer>('POST', '/shop/help/ask', { text: w, side: 'buyer', storeId: store.id, ...(partId ? { partId } : {}) }).then(r => { setA(r); setQ(''); }).catch(e => show(failed(e), 'err')).finally(() => setBusy(false)); };
  const starters = partId ? [$t(K + 'q_where', 'Where is my order?'), $t(K + 'q_when', 'When will it come?'), $t(K + 'q_address', 'Can I change the address?'), $t(K + 'q_cancel', 'I want to cancel')]
    : [$t(K + 'q_stock', 'Is this in stock?'), $t(K + 'q_delivery', 'Do you deliver to me?'), $t(K + 'q_pay', 'How can I pay?'), $t(K + 'q_return', 'Can I return it?')];
  return <Sheet open={open} onClose={() => { setA(null); setAsked(''); onClose(); }} title={$t(K + 'raji_title', 'Ask RAJI')} sub={$t(K + 'raji_sub', 'Only you see this. Money, safety and complaints go to a person.')}>
    {!a ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>{starters.map(s => <CChip key={s} label={s} onPress={() => ask(s)} />)}</View> : null}
    {asked ? <View style={{ alignSelf: 'flex-end', maxWidth: '85%', backgroundColor: CC.aqua, borderRadius: 16, borderBottomRightRadius: 4, paddingHorizontal: S.md, paddingVertical: S.sm }}><Text style={{ color: inkOn(CC.aqua) }}>{asked}</Text></View> : null}
    {busy ? <ActivityIndicator color={CC.aqua} accessibilityLabel={$t('app.chat.BizChatTools.loading', 'Loading…')} /> : null}
    {a ? <View style={{ alignSelf: 'flex-start', maxWidth: '92%', backgroundColor: CC.surface, borderWidth: 1, borderColor: CC.line, borderRadius: 16, borderBottomLeftRadius: 4, padding: S.md, gap: S.xs }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}><Icon name="spark" size={14} color={CC.aqua} /><Text style={{ fontWeight: '800', color: CC.ink }}>RAJI</Text></View>
      <Text style={{ color: CC.ink }}>{a.say}</Text></View> : null}
    {a?.chips?.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>{a.chips.slice(0, 4).map(s => <CChip key={s} label={s} onPress={() => ask(s)} />)}</View> : null}
    <CInput label={$t(K + 'raji_ask', 'Ask about this order, a product or delivery')} value={q} onChangeText={setQ} maxLength={300} onSubmitEditing={() => ask(q)} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
      <CBtn small icon="spark" title={$t(K + 'raji_send', 'Ask')} disabled={busy || q.trim().length < 2} onPress={() => ask(q)} />
      {toStore && asked ? <CBtn small kind="ghost" title={$t(K + 'to_store', 'Ask the store instead')} onPress={() => { toStore(asked); setA(null); setAsked(''); onClose(); }} /> : null}
      {a?.person ? <CBtn small kind="ghost" title={$t(K + 'person', 'Talk to a person')} onPress={() => { onClose(); nav.navigate('ShopHelp'); }} /> : null}
    </View>
  </Sheet>;
}

type Menu = { on: boolean; greeting: string; products: string[]; shown: string; cards: ShopCard[] };
type Mine = { id: string; name: string; price: number | null; state: string };
/** The store's menu on hello, set by its owner from the chat bar: on or off, the greeting, and up to 10 products (none chosen = best sellers). */
export function StoreMenuSheet({ sid, open, onClose, show }: { sid: string; open: boolean; onClose: () => void; show: (m: string, k?: 'err') => void }) {
  const [m, setM] = useState<Menu | null>(null); const [g, setG] = useState(''); const [pick, setPick] = useState<string[]>([]); const [list, setList] = useState<Mine[]>([]); const [busy, setBusy] = useState(false); const [no, setNo] = useState(false);
  useEffect(() => { if (!open) return; let live = true; setNo(false);
    call<Menu>('GET', `/shop/stores/${encodeURIComponent(sid)}/chat-menu`).then(x => { if (live) { setM(x); setG(x.greeting); setPick(x.products); } }).catch(() => { if (live) setNo(true); });
    call<{ items: Mine[] }>('GET', `/shop/stores/${encodeURIComponent(sid)}/products?limit=50`).then(r => { if (live) setList(r.items.filter(x => x.state === 'live')); }).catch(() => {}); return () => { live = false; }; }, [open, sid]);
  const save = (on: boolean) => { if (busy) return; setBusy(true);
    call<Menu>('PUT', `/shop/stores/${encodeURIComponent(sid)}/chat-menu`, { on, greeting: g, products: pick }).then(x => { setM(x); show($t('app.chat.BizChatTools.saved', 'Saved')); }).catch(e => show(failed(e), 'err')).finally(() => setBusy(false)); };
  return <Sheet open={open} onClose={onClose} title={$t(K + 'menu_title', 'Menu on hello')} sub={$t(K + 'menu_sub', 'When a buyer writes to your store, your greeting and products arrive in the chat. Once a day for each buyer.')}>
    {no ? <Text style={ct.small}>{$t(K + 'menu_off', 'This isn’t switched on for your store yet.')}</Text> : !m ? <ActivityIndicator color={CC.aqua} accessibilityLabel={$t('app.chat.BizChatTools.loading', 'Loading…')} /> : <>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, padding: S.md, borderRadius: 16, backgroundColor: m.on ? CC.aquaSoft : CC.surface, borderWidth: 1, borderColor: CC.line }}>
        <Text style={{ flex: 1, fontWeight: '800', color: CC.ink }}>{m.on ? $t(K + 'menu_is_on', 'Menu on hello is on') : $t(K + 'menu_is_off', 'Menu on hello is off')}</Text>
        <CBtn small kind={m.on ? 'ghost' : 'aqua'} title={m.on ? $t(K + 'turn_off', 'Turn off') : $t(K + 'turn_on', 'Turn on')} disabled={busy} onPress={() => save(!m.on)} />
      </View>
      <CInput label={$t(K + 'greeting', 'Your greeting')} placeholder={m.shown} value={g} onChangeText={setG} maxLength={300} multiline />
      <Text style={{ fontWeight: '700', color: CC.ink }}>{$t(K + 'menu_products', 'Products in the menu')}</Text>
      <Text style={ct.small}>{pick.length ? $t(K + 'menu_n', '{n} chosen, in this order').replace('{n}', String(pick.length)) : $t(K + 'menu_best', 'None chosen: your best sellers that are on sale.')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>{list.map(x => <CChip key={x.id} active={pick.includes(x.id)} label={`${x.name}${x.price ? ` · ${rupeesOf(x.price)}` : ''}`} onPress={() => setPick(p => (p.includes(x.id) ? p.filter(y => y !== x.id) : p.length >= 10 ? p : [...p, x.id]))} />)}</View>
      <CBtn title={$t('app.chat.BizChatTools.save', 'Save')} disabled={busy || (g === m.greeting && pick.join() === m.products.join())} onPress={() => save(m.on)} />
    </>}
  </Sheet>;
}
