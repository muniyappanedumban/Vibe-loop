import { GroupStart } from '../../shop/NextShop';
import { usePageWindow } from '../../lib/pageWidth';
import { DuelDoor, ProductShows, SpiceDial } from '../../components/engines/live27/shop';
import { linkInk } from '../../lib/linkInk';
import { toIsoDate } from '../../lib/whenField';
import { BestBeforeLine } from '../../shop/Gap20';
import { TurnRound } from '../../engines/Spin';      // photos from all sides that turn with the finger (spin_view.py, OFF)
import { BidCard } from '../../shop/LiveBids';      // live bids (shop_bids.py, OFF)
import { RoomCard } from '../../engines/Room';      // waiting room of a flash sale (fair_queue.py, OFF)
import { RunsSmall } from '../../handy/live/Shop';
import { ShopHeader as Header } from './bits';
// The shop: one product, its reviews, writing one, and two to four products next to each other (features.shop, OFF).
import { vfs, vsp } from '../../theme/tokens';
import React, { useEffect, useState } from 'react';
import { Pressable, ScrollView, Text, View } from 'react-native';
import { C, S, T } from '../../theme/tokens';
import { Btn, Card, Chip, Choices, Field, LoadState, Row, Tag, ToggleRow, useToast } from '../../components/UI';
import { MediaViewer, type ViewerSource } from '../../components/MediaViewer';
import { SkyStars } from '../../components/SkyGlyph';
import { mediaUri } from '../../lib/mediaUri';
import { date, num } from '../../lib/locale';
import { openLinkSafely } from '../../lib/linkSafety';
import { pickMedia } from '../../lib/media';
import { uploadMedia } from '../../lib/uploads';
import { RateRing } from '../../components/RateRing';
import { t as $t, useSwitch } from '../../lib/config';
import { nextStep } from '../../lib/nextStep';
import { canBuy, isVideo, kmText, notNow, pickCompare, starsText } from '../../shop/rules';
import { shop, useShop, usePart } from '../../shop/api';
import { useCameFrom } from '../../shop/StoreFrom';
import type { Product, Review, Reviews } from '../../shop/types';
import { ShownBy } from '../ShopCorner';
import { call } from '../../lib/api';
import { withItem, type Together } from '../../lib/ownPeople';
import { askShop, bold, CartButton, failed, gap, head, needsSize, Pic, Price, Products, putLine, rupees, ShopPage, toStore, useLoad, useSoft, wayText, wrap } from './bits';

