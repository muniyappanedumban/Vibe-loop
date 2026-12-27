// The shop: its front page, all kinds, search with filters, and shops near the person (features.shop, OFF).
import { ShopDoor } from '../../components/engines/live27/shop';
import { TourSpot } from '../../components/Tour';
import { vfs, vsp } from '../../theme/tokens';
import React, { useEffect, useRef, useState } from 'react';
import * as Location from 'expo-location';
import { Pressable, Text, View } from 'react-native';
import { C, S, T } from '../../theme/tokens';
import { Btn, Chip, Field, Header, LoadState, Row, ToggleRow, useToast } from '../../components/UI';
import { FieldRow } from '../../components/FieldRow';
import { Card } from '../../components/CompactCard';      // the compact look when lookCompact is on; the same card when off
import { Icon } from '../../components/Icon';
import { HubTiles, type Door } from '../../components/HubTiles';
import { PrintCard } from '../../engines/AreaLook';
import { PlacesMap } from '../../components/PlacesMap';
import { SpeakToSearch } from '../../components/SpeakToSearch';
import { askPlace } from '../../lib/placePerm';
import { num } from '../../lib/locale';
import { placeNow } from '../../lib/placeNow';
import { t as $t, useSwitch } from '../../lib/config';
import { ANY_FOOD, type FoodAsk, filtersOn, kmText, NOTHING, spanText, spots, type Find, type Sort } from '../../shop/rules';
import { shop, useShop, usePart } from '../../shop/api';
import type { Found, Home as ShopHomeData, Kind, LiveNow, Store } from '../../shop/types';
import { bold, CartButton, failed, gap, head, iconOf, Products, ShopPage, toStore, useLoad, useSoft, wrap } from './bits';
import { FoodChoices, useCuisines, vegs } from '../../shop/FoodFind';
import { ShopOpening } from '../../shop/ShopOpening';
import { BannerPlace, OpeningBanner, ShopBanners, useShopBanners } from '../../shop/Banners';
import { cut } from '../../shop/bannerRules';
import { WarmHeader, WarmTiles, useWarm } from '../../components/WarmLook';
import { HandyRow } from '../../handy/Row';
import { MakersCorner } from '../../shop/MoreParts';

function KindTile({ k, onPress }: { k: Pick<Kind, 'id' | 'name' | 'icon'>; onPress: () => void }) {
  const soft = useSoft();
  return <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={k.name} style={{ width: 76, alignItems: 'center', gap: 6, paddingVertical: vsp(4) }}>
    <View style={{ width: 56, height: 56, borderRadius: 18, backgroundColor: soft, alignItems: 'center', justifyContent: 'center' }}><Icon name={iconOf(k.icon)} size={24} color={C.violet} /></View>
    <Text numberOfLines={2} style={{ color: C.ink, fontSize: vfs(12), fontWeight: '600', textAlign: 'center' }}>{k.name}</Text></Pressable>;
}
function SearchBox({ value, onChange, onGo }: { value: string; onChange: (t: string) => void; onGo: () => void }) {
  return <FieldRow><View style={{ flex: 1 }}><Field placeholder={$t("app.screens.shop.Find.search_products_shops_food", "Search products, shops, food")} value={value} onChangeText={onChange} onSubmitEditing={onGo} returnKeyType="search" maxLength={80} /></View>
    <SpeakToSearch onWords={onChange} /></FieldRow>;
}

