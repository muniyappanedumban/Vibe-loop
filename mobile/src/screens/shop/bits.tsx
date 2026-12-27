import { Header as PlainHeader } from '../../components/UI';
import { linkInk } from '../../lib/linkInk';
import { readOn } from '../../lib/contrast';
import { WarmHeader } from '../../components/WarmLook';
import { ShopBar } from './ShopBar';
// The shop, the buyer's side: the pieces its pages share. Skyline in light, dark and glass; wide screens show more products in a row.
import { vfs, vsp } from '../../theme/tokens';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Image, Pressable, Text, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { C, S, T } from '../../theme/tokens';
import { Card, Chip, LoadState, Row, Screen } from '../../components/UI';
import { Icon, type IconName } from '../../components/Icon';
import { online, useSession } from '../../lib/api';
import { inr } from '../../lib/locale';
import { picture } from '../../lib/picture';
import { twoLines } from '../../lib/tall';
import { t as $t, useSwitch } from '../../lib/config';
import { mediaUri } from '../../lib/mediaUri';
import { columns, isVideo, kmText, notNow, percentOff, starsText } from '../../shop/rules';
import { useSkyline } from '../../theme/skylineHooks';
import { PlusButton, useWarm } from '../../components/WarmLook';
import { loadMine, shop, useShop, usePart } from '../../shop/api';
import type { Cart, Cost, Product } from '../../shop/types';

/** The quiet fill of round buttons and tiles: Skyline's own in light, dark and glass. */
export const useSoft = (): string => useSkyline('glow')?.c.surface2 ?? C.violetSoft;
export const failed = (e: any): string => e?.message ?? $t('app.shop.failed', 'That didn’t work. Try again.');
export const wrap = { flexDirection: 'row' as const, flexWrap: 'wrap' as const, gap: S.sm };
export const gap = { marginTop: S.md };
export const bold = () => ({ color: C.ink, fontWeight: '700' as const, fontSize: vfs(15) });
export const head = () => ({ color: C.ink, fontWeight: '700' as const, fontSize: vfs(16), marginTop: S.lg, marginBottom: S.sm });
export const rupees = (p: number | null): string => (p === null ? $t('app.shop.ask_price', 'Ask the shop for the price') : inr(p));

/** Loads when the page opens and each time the person comes back to it. An old answer never replaces a newer one. */
export function useLoad<A>(get: () => Promise<A>, deps: unknown[]) {
  const [d, setD] = useState<A | null>(null); const [err, setErr] = useState<string | null>(null); const n = useRef(0);
  const run = useRef(get); run.current = get;
  const load = useCallback(async () => { const me = ++n.current; setErr(null); try { const r = await run.current(); if (me === n.current) setD(r); } catch (e) { if (me === n.current) setErr(failed(e)); } }, []);
  const put = useCallback((r: A) => { n.current++; setD(r); setErr(null); }, []);
  useFocusEffect(useCallback(() => { load(); return () => { n.current++; }; }, [load, ...deps]));   // eslint-disable-line react-hooks/exhaustive-deps
  return { d, err, load, put, state: !d ? <LoadState loading={!err} err={err} offline={!!err && !online()} onRetry={load} /> : null };
}

/** The page every shop screen sits on: nothing of it is drawn while the shop is off. */
export function ShopPage({ children, wide, kept, onRefresh, onEndReached, toast, bar }: { children: React.ReactNode; wide?: boolean; /** stays open while the shop is off: orders already placed go on to their end */ kept?: boolean; onRefresh?: () => Promise<any>; onEndReached?: () => void; toast?: React.ReactNode; /** the Shop's own icon bar at the bottom (top-level shop pages) */ bar?: boolean }) {
  const on = useSwitch('shop'); const mine = useShop(s => s.mine);
  useEffect(() => { if (on && !mine) loadMine(); }, [on, mine]);
  if (!on && !kept) return <Screen><LoadState empty={$t('app.shop.off', 'The shop isn’t open yet.')} /></Screen>;
  return <View style={{ flex: 1 }}><Screen style={wide ? { maxWidth: 1120 } : undefined} onRefresh={onRefresh} onEndReached={onEndReached}>{children}{bar ? <View style={{ height: 84 }} /> : null}</Screen>{bar ? <ShopBar /> : null}{toast}</View>;
}

const ICONS: Record<string, IconName> = { food: 'flame', quick: 'bolt', fashion: 'user', clothes: 'user', phones: 'bell', electronics: 'bolt', home: 'home', creators: 'star', gifts: 'gift', books: 'book', music: 'music', all: 'library', beauty: 'spark', print: 'copy', tools: 'gear' };
export const iconOf = (k?: string | null): IconName => ICONS[k ?? ''] ?? 'shop';