const WHY = (): [string, string][] => [['fake', $t('app.shop.why_fake', 'Not real or a copy')], ['unsafe', $t('app.shop.why_unsafe', 'Not safe')], ['wrong', $t('app.shop.why_wrong', 'Wrong picture, price or words')], ['banned', $t('app.shop.why_banned', 'Should not be sold')]];
export function ShopProduct({ route, navigation }: any) {
  const id = String(route?.params?.id ?? ''); const { d, load, state } = useLoad(() => shop.product(id), [id]); const { toast, show } = useToast(); const wide = usePageWindow().width >= 900;
  const [pic, setPic] = useState(0); const [picks, setPicks] = useState<string[]>([]); const cakeOn = useSwitch('shopCake'), cakeDays = useSwitch('shopCakeDays'); const [cake, setCake] = useState({ write: '', eggless: false, day: '' }); const [pickedV, setV] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [more, setMore] = useState(false); const [tell, setTell] = useState(false); const [why, setWhy] = useState<string | null>(null); const [text, setText] = useState('');
  const rated = useSwitch('shopReviews'), wishes = usePart('wishes'), cmp = usePart('compare'), back = usePart('back'); const [tellMe, setTellMe] = useState(false); const picked = useShop(s => s.compare); const [wished, setWished] = useState(false); const [kept, setKept] = useState(false); const [went, setWent] = useState(false); const [see, setSee] = useState<ViewerSource | null>(null);
  useCameFrom(d?.store.id, route?.params?.door);
  useEffect(() => { setWished(d?.wished === true); setTellMe(d?.tell === true); }, [d]);
  const group = useShop(s => s.group), grouping = useSwitch('shopGroupCart') && !!group && group.store === d?.store.id;      // the list of a chat is being filled (shopGroupCart, OFF)
  if (!d) return <ShopPage onRefresh={load}><Header title={$t("app.screens.shop.Product.product", "Product")} right={<CartButton navigation={navigation} />} />{state}</ShopPage>;
  const v = d.variants.find(x => x.id === pickedV) ?? d.variants.find(x => x.price === d.price && x.stock !== 0) ?? d.variants.find(x => x.stock !== 0) ?? d.variants[0] ?? null;
  const price = v ? v.price : d.price, was = v ? v.was : d.was, stock = v ? v.stock : d.stock; const now = { way: d.way, price, stock, storeOpen: d.storeOpen, opensAt: d.opensAt, wait: d.wait }; const picksOf = d.choices ?? [], extra = picksOf.filter(c => picks.includes(c.id)).reduce((a, c) => a + c.price, 0); const buy = canBuy(now); const shut = notNow(now, $t); const pics = d.pictures.length ? d.pictures : [d.picture]; const big = pics[Math.min(pic, pics.length - 1)];
  const run = async (fn: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await fn(); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const add = (go: boolean) => run(async () => { const c = await shop.cart(); const has = c.parts.flatMap(p => p.lines).find(l => l.productId === d.id && l.variantId === (v?.id ?? null))?.qty ?? 0; await putLine(d.id, v?.id ?? null, go ? Math.max(1, has) : has + 1, picksOf.length ? picks : undefined, cakeOn && (cake.write.trim() || cake.eggless || cake.day.trim()) ? { write: cake.write, eggless: cake.eggless, ...(cake.day.trim() ? { day: toIsoDate(cake.day.trim()) ?? cake.day.trim() } : {}) } : undefined); if (go) navigation.navigate('ShopCart'); else show($t('app.shop.added', 'Added to the cart')); });
  const addGroup = () => run(async () => { const url = `/own-together/${encodeURIComponent(group!.chat)}`; const o = (await call<{ order: Together | null }>('GET', url)).order; const mine = o?.rows.find(r => r.mine)?.items ?? []; const x = { productId: d.id, variantId: v?.id ?? '', qty: 1, picks };
    await call('PUT', `${url}/mine`, { items: withItem(mine.map(({ productId, variantId, qty, picks }) => ({ productId, variantId, qty, picks })), x) }); show($t('app.own.p.on_list', 'On the list of your chat')); });
  const wish = () => run(async () => { await shop.wish(d.id, !wished); setWished(!wished); show(wished ? $t('app.shop.unwished', 'Taken off your wishes') : $t('app.shop.wished', 'Added to your wishes')); });
  const report = () => run(async () => { if (!why) return; await shop.report(d.id, { why, text: text.trim() }); setTell(false); setWhy(null); setText(''); show($t('app.shop.reported', 'Thank you. LoopVib staff will look at it.')); });
  const buttons = <View style={[wrap, gap]}>{d.way === 'online' ? <Btn style={{ flexGrow: 1 }} title={$t("app.screens.shop.Product.open_their_page", "Open their page")} disabled={busy} onPress={() => run(async () => { const r = await shop.open(d.id); await openLinkSafely(r.url); setWent(true); })} />
    : shut ? <Card style={{ flexGrow: 1, flexBasis: '100%' }}><Text accessibilityLiveRegion="polite" style={[bold(), { fontSize: vfs(17) }]}>{shut}</Text><Text style={[T.small, { marginTop: 4 }]}>{stock === 0 ? $t('app.shop.out_note', 'You can look at it, but not order it now.') : d.wait ? $t('app.shop.wait_note', 'You can look at it now, and order it then.') : $t('app.shop.shut_note', 'The shop is closed now. You can look at it, and order when it opens.')}</Text>
      {back && (stock === 0 || d.starts) && d.tell !== undefined ? <View style={{ marginTop: S.sm }}><ToggleRow label={d.starts && stock !== 0 ? $t('app.shop.tell_first', 'Tell me when it is on sale') : $t('app.shop.tell_me', 'Tell me when it is back')} value={tellMe} onChange={on => run(async () => { await shop.tell(d.id, v?.id ?? null, on); setTellMe(on); })} /></View> : null}</Card>
    : <><Btn style={{ flexGrow: 1 }} kind="ghost" title={$t("app.screens.shop.Product.add_to_cart", "Add to cart")} disabled={!buy || busy} onPress={() => add(false)} /><Btn style={{ flexGrow: 1 }} title={$t("app.screens.shop.Product.buy_now", "Buy now")} disabled={!buy || busy} onPress={() => add(true)} /></>}
    {grouping && !shut ? <><Btn style={{ flexGrow: 1, flexBasis: '100%' }} icon="users" title={$t('app.own.p.to_list', 'Add to the list of my chat')} disabled={!buy || busy} onPress={addGroup} /><Btn small kind="ghost" title={$t('app.own.p.see_list', 'See the list')} onPress={() => navigation.navigate('OwnTogether', { convId: group!.chat })} /></> : null}
    {d.orderWays.includes('store') && !shut ? <Btn style={{ flexGrow: 1 }} kind="ghost" title={$t('app.shop.way_store', 'Order in the shop’s chat')} disabled={busy} onPress={() => run(() => askShop(navigation, d.store.id, d.id))} /> : null}
    {went ? <Btn small kind="ghost" title={$t('app.shop.i_bought', 'I bought it: add to My orders')} disabled={busy} onPress={() => run(async () => { await shop.bought(d.id); setWent(false); show($t('app.shop.bought_ok', 'It is in My orders now')); })} /> : null}</View>;
  const left = <View style={{ flex: wide ? 1 : undefined }}>{isVideo(big) ? <Pressable accessibilityRole="button" accessibilityLabel={$t('app.shop.see_video', 'See the video')} onPress={() => setSee({ currentKey: big!, items: [{ key: big!, kind: 'video', uri: mediaUri(big!) ?? big! }] })}><Pic uri={big} ratio={wide ? 1 : 1.25} /></Pressable> : <TurnRound id={id} name={d.name} ratio={wide ? 1 : 1.25} at={pic}><Pic uri={big} kind={d.kind} ratio={wide ? 1 : 1.25} name={d.name} /></TurnRound>}
    {pics.length > 1 ? <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm, paddingVertical: S.sm }}>{pics.map((p, i) => <Pressable key={i} onPress={() => setPic(i)} accessibilityRole="button" accessibilityLabel={$t('app.shop.picture_n', 'Picture {n}').replace('{n}', String(i + 1))} accessibilityState={{ selected: i === pic }} style={{ borderRadius: 14, borderWidth: 2, borderColor: i === pic ? C.violet : 'transparent' }}><Pic uri={p} size={60} /></Pressable>)}</ScrollView> : null}</View>;
  const right = <View style={{ flex: wide ? 1 : undefined }}>
    {kept ? null : <View style={gap}>{d.flash ? <FlashLine f={d.flash} /> : null}<Price price={price === null ? null : price + extra} was={was === null ? null : was + extra} big />{d.gst && price !== null ? <Text style={T.small}>{$t("app.screens.shop.Product.gst_is_included", "GST is included")}</Text> : null}</View>}
    {d.variants.length ? <View style={[wrap, gap]}>{d.variants.map(x => <Chip key={x.id} label={x.stock === 0 ? `${x.name} (${$t('app.shop.sold_out', 'Sold out')})` : x.name} active={x.id === v?.id} onPress={() => setV(x.id)} />)}</View> : null}
    <BidCard pid={d.id} onChange={load} onKept={setKept} />
    <RoomCard pid={d.id} onTurn={load} navigation={navigation} />
    <ProductShows d={d} navigation={navigation} />
    <RunsSmall d={d} navigation={navigation} /><BestBeforeLine pid={d.id} />
    {cakeOn && d.cakeWishes ? <View style={gap}><Text style={bold()}>{$t('app.shop.cake', 'Your cake')}</Text><Field label={$t('app.shop.cake_write', 'Written on the cake')} value={cake.write} onChangeText={w => setCake(c => ({ ...c, write: w }))} maxLength={40} /><ToggleRow label={$t('app.shop.cake_eggless', 'Eggless')} value={cake.eggless} onChange={(e: boolean) => setCake(c => ({ ...c, eggless: e }))} />{cakeDays ? <Field label={$t('app.shop.cake_day', 'For which day (DD-MM-YYYY)')} value={cake.day} onChangeText={day => setCake(c => ({ ...c, day }))} maxLength={10} /> : null}</View> : null}
    {picksOf.length ? <View style={gap}><Text style={bold()}>{$t('app.shop.choices', 'How would you like it?')}</Text><View style={[wrap, gap]}>{picksOf.map(c => <Chip key={c.id} label={c.price ? `${c.name} +${rupees(c.price)}` : c.name} active={picks.includes(c.id)} onPress={() => setPicks(x => (x.includes(c.id) ? x.filter(y => y !== c.id) : [...x, c.id]))} />)}</View><SpiceDial d={d} picks={picks} onPick={setPicks} /></View> : null}
    {d.pieces || d.hours || d.makeMin ? <View style={[wrap, gap]}>{d.makeMin ? <Tag label={$t('app.shop.make_min', 'About {n} minutes to make').replace('{n}', num(d.makeMin))} /> : null}{d.pieces ? <Tag label={$t('app.shop.pieces', 'Special edition: {n} made').replace('{n}', num(d.pieces))} /> : null}{d.hours ? <Tag label={$t('app.shop.made', 'Made from {h}').replace('{h}', d.hours)} /> : null}</View> : null}
    {kept ? null : buttons}
    {shut && !kept ? <Like id={d.id} navigation={navigation} /> : null}
    {d.way === 'online' ? <Text style={[T.small, gap]}>{$t("app.screens.shop.Product.you_buy_on_the_other_store_s_own_page_pa", "You buy on the other store’s own page. Payment, delivery and returns are with them.")}</Text> : null}
    <Card style={{ ...gap, paddingVertical: vsp(4) }}>
      {d.way !== 'online' && !kept ? <Row icon="archive" title={stock === null ? $t('app.shop.in_stock', 'In stock') : stock > 0 ? $t('app.shop.in_stock_n', 'In stock: {n}').replace('{n}', num(stock)) : $t('app.shop.sold_out', 'Sold out')} sub={wayText(d)} /> : null}
      {d.way === 'online' ? null : d.ways.map(w => <Row key={w.id} icon={w.id === 'collect' ? 'shop' : w.id === 'quick' ? 'bolt' : 'send'} title={w.name} sub={w.open ? w.note ?? undefined : w.why ?? $t('app.shop.way_shut', 'Not possible now')} right={<Text style={{ color: w.open ? linkInk() : C.inkSoft, fontWeight: '700' }}>{!w.open ? '' : w.fee === null ? '' : w.fee === 0 ? $t('app.shop.free', 'Free') : rupees(w.fee)}</Text>} />)}
      {rated ? <Row icon="star" title={starsText(d.stars, d.reviews, $t)} sub={$t("app.screens.shop.Product.only_people_who_received_it_can_rate_it", "Only people who received it can rate it")} onPress={() => navigation.navigate('ShopReviews', { id: d.id, name: d.name })} /> : null}
      <Row icon="shop" title={d.store.name} sub={[d.store.ours ? $t('app.shop.ours', 'Our own shop') : d.store.checked ? $t('app.shop.checked', 'Checked shop') : '', d.km === null ? '' : kmText(d.km), d.store.stars ? `★ ${d.store.stars.stars} (${d.store.stars.count})` : ''].filter(Boolean).join(', ') || undefined} onPress={toStore(navigation, d.store.id)} />
    </Card>
    {d.combo?.length ? <Card style={gap}><Text style={bold()}>{$t('app.shop.combo', 'In this combo')}</Text>{d.combo.map(x => <Text key={x.name} style={{ color: C.ink, marginTop: 4 }}>{x.name} × {x.qty}</Text>)}</Card> : null}
    {d.bulk?.length ? <Card style={gap}><Text style={bold()}>{$t('app.shop.bulk', 'Price for many')}</Text>{d.bulk.map(x => <Text key={x.from} style={{ color: C.ink, marginTop: 4 }}>{$t('app.shop.bulk_from', 'From {n} pieces: {p} each').replace('{n}', num(x.from)).replace('{p}', rupees(x.price))}</Text>)}</Card> : null}
    {d.way === 'online' ? null : <Card style={gap}><Text style={bold()}>{d.returns.allowed ? (d.returns.days ? $t('app.shop.return_days', 'You can send it back for {n} days').replace('{n}', String(d.returns.days)) : $t('app.shop.return_ask', 'Ask the shop about sending it back')) : $t('app.shop.return_no', 'Can’t be sent back')}</Text>
      <Text style={[T.small, { marginTop: 4 }]}>{$t("app.screens.shop.Product.damaged_wrong_missing_or_not_fresh_you_a", "Damaged, wrong, missing or not fresh: you always get your money back or a new one.")}</Text></Card>}
    {d.about ? <><Text style={head()}>{$t("app.screens.shop.Product.about_it", "About it")}</Text><Text style={{ color: C.ink, lineHeight: 22 }} numberOfLines={more ? undefined : 5}>{d.about}</Text>{d.about.length > 260 ? <Chip label={more ? $t('app.shop.less', 'Show less') : $t('app.shop.more', 'Show more')} onPress={() => setMore(x => !x)} /> : null}</> : null}
    {d.details.length ? <><Text style={head()}>{$t("app.screens.shop.Product.all_details", "All details")}</Text><Card style={{ paddingVertical: vsp(4) }}>{d.details.map(x => <Row key={x.name} title={x.name} sub={x.value} right={x.note ? <Tag label={x.note} /> : undefined} />)}</Card></> : null}
    <View style={[wrap, gap]}>
      {d.asks.chat ? <Chip icon="chat" label={$t("app.screens.shop.Product.ask_the_shop", "Ask the shop")} onPress={() => run(() => askShop(navigation, d.store.id, d.id))} /> : null}
      {wishes ? <Chip icon="heart" label={wished ? $t('app.shop.in_wishes', 'In my wishes') : $t('app.shop.to_wishes', 'Add to my wishes')} active={wished} onPress={wish} /> : null}
      {cmp ? <Chip icon="layers" label={picked.includes(d.id) ? $t('app.shop.compare_in', 'In the comparison') : $t('app.shop.compare', 'Compare')} active={picked.includes(d.id)} onPress={() => { const next = pickCompare(picked, d.id); if (next === picked) show($t('app.shop.compare_full', 'Four at most. Take one out first.'), 'err'); else useShop.setState({ compare: next }); }} /> : null}
      <Chip icon="flag" label={$t("app.screens.shop.Product.report", "Report")} active={tell} onPress={() => setTell(x => !x)} />
    </View>
    {cmp && picked.length > 1 ? <Btn small kind="ink" style={gap} title={$t('app.shop.compare_n', 'Compare {n}').replace('{n}', String(picked.length))} onPress={() => navigation.navigate('ShopCompare')} /> : null}
    {cmp ? <Elsewhere id={d.id} navigation={navigation} /> : null}
    <ShownBy productId={d.id} navigation={navigation} />
    {tell ? <Card style={gap}><Text style={bold()}>{$t("app.screens.shop.Product.what_is_wrong", "What is wrong?")}</Text><View style={[wrap, gap]}>{WHY().map(([k, l]) => <Chip key={k} label={l} active={why === k} onPress={() => setWhy(k)} />)}</View><View style={gap}><Field label={$t("app.screens.shop.Product.tell_us_more_optional", "Tell us more (optional)")} value={text} onChangeText={setText} multiline maxLength={500} /></View><Btn title={$t("app.screens.shop.Product.send", "Send")} disabled={!why || busy} onPress={report} /></Card> : null}
  </View>;
  return <ShopPage wide={wide} onRefresh={load} toast={toast}><Header title={d.name} sub={d.store.name} right={<CartButton navigation={navigation} />} /><View style={wide ? { flexDirection: 'row', gap: S.xl, alignItems: 'flex-start' } : undefined}>{left}{right}</View><PriceAlert id={d.id} /><GroupStart store={d.store.id} product={d.id} show={show} /><MediaViewer source={see} onClose={() => setSee(null)} /></ShopPage>;
}