export function ShopHome({ navigation }: any) {
  const { d, load, state } = useLoad(() => shop.home(), []); const [q, setQ] = useState('');
  const mine = useShop(s => s.mine); const near = usePart('near'), offers = usePart('offers'), wishes = usePart('wishes'), points = usePart('rewards'), rajiPart = usePart('raji'), rajiOn = useSwitch('rji'), repeat = useSwitch('shopRepeat'), print = useSwitch('shopPrint'), book = useSwitch('shopBookings'), bids = useSwitch('shopBids'), brands = useSwitch('shopBrands'), parcel = useSwitch('shopParcels'); const raji = rajiPart && rajiOn;
  const cook = useSwitch('shopCookFor'); const gifts = useSwitch('shopGifts'); const finding = useSwitch('shopFoodFind') && near, collect = useSwitch('shopSelfPickup'); const quick = useSwitch('quickStore'); const picture = useSwitch('shopPicture');      // one full screen a day: the admin's own picture, or a store's banner, never both
  useEffect(() => { if (d) useShop.setState({ cart: d.counts.cart }); }, [d]);
  const go = () => navigation.navigate('ShopSearch', { q: q.trim() }); const simple = mine?.simple !== false; const warm = useWarm();
  const count = (n: number) => (n > 0 ? num(n) : undefined);
  const goodsFirst = useSwitch('shopGoodsFirst');      // 26 Dec: food, offers and products first, the person's own pages after them
  const loop = useSwitch('loopLook');      // LoopVib look: what the shop can do for you as tiles; the person's own pages stay a list
  const doors = ([
    finding && { key: 'finding', icon: 'flame', title: $t('app.shop.FoodFind.title', 'Food near me'), sub: $t('app.shop.FoodFind.sub', 'By cuisine, veg, open now'), open: () => navigation.navigate('ShopNear', { food: true }) },
    finding && collect && { key: 'collect', icon: 'pin', title: $t('app.shop.FoodFind.collect_near', 'Collect near me'), sub: $t('app.shop.FoodFind.collect_sub', 'Order here, fetch it yourself'), open: () => navigation.navigate('ShopNear', { way: 'collect' }) },
    cook && { key: 'cook', icon: 'book', title: $t('app.shop.Cook.title', 'What will you cook?'), sub: $t('app.shop.Cook.sub', 'A dish for so many people, into the cart'), open: () => navigation.navigate('ShopCook') },
    gifts && { key: 'gifts', icon: 'gift', title: $t('app.shop.gifts.title', 'Gift cards'), sub: $t('app.shop.gifts.row', 'Your balance, buy one or send one'), open: () => navigation.navigate('ShopGifts') },
    print && { key: 'print', icon: 'book', title: $t('app.shop.print', 'Print and Xerox'), open: () => navigation.navigate('ShopPrint') },
    parcel && { key: 'parcel', icon: 'layers', title: $t('app.shop.Parcel.list', 'Parcels'), open: () => navigation.navigate('ShopParcels') },
    book && { key: 'book', icon: 'calendar', title: $t('app.shop.book', 'Book a visit'), open: () => navigation.navigate('ShopBook') },
    bids && { key: 'bids', icon: 'clock', title: $t('app.shop.bids.title', 'Live bids'), sub: $t('app.shop.bids.door', 'Say what you would pay'), open: () => navigation.navigate('ShopBids') },
    brands && { key: 'brands', icon: 'star', title: $t('app.shop.brands', 'Brands'), sub: $t('app.shop.brands_sub', 'Opens their own page'), open: () => navigation.navigate('ShopBrandList') },
    raji && { key: 'raji', icon: 'spark', title: $t("app.screens.shop.Find.ask_raji", "Ask RAJI"), sub: $t("app.screens.shop.Find.find_compare_and_order_with_help", "Find, compare and order with help"), open: () => navigation.navigate('RjiAi') },
  ] as (Door | false)[]).filter((x): x is Door => !!x);
  const own = (d: ShopHomeData) => <Card style={{ paddingVertical: vsp(4) }}>
        <TourSpot id="shop.orders"><Row icon="archive" title={$t("app.screens.shop.Find.my_orders", "My orders")} sub={d.counts.coming > 0 ? $t('app.shop.coming_n', '{n} on the way').replace('{n}', num(d.counts.coming)) : undefined} onPress={() => navigation.navigate('ShopOrders')} /></TourSpot>
        <Row icon="shop" title={$t("app.screens.shop.Find.my_shops", "My shops")} sub={count(d.counts.shops)} onPress={() => navigation.navigate('ShopMine')} />
        {wishes ? <Row icon="heart" title={$t("app.screens.shop.Find.my_wishes", "My wishes")} onPress={() => navigation.navigate('ShopWishes')} /> : null}
        {!loop && finding ? <Row icon="flame" title={$t('app.shop.FoodFind.title', 'Food near me')} sub={$t('app.shop.FoodFind.sub', 'By cuisine, veg, open now')} onPress={() => navigation.navigate('ShopNear', { food: true })} /> : null}
        {!loop && finding && collect ? <Row icon="pin" title={$t('app.shop.FoodFind.collect_near', 'Collect near me')} sub={$t('app.shop.FoodFind.collect_sub', 'Order here, fetch it yourself')} onPress={() => navigation.navigate('ShopNear', { way: 'collect' })} /> : null}
        {repeat ? <Row icon="clock" title={$t('app.shop.repeats', 'Comes again')} onPress={() => navigation.navigate('ShopRepeats')} /> : null}
        {points ? <Row icon="gift" title={$t("app.screens.shop.Find.my_points", "My points")} onPress={() => navigation.navigate('ShopPoints')} /> : null}
        {!loop && cook ? <Row icon="book" title={$t('app.shop.Cook.title', 'What will you cook?')} sub={$t('app.shop.Cook.sub', 'A dish for so many people, into the cart')} onPress={() => navigation.navigate('ShopCook')} /> : null}
        {!loop && gifts ? <Row icon="gift" title={$t('app.shop.gifts.title', 'Gift cards')} sub={$t('app.shop.gifts.row', 'Your balance, buy one or send one')} onPress={() => navigation.navigate('ShopGifts')} /> : null}
        {!loop && print ? <Row icon="book" title={$t('app.shop.print', 'Print and Xerox')} onPress={() => navigation.navigate('ShopPrint')} /> : null}
        {!loop && parcel ? <Row icon="layers" title={$t('app.shop.Parcel.list', 'Parcels')} onPress={() => navigation.navigate('ShopParcels')} /> : null}
        {!loop && book ? <Row icon="calendar" title={$t('app.shop.book', 'Book a visit')} onPress={() => navigation.navigate('ShopBook')} /> : null}
        {!loop && bids ? <Row icon="clock" title={$t('app.shop.bids.title', 'Live bids')} sub={$t('app.shop.bids.door', 'Say what you would pay')} onPress={() => navigation.navigate('ShopBids')} /> : null}
        {!loop && brands ? <Row icon="star" title={$t('app.shop.brands', 'Brands')} sub={$t('app.shop.brands_sub', 'Opens their own page')} onPress={() => navigation.navigate('ShopBrandList')} /> : null}
        {!loop && raji ? <Row icon="spark" title={$t("app.screens.shop.Find.ask_raji", "Ask RAJI")} sub={$t("app.screens.shop.Find.find_compare_and_order_with_help", "Find, compare and order with help")} onPress={() => navigation.navigate('RjiAi')} /> : null}
        <ShopDoor kind="shopAisle" navigation={navigation} /><ShopDoor kind="surpriseDish" navigation={navigation} />
      </Card>;
  const goods = (d: ShopHomeData) => <>
      {warm ? null : !simple && d.kinds.length ? <View style={[wrap, gap]}>{d.kinds.slice(0, 7).map(k => <KindTile key={k.id} k={k} onPress={() => navigation.navigate('ShopSearch', { kind: k.id, name: k.name })} />)}<KindTile k={{ id: 'all', name: $t('app.shop.all', 'All'), icon: 'all' }} onPress={() => navigation.navigate('ShopKinds')} /></View>
        : <Card style={{ ...gap, paddingVertical: vsp(4) }}><Row icon="library" title={$t("app.screens.shop.Find.all_kinds_of_products", "All kinds of products")} onPress={() => navigation.navigate('ShopKinds')} /></Card>}
      {near && d.near.length ? <><View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginTop: S.lg, marginBottom: S.sm }}><Text style={[head(), { marginTop: 0, marginBottom: 0, flexShrink: 1 }]}>{$t("app.screens.shop.Find.near_you", "Near you")}</Text><Chip label={$t("app.screens.shop.Find.shops_near_me", "Shops near me")} onPress={() => navigation.navigate('ShopNear')} /></View><Products items={d.near} navigation={navigation} row={simple ? 1 : 2} /></> : null}
      {offers && d.offers.length ? <><Text style={head()}>{$t("app.screens.shop.Find.offers_near_you", "Offers near you")}</Text><Card style={{ paddingVertical: vsp(4) }}>{d.offers.slice(0, 3).map(o => <Row key={o.id} icon="gift" title={o.name} sub={o.text} onPress={() => navigation.navigate('ShopOffers')} />)}</Card></> : null}
      {d.chosen?.length ? <><Text style={head()}>{$t("app.screens.shop.Find.chosen_by_our_team", "Chosen by our team")}</Text><Products items={simple ? d.chosen.slice(0, 4) : d.chosen} navigation={navigation} row={2} /></> : null}
      {d.picks.length && (!simple || !(near && d.near.length)) ? <><Text style={head()}>{$t("app.screens.shop.Find.new_in_the_shop", "New in the shop")}</Text><Products items={simple ? d.picks.slice(0, 4) : d.picks} navigation={navigation} row={2} /></> : null}
  </>;
  return <ShopPage bar wide onRefresh={load}>
    <ShopOpening coming={d?.counts.coming} />
    {warm ? <WarmHeader kind="shop" label={$t('app.shop.vibe', 'VIBE STORE')} title={$t('app.warm.shop_title', 'Everything you need, near you')} sub={d?.address ? $t('app.shop.deliver_to', 'Deliver to {a}').replace('{a}', `${d.address.label}, ${d.address.pin}`) : $t('app.shop.vibe_1', 'What you see is what you pay.')} right={<CartButton navigation={navigation} />}>
      <SearchBox value={q} onChange={setQ} onGo={go} /></WarmHeader> : <>
    <Header title={$t('app.shop.vibe', 'VIBE STORE')} sub={d?.address ? $t('app.shop.deliver_to', 'Deliver to {a}').replace('{a}', `${d.address.label}, ${d.address.pin}`) : undefined} right={<CartButton navigation={navigation} />} />
    <Text style={[T.small, { marginBottom: S.sm }]}>{$t('app.shop.vibe_1', 'What you see is what you pay.')} {$t('app.shop.vibe_2', 'Everything you need. Every store. One VIBE.')}</Text>
    <SearchBox value={q} onChange={setQ} onGo={go} /></>}
    {picture ? null : <OpeningBanner pin={d?.address?.pin} />}<ShopBanners page="home" pin={d?.address?.pin} />
    {state}
    {d ? <>
      {quick ? <Card style={{ paddingVertical: vsp(4), marginBottom: S.md }}><Row icon="clock" title={$t('app.shop.quick_t', 'Quick store')} sub={$t('app.shop.quick_s', 'Daily things and groceries from stores near you')} onPress={() => navigation.navigate('ShopSearch', { reach: 'today', name: $t('app.shop.quick_t', 'Quick store') })} /></Card> : null}
      {warm && d.kinds.length ? <WarmTiles items={[...d.kinds.slice(0, 5).map(k => ({ key: k.id, name: k.name, icon: iconOf(k.icon), onPress: () => navigation.navigate('ShopSearch', { kind: k.id, name: k.name }) })), { key: 'all', name: $t('app.shop.all', 'All'), icon: iconOf('all'), onPress: () => navigation.navigate('ShopKinds') }]} /> : null}
      {loop && doors.length ? <View style={gap}><HubTiles doors={doors}><></></HubTiles></View> : null}
      {goodsFirst ? <>{d.counts.coming > 0 ? <Card style={{ paddingVertical: vsp(4) }}><Row icon="archive" title={$t("app.screens.shop.Find.my_orders", "My orders")} sub={$t('app.shop.coming_n', '{n} on the way').replace('{n}', num(d.counts.coming))} onPress={() => navigation.navigate('ShopOrders')} /></Card> : null}{goods(d)}<View style={gap}>{own(d)}</View></> : <>{own(d)}{goods(d)}</>}
      <MakersCorner navigation={navigation} />
      <Card style={{ marginTop: S.lg, paddingVertical: vsp(4) }}><Row icon="gear" title={$t("app.screens.shop.Find.what_i_want_to_see", "What I want to see")} sub={$t("app.screens.shop.Find.add_or_remove_parts_of_the_shop", "Add or remove parts of the shop")} onPress={() => navigation.navigate('ShopSettings')} /><Row icon="bulb" title={$t("app.screens.shop.Find.help_with_an_order", "Help with an order")} onPress={() => navigation.navigate('ShopOrders', { help: true })} /></Card>
    <ShopBanners page="side" pin={d.address?.pin} /><ShopBanners page="foot" pin={d.address?.pin} /></> : null}
    <HandyRow sec="shop" ids={['which-pack-is-cheaper', 'bargain-table', 'evening-price', 'honest-discount']} navigation={navigation} />
  </ShopPage>;
}