/** A product's picture; without one, a quiet tile with the kind's mark. */
export function Pic({ uri, kind, size, ratio = 1, name }: { uri: string | null; kind?: string | null; size?: number; ratio?: number; name?: string }) {
  const soft = useSoft(); const [bad, setBad] = useState<string | null>(null); if (bad && bad === uri) uri = null;   // a picture that fails to load shows the kind's mark
  const box = { width: size ?? ('100%' as const), aspectRatio: ratio, borderRadius: size && size < 80 ? 12 : 18, backgroundColor: soft, alignItems: 'center' as const, justifyContent: 'center' as const, overflow: 'hidden' as const };
  return <View style={box}>{uri && !isVideo(uri) ? <Image source={{ uri: picture(mediaUri(uri) ?? uri, size ?? 400) }} resizeMode="cover" style={{ width: '100%', height: '100%' }} accessible={!!name} accessibilityLabel={name} onError={() => setBad(uri)} /> : <Icon name={isVideo(uri) ? 'play' : iconOf(kind)} size={size && size < 80 ? 22 : 36} color={C.violet} />}</View>;
}

export function Price({ price, was, big }: { price: number | null; was: number | null; big?: boolean }) {
  const off = percentOff(price, was);
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', alignItems: 'baseline', gap: 6 }}>
    <Text style={{ color: C.ink, fontWeight: '800', fontSize: big ? 26 : 15 }}>{rupees(price)}</Text>
    {off !== null ? <><Text style={[T.small, { textDecorationLine: 'line-through' }]}>{inr(was)}</Text><Text style={{ color: linkInk(), fontWeight: '700', fontSize: big ? 15 : 12 }}>{$t('app.shop.off_percent', '{n}% off').replace('{n}', String(off))}</Text></> : null}</View>;
}

/** Where it comes from and how: plain labels, so the buyer knows before opening it. */
export const wayText = (p: Pick<Product, 'way' | 'reach'>): string => (p.way === 'online' ? $t('app.shop.way_online', 'Opens their page') : p.reach ?? (p.way === 'quick' ? $t('app.shop.way_quick', 'Quick') : $t('app.shop.way_standard', 'By delivery')));

export function ProductCard({ p, width, navigation }: { p: Product; width: number; navigation: any }) {
  const cmp = usePart('compare'); const picked = useShop(s => s.compare.includes(p.id)); const warm = useWarm(); const [busy, setBusy] = useState(false);
  const plus = async () => { if (p.way === 'online' || notNow(p, $t)) return navigation.push('ShopProduct', { id: p.id, door: 'shop' }); setBusy(true); try { const c = await shop.cart(); const had = c.parts.flatMap(x => x.lines).find(l => l.productId === p.id && !l.variantId)?.qty ?? 0; await putLine(p.id, null, had + 1); } catch { navigation.push('ShopProduct', { id: p.id, door: 'shop' }); } finally { setBusy(false); } };
  return <Card style={{ width, padding: vsp(10), gap: 4, borderColor: cmp && picked ? C.violet : C.line }} onPress={() => navigation.push('ShopProduct', { id: p.id, door: 'shop' })}>
    <View><Pic uri={p.picture} kind={p.kind} />{warm ? <PlusButton busy={busy} onPress={plus} label={$t('app.warm.add', 'Add {n} to the cart').replace('{n}', p.name)} /> : null}</View>
    <Text numberOfLines={2} style={[bold(), { fontSize: vfs(14), marginTop: 4 }, twoLines(vfs(14))]}>{p.name}</Text>
    <Price price={p.price} was={p.was} />
    <Text numberOfLines={2} style={T.small}>{[p.store.name, p.km === null ? '' : kmText(p.km)].filter(Boolean).join(', ')}</Text>
    <Text numberOfLines={1} style={{ color: notNow(p, $t) ? C.inkSoft : C.violet, fontWeight: '700', fontSize: vfs(12) }}>{notNow(p, $t) ?? wayText(p)}</Text>
    {p.reviews > 0 ? <Text style={T.small}>{starsText(p.stars, p.reviews, $t)}</Text> : null}
  </Card>;
}

/** Products next to each other: two on a phone, up to five on a wide screen. */
export function Products({ items, navigation, row }: { items: Product[]; navigation: any; row?: number }) {
  const [w, setW] = useState(0); const n = columns(w); const one = Math.floor((w - S.sm * (n - 1)) / n);
  return <View onLayout={e => setW(Math.floor(e.nativeEvent.layout.width))} style={wrap}>{w ? items.slice(0, row ? Math.max(row * n, n) : undefined).map(p => <ProductCard key={p.id} p={p} width={one} navigation={navigation} />) : null}</View>;
}