/** Gap part 11 (features.priceHistory, OFF): the lowest and highest real price of 90 days, and an alert told once. The line itself is in Others (shop.prices). */
function PriceAlert({ id }: { id: string }) {
  const on = useSwitch('priceHistory'); const [d, setD] = useState<Awaited<ReturnType<typeof shop.alertOf>> | null>(null); const [want, setWant] = useState(''); const [say, setSay] = useState<string | null>(null);
  const get = () => shop.alertOf(id).then(setD).catch(() => setD(null));
  useEffect(() => { if (on) get(); }, [id, on]);      // eslint-disable-line react-hooks/exhaustive-deps
  if (!on || !d) return null;
  const set = (below: number | null) => shop.priceAlert(id, below).then(() => { setSay(below === null ? $t('app.shop.alert_off', 'Alert removed') : $t('app.shop.alert_on', 'We will tell you once')); setWant(''); get(); }).catch(e => setSay(failed(e)));
  return <Card style={gap}><Text style={bold()}>{$t('app.shop.price_90', 'Price in the last 90 days')}</Text>
    <Text style={[T.small, { marginTop: 4 }]}>{$t('app.shop.price_low_high', 'Lowest {low} · highest {high}').replace('{low}', rupees(d.low)).replace('{high}', rupees(d.high))}</Text>
    {d.alertOn ? d.alert !== null ? <Row icon="bell" title={$t('app.shop.alert_at', 'Alert at {p}').replace('{p}', rupees(d.alert))} sub={$t('app.shop.alert_remove', 'Tap to remove')} onPress={() => set(null)} />
      : <View style={[wrap, gap, { alignItems: 'flex-end' }]}><View style={{ flex: 1, minWidth: 140 }}><Field label={$t('app.shop.alert_below', 'Tell me when it costs (₹)')} value={want} onChangeText={v => setWant(v.replace(/\D/g, '').slice(0, 7))} keyboardType="number-pad" /></View>
        <Btn small title={$t('app.shop.alert_set', 'Set alert')} disabled={!want} onPress={() => set(Number(want) * 100)} /></View> : null}
    {say ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginTop: 6 }]}>{say}</Text> : null}</Card>;
}