export function ShopKinds({ navigation }: any) {
  const { d, load, state } = useLoad(() => shop.kinds(), []); const [open, setOpen] = useState<string | null>(null);
  return <ShopPage bar onRefresh={load}><Header title={$t("app.screens.shop.Find.all_kinds", "All kinds")} sub={$t("app.screens.shop.Find.open_a_kind_to_see_more", "Open a kind to see more")} right={<CartButton navigation={navigation} />} />
    {state}{d && !d.length ? <><LoadState empty={$t('app.shop.no_kinds_yet', 'No kinds to choose from yet.')} /><Btn title={$t('app.shop.see_all', 'See all products')} onPress={() => navigation.navigate('ShopSearch', { q: '' })} /></> : null}
    {d?.map(k => <Card key={k.id} style={{ marginBottom: S.sm, paddingVertical: vsp(4) }}>
      <Row icon={iconOf(k.icon)} title={k.name} sub={k.count === undefined ? undefined : $t('app.shop.n_products', '{n} products').replace('{n}', num(k.count))} onPress={() => (k.children?.length && open !== k.id ? setOpen(k.id) : navigation.navigate('ShopSearch', { kind: k.id, name: k.name }))} />
      {open === k.id ? <View style={[wrap, { paddingBottom: S.sm }]}><Chip label={$t("app.screens.shop.Find.all_of_it", "All of it")} onPress={() => navigation.navigate('ShopSearch', { kind: k.id, name: k.name })} />{k.children?.map(c => <Chip key={c.id} label={c.name} onPress={() => navigation.navigate('ShopSearch', { kind: c.id, name: c.name })} />)}</View> : null}</Card>)}
  </ShopPage>;
}