/** Every charge on its own line; nothing is hidden in the total. */
/** split: the same sum before GST and the GST in it, opened with one press. The price to pay never changes with it. */
export function Costs({ costs, total, gst, name, split }: { costs: Cost[]; total: number; gst?: boolean; name?: string; split?: { before: number; tax: number } | null }) {
  const [open, setOpen] = useState(false); const small = (a: string, n: number) => <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.md }}><Text style={T.small}>{a}</Text><Text style={T.small}>{inr(n)}</Text></View>;
  return <Card style={{ gap: 8 }}>
    {costs.map((c, i) => <View key={`${c.key}${i}`} style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.md }}><Text style={{ color: C.ink, flex: 1 }}>{c.name}{c.stays ? <Text style={T.small}>{`\n${$t('app.shop.fee_stays', 'It doesn’t come back if you cancel.')}`}</Text> : null}</Text><Text style={{ color: C.ink, fontWeight: '600' }}>{c.amount < 0 ? `−${inr(-c.amount)}` : inr(c.amount)}</Text></View>)}
    <View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.md, borderTopWidth: 1, borderTopColor: C.line, paddingTop: vsp(8) }}><View style={{ flex: 1 }}><Text style={bold()}>{name ?? $t('app.shop.to_pay', 'To pay')}</Text>{gst ? <Text style={T.small}>{$t('app.shop.gst_in', 'GST included')}</Text> : null}</View><Text style={[bold(), { fontSize: vfs(18) }]}>{inr(total)}</Text></View>
    {split && split.tax > 0 && split.before + split.tax === total ? <><Chip label={open ? $t('app.shop.gst_hide', 'Hide the GST') : $t('app.shop.gst_show', 'Show the GST')} onPress={() => setOpen(x => !x)} />{open ? <>{small($t('app.shop.gst_before', 'Before GST'), split.before)}{small($t('app.shop.gst_word', 'GST'), split.tax)}</> : null}</> : null}
  </Card>;
}

/** Whose goods the number counts. */
let countOf: string | null = null;
/** The cart with its number, at the top right of the shop's pages. */
export function CartButton({ navigation }: { navigation: any }) {
  const n = useShop(s => s.cart); const soft = useSoft();
  const me = useSession(x => x.activeId); useEffect(() => { if (!me || countOf === me) return; countOf = me; useShop.setState({ cart: 0 }); shop.cart().then(c => { if (countOf === me) keepCart(c); }).catch(() => { countOf = null; }); }, [me]);      // opened from a link, or with another account: the number is read once
  return <Pressable onPress={() => navigation.navigate('ShopCart')} accessibilityRole="button" accessibilityLabel={$t('app.shop.cart_n', 'My cart, {n}').replace('{n}', String(n))} hitSlop={6}
    style={{ minWidth: 44, height: 44, paddingHorizontal: vsp(12), borderRadius: 22, flexDirection: 'row', gap: 6, alignItems: 'center', justifyContent: 'center', backgroundColor: soft }}><Text maxFontSizeMultiplier={1.3} style={{ color: readOn(C.violet, soft), fontWeight: '800' }}>{n > 0 ? $t('app.shop.cart_short_n', 'Cart {n}').replace('{n}', String(n)) : $t('app.shop.cart_short', 'Cart')}</Text></Pressable>;
}
export const keepCart = (c: Cart): Cart => { useShop.setState({ cart: c.count }); return c; };
export const putLine = (productId: string, variantId: string | null, qty: number, picks?: string[], cake?: { write: string; eggless: boolean; day?: string }) => shop.line(productId, variantId, qty, picks, cake).then(keepCart);
/** On the help page for somebody who ordered something: also the way in to My orders while the shop is off. */
export function AboutAnOrder({ navigation }: { navigation: any }) {
  const [has, setHas] = useState(false); useEffect(() => { let on = true; if (online()) shop.orders('all', '').then(r => { if (on) setHas(r.items.length > 0); }).catch(() => {}); return () => { on = false; }; }, []);
  return has ? <Card style={{ marginBottom: S.md, paddingVertical: vsp(4) }}><Row icon="archive" title={$t('app.shop.about_order', 'Is it about an order?')} sub={$t('app.shop.about_order_sub', 'Open My orders')} onPress={() => navigation.navigate('ShopOrders')} /></Card> : null;
}
/** A product with sizes can't go in without one: its page is opened to choose. */
export const needsSize = (e: any): boolean => e?.status === 400 && /size/i.test(String(e?.message ?? ''));
/** A shop's own page (vibeloop10). */
export const STORE = 'ShopStorePage';
/** Opens a shop's own page; undefined while that page isn't in the app, so the row isn't a button that does nothing. */
export const toStore = (navigation: any, id: string): (() => void) | undefined => (id && navigation.getState?.()?.routeNames?.includes(STORE) ? () => navigation.navigate(STORE, { id, door: 'shop' }) : undefined);
/** Opens the chat with the shop, about a product or an order. */
export const askShop = (navigation: any, store: string, about?: string) => shop.chat(store, about).then(r => navigation.navigate('ChatRoom', { id: r.convId }));

/** Every Shop page's top in the approved warm look (round C); a page with its own back step keeps the plain header. */
export function ShopHeader(p: React.ComponentProps<typeof PlainHeader>) {
  if ((p as any).onBack || typeof p.title !== 'string') return <PlainHeader {...p} />;
  return <WarmHeader kind="shop" label={$t('app.shop.bar_home', 'Shop')} title={p.title} sub={typeof p.sub === 'string' ? p.sub : undefined} right={(p as any).right} />;
}