/** Something like it that can be ordered now. */
function Like({ id, navigation }: { id: string; navigation: any }) {
  const [d, setD] = useState<Product[]>([]); useEffect(() => { let on = true; shop.like(id).then(x => { if (on) setD(x.filter(canBuy)); }).catch(() => {}); return () => { on = false; }; }, [id]);
  return d.length ? <><Text style={head()}>{$t('app.shop.like', 'Like it, ready now')}</Text><Products items={d} navigation={navigation} row={1} /></> : null;
}

/** The same product in other stores, and its price over time: both only with real answers, never a guess. */
function Elsewhere({ id, navigation }: { id: string; navigation: any }) {
  const [o, setO] = useState<Product[]>([]); const [p, setP] = useState<{ at: number; price: number }[]>([]);
  useEffect(() => { let on = true; shop.others(id).then(x => { if (on) setO(x); }).catch(() => {}); shop.prices(id).then(x => { if (on) setP(x); }).catch(() => {}); return () => { on = false; }; }, [id]);
  const low = p.length ? Math.min(...p.map(x => x.price)) : 0, high = p.length ? Math.max(...p.map(x => x.price)) : 0;
  return <>{o.length ? <><Text style={head()}>{$t('app.shop.others', 'In other shops')}</Text><Card style={{ paddingVertical: vsp(4) }}>{o.map(x => <Row key={x.id} icon="shop" title={x.store.name} sub={[wayText(x), x.km === null ? '' : kmText(x.km)].filter(Boolean).join(', ')} right={<Text style={bold()}>{rupees(x.price)}</Text>} onPress={() => navigation.push('ShopProduct', { id: x.id })} />)}</Card></> : null}
    {p.length > 1 && high > low ? <><Text style={head()}>{$t('app.shop.price_time', 'Price over time')}</Text><Card><View accessible accessibilityLabel={$t('app.shop.price_range', 'From {a} to {b}').replace('{a}', rupees(low)).replace('{b}', rupees(high))} style={{ flexDirection: 'row', alignItems: 'flex-end', height: 64, gap: 3 }}>{p.slice(-30).map(x => <View key={x.at} style={{ flex: 1, maxWidth: 24, height: 12 + Math.round((52 * (x.price - low)) / (high - low)), borderRadius: 4, backgroundColor: C.violet }} />)}</View>
      <Text style={[T.small, { marginTop: S.sm }]}>{$t('app.shop.price_low', 'Lowest {a}, highest {b}, since {d}').replace('{a}', rupees(low)).replace('{b}', rupees(high)).replace('{d}', date(p[0].at))}</Text></Card></> : null}</>;
}