const sorts = (): { key: Sort; label: string }[] => [{ key: 'best', label: $t('app.shop.sort_best', 'Best') }, { key: 'trending', label: $t('app.shop.sort_trending', 'Trending') }, { key: 'cheap', label: $t('app.shop.sort_cheap', 'Cheapest') }, { key: 'dear', label: $t('app.shop.sort_dear', 'Dearest') }, { key: 'new', label: $t('app.shop.sort_new', 'Newest') }, { key: 'stars', label: $t('app.shop.sort_stars', 'Best reviews') }];
function Pick1({ title, value, all, onPick }: { title: string; value: string | null; all: [string, string][]; onPick: (v: string | null) => void }) {
  return <><Text style={head()}>{title}</Text><View style={wrap}>{all.map(([k, l]) => <Chip key={k} label={l} active={value === k} onPress={() => onPick(value === k ? null : k)} />)}</View></>;
}
function Filters({ f, set, total, onDone }: { f: Find; set: (f: Find) => void; total: number | null; onDone: () => void }) {
  const price = f.min === null && f.max === 500 ? 'low' : f.min === 500 && f.max === 1000 ? 'mid' : f.min === 1000 && f.max === null ? 'high' : null; const rupee = (s: string) => { const n = s.replace(/\D/g, '').slice(0, 7); return n ? Number(n) : null; };
  const finding = useSwitch('shopFoodFind'), cooks = useCuisines(finding);
  return <Card style={{ marginBottom: S.md }}>
    {finding ? <><Pick1 title={$t('app.shop.FoodFind.mark', 'Food mark')} value={f.veg} all={vegs()} onPick={k => set({ ...f, veg: k as Find['veg'] })} />{cooks.length ? <Pick1 title={$t('app.shop.FoodFind.cuisine', 'Cuisine')} value={f.cuisine} all={cooks.map(c => [c.id, c.name])} onPick={cuisine => set({ ...f, cuisine })} /> : null}</> : null}
    <Pick1 title={$t('app.shop.f_price', 'Price')} value={price} all={[['low', $t('app.shop.f_low', 'Below ₹500')], ['mid', $t('app.shop.f_mid', '₹500 to ₹1,000')], ['high', $t('app.shop.f_high', 'Above ₹1,000')]]} onPick={k => set({ ...f, min: k === 'mid' ? 500 : k === 'high' ? 1000 : null, max: k === 'low' ? 500 : k === 'mid' ? 1000 : null })} />
    <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: S.sm, marginTop: S.md }}><View style={{ flex: 1 }}><Field label={$t("app.screens.shop.Find.from", "From ₹")} keyboardType="number-pad" value={f.min === null ? '' : String(f.min)} onChangeText={x => set({ ...f, min: rupee(x) })} /></View><View style={{ flex: 1 }}><Field label={$t("app.screens.shop.Find.to", "To ₹")} keyboardType="number-pad" value={f.max === null ? '' : String(f.max)} onChangeText={x => set({ ...f, max: rupee(x) })} /></View></View>
    <Pick1 title={$t('app.shop.f_reach', 'Reaches me')} value={f.reach} all={[['today', $t('app.shop.f_today', 'Today')], ['tomorrow', $t('app.shop.f_tomorrow', 'Tomorrow')], ['week', $t('app.shop.f_week', 'This week')]]} onPick={reach => set({ ...f, reach })} />
    <Pick1 title={$t('app.shop.f_shop', 'Shop')} value={f.shop} all={[['small', $t('app.shop.f_small', 'Small shops')], ['brand', $t('app.shop.f_brands', 'Brands')], ['creator', $t('app.shop.f_creators', 'Creators')]]} onPick={s => set({ ...f, shop: s })} />
    <Pick1 title={$t('app.shop.f_far', 'How far')} value={f.km === null ? null : String(f.km)} all={[['1', '1 km'], ['3', '3 km'], ['10', '10 km']]} onPick={k => set({ ...f, km: k ? Number(k) : null })} />
    <Pick1 title={$t('app.shop.f_stars', 'Reviews')} value={f.stars === null ? null : String(f.stars)} all={[['4', $t('app.shop.f_4', '4 stars and up')], ['3', $t('app.shop.f_3', '3 stars and up')]]} onPick={k => set({ ...f, stars: k ? Number(k) : null })} />
    <View style={gap}><ToggleRow label={$t("app.screens.shop.Find.in_stock_only", "In stock only")} value={f.stock} onChange={stock => set({ ...f, stock })} /></View>
    <View style={[wrap, gap]}><Btn style={{ flexGrow: 1 }} title={total === null ? $t('app.shop.show', 'Show products') : $t('app.shop.show_n', 'Show {n} products').replace('{n}', num(total))} onPress={onDone} />{filtersOn(f) ? <Btn kind="ghost" title={$t("app.screens.shop.Find.clear", "Clear")} onPress={() => set({ ...NOTHING, q: f.q, kind: f.kind, sort: f.sort })} /> : null}</View>
  </Card>;
}