const KINDS = (): { key: Review['kind']; label: string }[] => [{ key: 'full', label: $t('app.shop.r_full', 'Full') }, { key: 'short', label: $t('app.shop.r_short', 'Short') }, { key: 'hype', label: $t('app.shop.r_hype', 'Hype') }, { key: 'idea', label: $t('app.shop.r_idea', 'Suggestion') }];
const MOST = { full: 2000, short: 200, hype: 80, idea: 500 } as const;
export function Write({ id, own, onDone, onErr, send, title }: { id: string; own: Review | null; onDone: () => void; onErr: (m: string) => void; /** another address than the product's, without the kinds */ send?: (b: Pick<Review, 'stars' | 'text' | 'media'> & { gifted: boolean }) => Promise<unknown>; title?: string }) {
  const [stars, setStars] = useState(own?.stars ?? 0); const [kind, setKind] = useState<Review['kind']>(own?.kind ?? 'short'); const [text, setText] = useState(own?.text ?? ''); const [media, setMedia] = useState<Review['media']>(own?.media ?? []); const [gifted, setGifted] = useState(own?.gifted === true); const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await fn(); } catch (e) { onErr(failed(e)); } finally { setBusy(false); } };
  const add = () => run(async () => { const m = await pickMedia('gallery', 'all'); if (!m) return; const u = await uploadMedia(m.uri, m.mime, m.name); setMedia(x => [...x, { url: u.url, type: m.mime.startsWith('video') ? 'video' as const : 'image' as const }].slice(0, 5)); });
  return <Card style={{ marginBottom: S.md }}><Text style={bold()}>{title ?? $t("app.screens.shop.Product.how_was_it", "How was it?")}</Text>
    <RateRing value={stars} onPick={setStars}><View style={[wrap, gap]}>{[1, 2, 3, 4, 5].map(n => <Pressable key={n} onPress={() => setStars(n)} accessibilityRole="button" accessibilityState={{ selected: stars === n }} accessibilityLabel={$t('app.shop.n_stars', '{n} stars').replace('{n}', String(n))} style={{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }}><Text style={{ fontSize: vfs(28), color: C.violet }}><SkyStars n={n <= stars ? 1 : 0} of={1} size={28} /></Text></Pressable>)}</View></RateRing>
    {send ? null : <View style={gap}><Choices options={KINDS()} value={kind} onChange={k => { setKind(k); setText(x => x.slice(0, MOST[k])); }} /></View>}
    <View style={gap}><Field label={kind === 'full' ? $t('app.shop.w_full', 'Tell it all: good, bad, who it is for') : kind === 'hype' ? $t('app.shop.w_hype', 'Say it in one line') : kind === 'idea' ? $t('app.shop.w_idea', 'What could the shop do better?') : $t('app.shop.w_short', 'A few words')} value={text} onChangeText={setText} multiline={kind !== 'hype'} maxLength={send ? 1000 : MOST[kind]} /></View>
    {media.length ? <View style={[wrap, { marginBottom: S.sm }]}>{media.map(m => <Chip key={m.url} icon={m.type === 'video' ? 'film' : 'image'} label={m.type === 'video' ? $t('app.shop.drop_video', 'Video, take out') : $t('app.shop.drop_photo', 'Photo, take out')} onPress={() => setMedia(x => x.filter(y => y.url !== m.url))} />)}</View> : null}
    <View style={{ marginBottom: S.sm }}><ToggleRow label={$t('app.shop.gifted', 'I got it free, or I am paid for this')} value={gifted} onChange={setGifted} /></View>
    <View style={wrap}>{media.length < 5 ? <Btn small kind="ghost" title={$t("app.screens.shop.Product.add_a_photo_or_video", "Add a photo or video")} disabled={busy} onPress={add} /> : null}<Btn small title={$t("app.screens.shop.Product.send_my_review", "Send my review")} disabled={busy || !stars || (!send && kind !== 'short' && !text.trim())} onPress={() => run(async () => { await (send ? send({ stars, text: text.trim(), media, gifted }) : shop.review(id, { stars, kind, text: text.trim(), media, gifted })); onDone(); })} /></View></Card>;
}
/** One review with its photos and the store's answer; also on the page of a store's stars (shop/StoreRatings.tsx). */
export function ReviewCard({ r, onSee, children }: { r: Review; onSee: (s: ViewerSource) => void; children?: React.ReactNode }) {
  return <Card style={{ marginBottom: S.sm }}><View style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.sm }}><Text style={bold()}>{r.name}</Text><Text style={T.small}>{date(r.at)}</Text></View>
        <View accessible accessibilityLabel={$t('app.shop.n_stars', '{n} stars').replace('{n}', String(r.stars))} style={{ flexDirection: 'row', marginVertical: 4 }}><SkyStars n={r.stars} /></View>
        {r.gifted ? <Tag label={$t("app.screens.shop.Product.got_it_free_or_paid", "Got it free or paid")} /> : null}{r.text ? <Text style={{ color: C.ink, lineHeight: 21, fontWeight: r.kind === 'hype' ? '700' : '400' }}>{r.text}</Text> : null}
        {r.media.length ? <View style={[wrap, gap]}>{r.media.map(m => <Pressable key={m.url} accessibilityRole="button" accessibilityLabel={m.type === 'video' ? $t('app.shop.see_video', 'See the video') : $t('app.shop.see_photo', 'See the photo')} onPress={() => onSee({ currentKey: m.url, items: r.media.map(x => ({ key: x.url, kind: x.type, uri: mediaUri(x.url) ?? x.url })) })}><Pic uri={m.type === 'image' ? m.url : null} kind="music" size={72} /></Pressable>)}</View> : null}
        {r.answer ? <View style={{ marginTop: S.sm, borderLeftWidth: 3, borderLeftColor: C.violet, paddingLeft: S.sm }}><Text style={T.small}>{$t("app.screens.shop.Product.answer_from_the_shop", "Answer from the shop")}</Text><Text style={{ color: C.ink }}>{r.answer.text}</Text></View> : null}{children}</Card>;
}
export function ShopReviews({ route, navigation }: any) {
  const { id, name, write } = route?.params ?? {}; const { d, load, put, state } = useLoad(() => shop.reviews(String(id)), [id]); const [w, setW] = useState(write === true); const { toast, show } = useToast(); const [busy, setBusy] = useState(false); const [kind, setKind] = useState<'all' | Review['kind']>('all'); const [see, setSee] = useState<ViewerSource | null>(null);
  const more = async () => { if (!d?.next || busy) return; setBusy(true); try { const r = await shop.reviews(String(id), d.next); put({ ...r, items: [...d.items, ...r.items] }); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const list = d?.items.filter(r => kind === 'all' || r.kind === kind) ?? [];
  return <ShopPage onRefresh={load} toast={toast}><Header title={name ?? $t('app.shop.reviews', 'Reviews')} sub={d ? starsText(d.stars, d.count, $t) : undefined} />
    {state}
    {d ? <>{w && d.canWrite ? <Write id={String(id)} own={d.own} onErr={m => show(m, 'err')} onDone={() => { setW(false); show($t('app.shop.review_sent', 'Thank you. Your review is sent.')); load(); }} /> : d.canWrite ? <Btn style={{ marginBottom: S.md }} title={d.own ? $t('app.shop.change_review', 'Change my review') : $t("app.screens.shop.Product.write_a_review", "Write a review")} onPress={() => setW(true)} /> : <Text style={[T.small, { marginBottom: S.md }]}>{$t("app.screens.shop.Product.only_people_who_received_this_product_ca", "Only people who received this product can rate it.")}</Text>}
      {d.count ? <Card style={{ marginBottom: S.md, gap: 8 }}>{(['5', '4', '3', '2', '1'] as const).map(k => <Bar key={k} n={k} d={d} />)}</Card> : null}
      {d.items.length ? <View style={{ marginBottom: S.md }}><Choices options={[{ key: 'all' as const, label: $t('app.shop.r_all', 'All') }, ...KINDS()]} value={kind} onChange={setKind} /></View> : null}
      {!list.length ? <LoadState empty={$t('app.shop.no_reviews', 'No reviews here yet.')} /> : null}
      {list.map(r => <ReviewCard key={r.id} r={r} onSee={setSee} />)}
      {d.next ? <Btn small kind="ghost" title={$t("app.screens.shop.Product.more_reviews", "More reviews")} disabled={busy} onPress={more} /> : null}</> : null}
    <MediaViewer source={see} onClose={() => setSee(null)} />
  </ShopPage>;
}
export function Bar({ n, d }: { n: '1' | '2' | '3' | '4' | '5'; d: Pick<Reviews, 'by'> }) {
  const soft = useSoft(); const c = d.by[n] ?? 0; const all = Object.values(d.by).reduce((a, b) => a + b, 0);
  return <View accessible accessibilityLabel={$t('app.shop.bar', '{n} stars: {c}').replace('{n}', n).replace('{c}', String(c))} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><Text style={{ color: C.ink, width: 14 }}>{n}</Text><View style={{ flex: 1, height: 8, borderRadius: 4, backgroundColor: soft }}><View style={{ width: `${all ? Math.round((c / all) * 100) : 0}%`, height: 8, borderRadius: 4, backgroundColor: C.violet }} /></View><Text style={[T.small, { minWidth: 28, textAlign: 'right' }]}>{num(c)}</Text></View>;
}

export function ShopCompare({ navigation }: any) {
  const on = usePart('compare'); const ids = useShop(s => s.compare); const { d, load, state } = useLoad(() => (ids.length > 1 && on ? shop.compare(ids) : Promise.resolve({ items: [], rows: [] })), [ids, on]); const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const drop = (id: string) => useShop.setState({ compare: ids.filter(x => x !== id) });
  const add = async (id: string) => { if (busy) return; setBusy(true); try { await putLine(id, null, 1); show($t('app.shop.added', 'Added to the cart')); } catch (e) { if (needsSize(e)) navigation.push('ShopProduct', { id }); else show(failed(e), 'err'); } finally { setBusy(false); } };
  const col = { width: 150 };
  if (!on || ids.length < 2) return <ShopPage><Header title={$t("app.screens.shop.Product.compare", "Compare")} /><LoadState empty={on ? $t('app.shop.compare_two', 'Pick two products first: open one and tap Compare.') : $t('app.shop.part_off', 'This part is turned off.')} {...(on ? nextStep({ route: 'ShopHome', title: $t('app.next.shop', 'Look in the shop') }) : {})} /></ShopPage>;
  return <ShopPage wide onRefresh={load} toast={toast}><Header title={$t('app.shop.compare_n', 'Compare {n}').replace('{n}', String(ids.length))} right={<CartButton navigation={navigation} />} />{state}<DuelDoor a={ids[0]} b={ids[1]} navigation={navigation} />
    {d ? <ScrollView horizontal showsHorizontalScrollIndicator={false}><Card><View style={{ flexDirection: 'row', gap: S.md }}>{d.items.map(p => <View key={p.id} style={[col, { gap: 6 }]}><Pressable onPress={() => navigation.push('ShopProduct', { id: p.id })} accessibilityRole="button" accessibilityLabel={p.name}><Pic uri={p.picture} kind={p.kind} size={150} /><Text numberOfLines={2} style={[bold(), { marginTop: 6 }]}>{p.name}</Text></Pressable><Price price={p.price} was={p.was} /><Text style={T.small}>{p.store.name}</Text>
      {canBuy(p) ? <Btn small title={$t("app.screens.shop.Product.add_to_cart", "Add to cart")} disabled={busy} onPress={() => add(p.id)} /> : null}<Chip label={$t("app.screens.shop.Product.take_out", "Take out")} onPress={() => drop(p.id)} /></View>)}</View>
      {d.rows.map(r => { const same = r.values.every(x => x === r.values[0]); return <View key={r.name} style={{ borderTopWidth: 1, borderTopColor: C.line, paddingVertical: S.sm, marginTop: S.sm }}><Text style={T.small}>{r.name}</Text><View style={{ flexDirection: 'row', gap: S.md }}>{r.values.map((x, i) => <Text key={i} style={[col, { color: C.ink, fontWeight: same ? '400' : '700' }]}>{x ?? $t('app.shop.unknown', 'Not given')}</Text>)}</View></View>; })}</Card></ScrollView> : null}
    <Text style={[T.small, gap]}>{$t("app.screens.shop.Product.bold_lines_are_where_they_differ", "Bold lines are where they differ.")}</Text></ShopPage>;
}

/** Flash sale (vl6, 19 Dec): time left, ticking each second, and pieces left. Shown only while the store's sale is on. */
function FlashLine({ f }: { f: { until: number; left: number } }) {
  const [now, setNow] = useState(Date.now()); useEffect(() => { const t = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(t); }, []);
  const ms = Math.max(0, f.until - now); const h = Math.floor(ms / 3_600_000), m = Math.floor(ms / 60_000) % 60, s = Math.floor(ms / 1000) % 60;
  const t = `${h ? `${h}:` : ''}${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
  return <Text accessibilityRole="timer" style={[T.small, { color: C.danger, fontWeight: '800' }]}>{ms ? $t('app.shop.flash_ends', 'Sale ends in {t} · {n} left').replace('{t}', t).replace('{n}', String(f.left)) : $t('app.shop.flash_over', 'Sale over')}</Text>;
}