/** Products with a banner after every so many, never two next to each other. A banner never takes a product's place. */
function FoundList({ items, kind, navigation }: { items: Found['items']; kind: string | null; navigation: any }) {
  const { places, hide } = useShopBanners('list', { kind }); const p = places[0];
  if (!p) return <Products items={items} navigation={navigation} />;
  return <>{cut(items, p.every, p.items.length).map((c, i) => <React.Fragment key={i}><Products items={c.items} navigation={navigation} />{c.banner === null ? null : <View style={gap}><BannerPlace p={{ ...p, items: [p.items[c.banner]] }} hide={hide} /></View>}</React.Fragment>)}</>;
}

export function ShopSearch({ route, navigation }: any) {
  const p = route?.params ?? {}; const [f, setF] = useState<Find>({ ...NOTHING, q: String(p.q ?? ''), kind: p.kind ?? null, ...(p.reach ? { reach: p.reach } : {}), ...(p.sort ? { sort: p.sort } : {}) }); const [open, setOpen] = useState(false);
  const [d, setD] = useState<Found | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const n = useRef(0); const cmp = usePart('compare'); const picked = useShop(s => s.compare);
  const load = async (more = false) => { const me = ++n.current; setErr(null); setBusy(true);
    try { const r = await shop.find(f, more ? d?.next : null); if (me === n.current) setD(more && d ? { ...r, items: [...d.items, ...r.items.filter(x => !d.items.some(y => y.id === x.id))] } : r); } catch (e) { if (me === n.current) setErr(failed(e)); } finally { if (me === n.current) setBusy(false); } };
  useEffect(() => { const t = setTimeout(() => load(), 350); return () => { clearTimeout(t); n.current++; }; }, [f]);      // eslint-disable-line react-hooks/exhaustive-deps
  const on = filtersOn(f);
  return <ShopPage wide onRefresh={() => load()} onEndReached={() => { if (d?.next && !busy) load(true); }}>
    <Header title={p.name ?? $t('app.shop.search', 'Search')} sub={d ? (d.total === 1 ? $t('app.shop.found_one', '1 product') : $t('app.shop.found', '{n} products, {s} shops').replace('{n}', num(d.total)).replace('{s}', num(d.shops))) : undefined} right={<CartButton navigation={navigation} />} />
    <SearchBox value={f.q} onChange={q => setF(x => ({ ...x, q }))} onGo={() => load()} />
    <View style={[wrap, { marginBottom: S.md }]}><Chip icon="gear" label={on ? $t('app.shop.filters_n', 'Filters ({n})').replace('{n}', String(on)) : $t('app.shop.filters', 'Filters')} active={open} onPress={() => setOpen(v => !v)} />{sorts().map(s => <Chip key={s.key} label={s.label} active={f.sort === s.key} onPress={() => setF(x => ({ ...x, sort: s.key }))} />)}</View>
    {open ? <Filters f={f} set={setF} total={d?.total ?? null} onDone={() => setOpen(false)} /> : null}
    {f.q.trim() ? <ShopBanners page="search" kind={f.kind} q={f.q.trim()} /> : f.kind ? <ShopBanners page="kind" kind={f.kind} /> : null}
    {err ? <LoadState err={err} onRetry={() => load()} /> : !d ? <LoadState loading /> : !d.items.length ? <LoadState empty={on ? $t('app.shop.none_filters', 'Nothing fits. Try fewer filters.') : $t('app.shop.none', 'Nothing found. Try other words.')} action={on ? $t('app.next.no_filters', 'Take the filters off') : undefined} onAction={() => setF(x => ({ ...NOTHING, q: x.q, kind: x.kind, sort: x.sort }))} /> : <FoundList items={d.items} kind={f.kind} navigation={navigation} />}{d && !d.next ? <ShopBanners page="foot" /> : null}
    {busy && d ? <Text style={[T.small, gap]}>{$t("app.screens.shop.Find.loading", "Loading…")}</Text> : null}
    {cmp && picked.length > 1 ? <Btn style={gap} kind="ink" title={$t('app.shop.compare_n', 'Compare {n}').replace('{n}', String(picked.length))} onPress={() => navigation.navigate('ShopCompare')} /> : null}
  </ShopPage>;
}

/** What is going on near here before ordering (shopLiveMap, OFF): asked again only while the page is open. Without an answer the page is the list it was. */
function useLive(navigation: any, at: { lat: number; lng: number } | null, km: number): LiveNow | null {
  const sw = useSwitch('shopLiveMap'), part = usePart('near'), on = sw && part; const [d, setD] = useState<LiveNow | null>(null);
  useEffect(() => { setD(null); if (!on) return; let stop = false; let t: ReturnType<typeof setTimeout>;
    const ask = async () => { let wait = 60; if (navigation.isFocused?.() !== false) { try { const r = await shop.live(at, km); if (stop) return; setD(r); wait = r.again; } catch { if (stop) return; setD(null); } } t = setTimeout(ask, Math.max(15, wait || 60) * 1000); };
    ask(); return () => { stop = true; clearTimeout(t); }; }, [on, at, km]);      // eslint-disable-line react-hooks/exhaustive-deps
  return on ? d : null;
}
function LiveCard({ live, failed: say }: { live: LiveNow; failed: (m: string) => void }) {
  const [tell, setTell] = useState<boolean | null>(null); const told = tell ?? live.tell; const set = async (v: boolean) => { setTell(v); try { await shop.tellLive(v); } catch (e) { setTell(!v); say(failed(e)); } };
  const times = live.times.filter(x => x.from !== null && x.to !== null);
  return <Card style={gap}>
    {live.free !== null ? <><Text style={bold()}>{live.free === 0 ? $t('app.shop.no_drivers', 'No free driver near you now') : live.free === 1 ? $t('app.shop.one_driver', '1 free driver near you') : $t('app.shop.n_drivers', '{n} free drivers near you').replace('{n}', num(live.free))}</Text>{live.drivers.length ? <Text style={T.small}>{$t('app.shop.drivers_rough', 'Small dots: free drivers, shown roughly')}</Text> : null}</> : null}
    <Text style={[bold(), live.free !== null ? gap : null]}>{$t('app.shop.usual', 'How long it usually takes here')}</Text>
    {times.length ? times.map(x => <View key={x.id} style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.md, marginTop: 6 }}><Text style={{ color: C.ink, flex: 1 }}>{x.name}</Text><Text style={{ color: C.ink, fontWeight: '600' }}>{spanText({ from: x.from!, to: x.to!, unit: x.unit }, $t)}</Text></View>) : <Text style={T.small}>{$t('app.shop.usual_none', 'Not known yet. It comes from real orders near you.')}</Text>}
    {times.length ? <Text style={[T.small, gap]}>{$t('app.shop.usual_note', 'From real orders near you. Yours can take longer.')}</Text> : null}
    {told !== undefined ? <View style={gap}><ToggleRow label={$t('app.shop.tell_quick', 'Tell me when Quick is ready here')} value={told} onChange={v => { set(v); }} /></View> : null}
  </Card>;
}

/** Shops near the person. The place is asked from the phone only after a tap; without it, the address is used. */
export function ShopNear({ route, navigation }: any) {
  const p = route?.params ?? {}, finding = useSwitch('shopFoodFind'), [asked, setAsk] = useState<FoodAsk>({ ...ANY_FOOD, food: p.food === true, way: p.way === 'collect' ? 'collect' : null }), [q, setQ] = useState('');
  useEffect(() => { const t = setTimeout(() => setAsk(a => (a.q === q.trim() ? a : { ...a, q: q.trim() })), 350); return () => clearTimeout(t); }, [q]);
  const ask = finding ? asked : null; const title = !ask ? $t("app.screens.shop.Find.shops_near_me", "Shops near me") : ask.food ? $t('app.shop.FoodFind.title', 'Food near me') : ask.way === 'collect' ? $t('app.shop.FoodFind.collect_near', 'Collect near me') : $t("app.screens.shop.Find.shops_near_me", "Shops near me");
  const on = usePart('near'); const [at, setAt] = useState<{ lat: number; lng: number } | null>(null); const [km, setKm] = useState(3); const { toast, show } = useToast();
  const { d, load, state } = useLoad(() => shop.near(at, km, ask), [at, km, ask]); const live = useLive(navigation, at, km); const mins = (id: string) => live?.stores.find(s => s.id === id)?.minutes;
  const here = async () => { try { if (!(await askPlace(Location)).granted) { show($t('app.shop.no_place', 'LoopVib may not use your place. Your address is used.'), 'err'); return; } const p = await placeNow(Location as any); if (p) setAt({ lat: p.lat, lng: p.lng }); else show($t('app.shop.place_slow', 'Your place wasn’t found. Try again outside.'), 'err'); } catch (e) { show(failed(e), 'err'); } };
  const pins = (d?.items ?? []).filter((s): s is Store & { lat: number; lng: number } => s.lat !== null && s.lng !== null).slice(0, 20); const mid = at ?? pins[0];
  const open = (s: { id: string }) => toStore(navigation, s.id); const loop = useSwitch('loopLook');      // LoopVib look: each store a wide card with the print of its name
  const about = (s: Store) => [s.open ? (s.until === '24:00' ? $t('app.shop.open_midnight', 'Open until midnight') : s.until ? $t('app.shop.open_until', 'Open until {t}').replace('{t}', s.until) : $t('app.shop.open', 'Open')) : $t('app.shop.closed', 'Closed now'), s.collect ? s.collect.open ? $t('app.shop.FoodFind.collect_now', 'You can collect now') : s.collect.why ?? '' : '', s.km === null ? '' : kmText(s.km), (s.cuisines ?? []).join(', '), mins(s.id) ? spanText(mins(s.id)!, $t) : ''].filter(Boolean).join(', ');
  if (!on) return <ShopPage><Header title={$t("app.screens.shop.Find.shops_near_me", "Shops near me")} /><LoadState empty={$t('app.shop.part_off', 'This part is turned off.')} /></ShopPage>;
  return <ShopPage onRefresh={load} toast={toast}><Header title={title} right={<CartButton navigation={navigation} />} />
    <View style={wrap}>{[1, 3, 10].map(k => <Chip key={k} label={`${k} km`} active={km === k} onPress={() => setKm(k)} />)}<Chip icon="pin" label={$t("app.screens.shop.Find.use_where_i_am", "Use where I am")} active={!!at} onPress={here} /></View>
    {ask ? <><View style={gap}><Field placeholder={$t('app.shop.FoodFind.ask', 'A place or a dish')} accessibilityLabel={$t('app.shop.FoodFind.ask', 'A place or a dish')} value={q} onChangeText={setQ} maxLength={80} returnKeyType="search" /></View><View style={wrap}><Chip label={$t('app.shop.FoodFind.food_only', 'Only food')} active={ask.food} onPress={() => setAsk({ ...ask, food: !ask.food })} /></View><FoodChoices ask={ask} set={setAsk} /></> : null}
    {mid && pins.length ? <PlacesMap at={mid} km={km} places={pins.map(s => ({ id: s.id, name: s.name, kind: s.kind ?? 'shop', lat: s.lat, lng: s.lng }))} dots={live ? spots(live.drivers) : undefined} bg={d?.map ?? live?.map} onOpen={p => open(p)?.()} /> : null}
    {live ? <LiveCard live={live} failed={m => show(m, 'err')} /> : null}
    <ShopDoor kind="kitchenCity" navigation={navigation} />
    <View style={gap}>{state}{d && !d.items.length ? <LoadState empty={ask && (ask.open || ask.way || ask.cuisine || ask.veg || ask.q) ? $t('app.shop.FoodFind.none', 'Nothing fits this near. Look further away or choose less.') : $t('app.shop.near_none', 'No shop this near. Look further away.')} /> : null}</View>
    {d?.items.length ? loop ? d.items.map(s => { const to = open(s); return to ? <PrintCard key={s.id} who={s.name} title={s.name} line={about(s)} onPress={to} /> : <Card key={s.id} style={{ marginBottom: S.sm }}><Text style={bold()}>{s.name}</Text><Text style={T.small}>{about(s)}</Text></Card>; })
      : <Card style={{ paddingVertical: vsp(4) }}>{d.items.map(s => <Row key={s.id} icon="shop" title={s.name} sub={about(s)} onPress={open(s)} />)}</Card> : null}
  </ShopPage>;
}
