import { FriendPoints } from '../../shop/FriendPoints';
import { ShopMeMore } from '../../shop/MoreParts';
import { linkInk } from '../../lib/linkInk';
// The shop: my shops, my wishes, offers, points, and what a person wants to see (features.shop, OFF; every part has its own switch).
import { vsp } from '../../theme/tokens';
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../../theme/tokens';
import { Btn, Card, Chip, Choices, Header, LoadState, Row, ToggleRow, useToast } from '../../components/UI';
import { date, dateTime, inr, num } from '../../lib/locale';
import { confirm } from '../../lib/dialog';
import { askPlace } from '../../lib/placePerm';
import { call } from '../../lib/api';
import { t as $t, useSwitch } from '../../lib/config';
import { nextStep } from '../../lib/nextStep';
import { canBuy, kmText, minuteText, nextDay, notNow } from '../../shop/rules';
import { loadMine, shop, SWITCH, usePart, useShop } from '../../shop/api';
import type { Part, Repeat } from '../../shop/types';
import { CartButton, bold, failed, gap, head, keepCart, needsSize, Pic, putLine, rupees, ShopPage, toStore, useLoad, wrap } from './bits';

const Off = ({ title }: { title: string }) => <ShopPage><Header title={title} /><LoadState empty={$t('app.shop.part_off', 'This part is turned off.')} /></ShopPage>;

export function ShopMine({ navigation }: any) {
  const { d, load, state } = useLoad(() => shop.myShops(), []);
  return <ShopPage onRefresh={load}><Header title={$t("app.screens.shop.Mine.my_shops", "My shops")} sub={$t("app.screens.shop.Mine.where_you_ordered_before_or_that_you_fol", "Where you ordered before, or that you follow")} />{state}
    {d && !d.length ? <LoadState empty={$t('app.shop.no_shops', 'No shops here yet.')} {...nextStep({ route: 'ShopHome', title: $t('app.next.shop', 'Look in the shop') })} /> : null}
    {d?.length ? <Card style={{ paddingVertical: vsp(4) }}>{d.map(s => <Row key={s.id} icon="shop" title={s.name} sub={[s.open ? $t('app.shop.open', 'Open') : $t('app.shop.closed', 'Closed now'), s.km === null ? '' : kmText(s.km)].filter(Boolean).join(', ')} onPress={toStore(navigation, s.id)} />)}</Card> : null}</ShopPage>;
}

export function ShopWishes({ navigation }: any) {
  const on = usePart('wishes'), drop = usePart('priceDrop'); const { d, load, put, state } = useLoad(() => (on ? shop.wishes() : Promise.resolve([])), [on]); const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await fn(); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  if (!on) return <Off title={$t('app.shop.wishes', 'My wishes')} />;
  return <ShopPage bar onRefresh={load} toast={toast}><Header title={$t("app.screens.shop.Mine.my_wishes", "My wishes")} sub={drop ? $t('app.shop.drop_on', 'You are told when a price drops') : undefined} right={<CartButton navigation={navigation} />} />{state}<ShopMeMore show={show} wishes={(d ?? []).map(p => ({ id: p.id, name: p.name }))} />
    {d && !d.length ? <LoadState empty={$t('app.shop.no_wishes', 'Nothing here yet. Open a product and tap “Add to my wishes”.')} {...nextStep({ route: 'ShopHome', title: $t('app.next.shop', 'Look in the shop') })} /> : null}
    {d?.map(p => <Card holds key={p.id} style={{ marginBottom: S.sm }} onPress={() => navigation.navigate('ShopProduct', { id: p.id })}><View style={{ flexDirection: 'row', gap: S.md, alignItems: 'center' }}><Pic uri={p.picture} kind={p.kind} size={64} /><View style={{ flex: 1, minWidth: 0 }}><Text style={{ color: C.ink, fontWeight: '700' }}>{p.name}</Text><Text style={T.small}>{notNow(p, $t) ?? rupees(p.price)}</Text></View></View>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>{canBuy(p) ? <Chip label={$t("app.screens.shop.Mine.add_to_cart", "Add to cart")} onPress={() => run(async () => { try { await putLine(p.id, null, 1); show($t('app.shop.added', 'Added to the cart')); } catch (e) { if (!needsSize(e)) throw e; navigation.navigate('ShopProduct', { id: p.id }); } })} /> : null}<Chip label={$t("app.screens.shop.Mine.take_off", "Take off")} onPress={() => run(async () => { await shop.wish(p.id, false); put(d.filter(x => x.id !== p.id)); })} /></View></Card>)}</ShopPage>;
}

export function ShopOffers({ navigation }: any) {
  const on = usePart('offers'); const { d, load, state } = useLoad(() => (on ? shop.offers() : Promise.resolve([])), [on]); const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const take = async (code: string) => { if (busy) return; setBusy(true); try { keepCart(await shop.setCart({ offer: code })); navigation.navigate('ShopCart'); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const here = async (id: string) => {      // next phase #24 walk-and-unlock: the position goes once, to check the distance; it is not kept
    if (busy) return; setBusy(true);
    try { const L = require('expo-location'); if (!(await askPlace(L)).granted) { show($t("app.screens.shop.Mine.no_place", "Allow location to open this offer at the store."), 'err'); return; }
      const k = await L.getCurrentPositionAsync({ accuracy: L.Accuracy.High }); await call('POST', `/shop/offers/${id}/here`, { lat: k.coords.latitude, lng: k.coords.longitude });
      show($t("app.screens.shop.Mine.opened", "Offer opened. Use it here.")); load();
    } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  if (!on) return <Off title={$t('app.shop.offers', 'Offers near you')} />;
  return <ShopPage onRefresh={load} toast={toast}><Header title={$t("app.screens.shop.Mine.offers_near_you", "Offers near you")} right={<CartButton navigation={navigation} />} />{state}{d && !d.length ? <LoadState empty={$t('app.shop.no_offers', 'No offers for your place now.')} /> : null}
    {d?.length ? <Card style={{ paddingVertical: vsp(4) }}>{d.map(o => <Row key={o.id} icon="gift" title={o.code ?? o.name} sub={[o.code ? o.name : '', o.text, o.until ? $t('app.shop.until', 'Until {d}').replace('{d}', date(o.until)) : ''].filter(Boolean).join('. ')} right={o.arrive ? <Chip label={$t("app.screens.shop.Mine.here", "I'm here")} onPress={() => here(o.id)} /> : o.code ? <Chip label={$t("app.screens.shop.Mine.use", "Use")} onPress={() => take(o.code!)} /> : o.store && toStore(navigation, o.store.id) ? <Chip label={$t("app.screens.shop.Mine.open", "Open")} onPress={toStore(navigation, o.store!.id)} /> : undefined} />)}</Card> : null}
    <Text style={[T.small, gap]}>{$t("app.screens.shop.Mine.an_offer_shows_only_where_it_can_be_used", "An offer shows only where it can be used.")}</Text></ShopPage>;
}

export function ShopPoints({ navigation }: any) {
  const on = usePart('rewards'); const { d, load, state } = useLoad(() => (on ? shop.points() : Promise.resolve(null)), [on]);
  if (!on) return <Off title={$t('app.shop.points', 'My points')} />;
  return <ShopPage onRefresh={load}><Header title={d ? $t('app.shop.points_n', '{n} points').replace('{n}', num(d.points)) : $t('app.shop.points', 'My points')} sub={d?.endsAt ? $t('app.shop.points_end', 'They end on {d}').replace('{d}', date(d.endsAt)) : undefined} />{state}
    {d ? <>{d.worth !== null ? <Text style={{ color: C.ink, marginBottom: S.md }}>{$t('app.shop.points_now', 'Worth {p} now. Use them in your cart.').replace('{p}', inr(d.worth))}</Text> : null}
      {!d.lines.length ? <LoadState empty={$t('app.shop.no_points', 'No points yet. They come with your orders.')} {...nextStep({ route: 'ShopHome', title: $t('app.next.shop', 'Look in the shop') })} /> : <Card style={{ paddingVertical: vsp(4) }}>{d.lines.map(l => <Row key={l.id} title={l.name} sub={date(l.at)} right={<Text style={{ color: linkInk(), fontWeight: '700' }}>{l.points > 0 ? `+${num(l.points)}` : num(l.points)}</Text>} />)}</Card>}<UsePoints have={d.points} /><FriendPoints navigation={navigation} /></> : null}</ShopPage>;
}

/** Loyalty (shopLoyalty, OFF): spend points at a store that takes them; the store's one-use code is only for me. Hidden while the server says no. */
function UsePoints({ have }: { have: number }) {
  const { d } = useLoad(() => shop.pointStores().catch(() => null), []); const [got, setGot] = useState<{ code: string; amount: number } | null>(null); const { toast, show } = useToast();
  if (!d || !d.stores.length || have <= 0) return null;
  const use = async (id: string) => { try { const r = await shop.spendPoints(id, have); setGot(r); } catch (e: any) { show(e?.message || $t('app.shop.points_fail', "Couldn't use the points"), 'err'); } };
  return <Card style={{ marginTop: S.md }}>{toast}<Text style={{ color: C.ink, fontWeight: '700', marginBottom: S.sm }}>{$t('app.shop.points_use', 'Use my points')}</Text>
    {got ? <Text selectable style={{ color: C.ink }}>{$t('app.shop.points_code', 'Your code {c} takes {p} off at this store.').replace('{c}', got.code).replace('{p}', inr(got.amount))}</Text>
      : d.stores.map(st => <Row key={st.id} title={st.name} sub={$t('app.shop.points_are', '{n} points = {p}').replace('{n}', num(have)).replace('{p}', inr(have * d.worth))} right={<Btn small title={$t('app.shop.points_get', 'Get code')} onPress={() => use(st.id)} />} />)}</Card>;
}

const NAMES = (): [Part, string][] => [['cartRemind', $t('app.shop.s_cart_remind', 'Remind me once about a waiting cart')], ['near', $t('app.shop.s_near', 'Shops near me')], ['offers', $t('app.shop.s_offers', 'Offers')], ['wishes', $t('app.shop.s_wishes', 'My wishes')], ['priceDrop', $t('app.shop.s_drop', 'Tell me when a price drops')], ['back', $t('app.shop.s_back', 'Tell me when something is back')], ['ask', $t('app.shop.s_ask', 'Ask me for a review')], ['compare', $t('app.shop.s_compare', 'Compare products')], ['rewards', $t('app.shop.s_points', 'My points')], ['games', $t('app.shop.s_games', 'Games while I wait')], ['videos', $t('app.shop.s_videos', 'Products in videos and posts')], ['raji', $t('app.shop.s_raji', 'RAJI in the shop')]];
function PartLine({ p, name, busy, onSet }: { p: Part; name: string; busy: boolean; onSet: (on: boolean) => void }) {
  const on = useSwitch(SWITCH[p]); const mine = useShop(s => s.mine?.parts[p]); if (!on || !mine?.allowed) return null;
  return <ToggleRow label={name} value={mine.on} onChange={v => { if (!busy) onSet(v); }} />;
}
/** Only the parts admin has on are listed. Search, cart, my orders and help can't be taken away. */
export function ShopSettings({ navigation }: any) {
  const mine = useShop(s => s.mine); const { toast, show } = useToast(); const [busy, setBusy] = useState(false); const [none, setNone] = useState(false);
  React.useEffect(() => { let on = true; loadMine().then(() => { if (on) setNone(!useShop.getState().mine); }); return () => { on = false; }; }, []);
  const brands = useSwitch('shopBrands'); const set = async (b: Parameters<typeof shop.setMe>[0]) => { if (busy) return; setBusy(true); try { useShop.setState({ mine: await shop.setMe(b) }); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  return <ShopPage toast={toast}><Header title={$t("app.screens.shop.Mine.what_i_want_to_see", "What I want to see")} sub={$t("app.screens.shop.Mine.change_it_any_time", "Change it any time")} />
    <Card><Text style={{ color: C.ink, fontWeight: '700' }}>{$t("app.screens.shop.Mine.always_here", "Always here")}</Text><Text style={T.small}>{$t("app.screens.shop.Mine.search_prices_cart_my_orders_bills_help_", "Search, prices, cart, my orders, bills, help and money back")}</Text></Card>
    {!mine ? <LoadState loading={!none} err={none ? failed(null) : null} onRetry={() => { setNone(false); loadMine().then(() => setNone(!useShop.getState().mine)); }} /> : <>
      <Text style={head()}>{$t("app.screens.shop.Mine.look", "Look")}</Text><Card><ToggleRow label={$t("app.screens.shop.Mine.simple_shop", "Simple shop")} value={mine.simple} onChange={simple => set({ simple })} /><Text style={T.small}>{$t("app.screens.shop.Mine.only_search_my_shops_and_my_orders_turn_", "Only search, my shops and my orders. Turn it off to see more products on the first page.")}</Text></Card>
      <Text style={head()}>{$t("app.screens.shop.Mine.add_if_you_like", "Add if you like")}</Text><Card>{NAMES().map(([p, n]) => <PartLine key={p} p={p} name={n} busy={busy} onSet={on => set({ parts: { [p]: on } })} />)}{!NAMES().some(([p]) => mine.parts[p]?.allowed) ? <Text style={T.small}>{$t("app.screens.shop.Mine.nothing_to_add_yet", "Nothing to add yet.")}</Text> : null}</Card>
      <Card style={{ marginTop: S.lg, paddingVertical: vsp(4) }}><Row icon="image" title={$t('app.shop.ban.choice', 'Banners in the shop')} onPress={() => navigation.navigate('ShopBannerChoice')} /></Card></>}
    {brands ? <Card style={{ ...gap, paddingVertical: vsp(4) }}><Row icon="star" title={$t('app.shop.brands', 'Brands')} sub={$t('app.shop.brands_mine', 'What I want to see of brands')} onPress={() => navigation.navigate('ShopBrandChoice')} /></Card> : null}
  </ShopPage>;
}

const DAYS = (): [number, string][] => [[0, $t('app.shop.mon', 'Mon')], [1, $t('app.shop.tue', 'Tue')], [2, $t('app.shop.wed', 'Wed')], [3, $t('app.shop.thu', 'Thu')], [4, $t('app.shop.fri', 'Fri')], [5, $t('app.shop.sat', 'Sat')], [6, $t('app.shop.sun', 'Sun')]];
const TIMES = [360, 420, 480, 600, 1020, 1140];
/** Milk every morning, vegetables every Saturday: the same order again. Each time is a new order with that day's price; a higher price is asked first. */
export function ShopRepeats({ route, navigation }: any) {
  const on = useSwitch('shopRepeat'); const start = route?.params?.lines as Repeat['lines'] | undefined; const asked = String(route?.params?.service ?? 'standard'); const service = asked === 'courier' ? 'standard' : asked; const { d, load, state } = useLoad(() => shop.repeats(), []); const { toast, show } = useToast();
  const [make, setMake] = useState(!!start?.length); const [every, setEvery] = useState<'day' | 'week'>('day'); const [days, setDays] = useState<number[]>(() => [nextDay(Date.now())]); const [minute, setMinute] = useState(420); const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await fn(); await load(); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const save = () => run(async () => { const c = await shop.cart(); if (!c.address) throw new Error($t('app.shop.need_address', 'Add an address first')); await shop.addRepeat({ lines: (start ?? []).map(l => ({ productId: l.productId, variantId: l.variantId, qty: l.qty })), every, days: every === 'week' ? [...days].sort() : [], minute, addressId: c.address.id, service }); setMake(false); show($t('app.shop.repeat_ok', 'It will come again as you chose')); });
  // The price went up since the last yes: the new one is shown and asked, never taken by itself.
  const goOn = async (r: Repeat) => { try { await shop.setRepeat(r.id, 'on'); } catch (e: any) { const x = e?.body?.detail; if (e?.status !== 409 || x?.code !== 'changed') throw e;
    const now = (x.lines ?? []).map((l: { productId: string; price: number }) => `${r.lines.find(y => y.productId === l.productId)?.name ?? ''}: ${inr(l.price)}`).join('\n');
    if (await confirm({ title: $t('app.shop.dearer_q', 'The price went up. Go on?'), message: now, ok: $t('app.shop.go_on', 'Go on') })) await shop.setRepeat(r.id, 'on', true); } };
  const when = (r: Repeat) => `${r.every === 'day' ? $t('app.shop.every_day', 'Every day') : r.days.map(x => DAYS()[x]?.[1]).filter(Boolean).join(', ')}, ${minuteText(r.minute)}`;
  return <ShopPage kept onRefresh={load} toast={toast}><Header title={$t('app.shop.repeats', 'Comes again')} sub={$t('app.shop.repeats_sub', 'You can stop it any time')} />
    {on && make && start?.length ? <Card style={{ marginBottom: S.md }}><Text style={bold()}>{start.map(l => `${l.name} × ${l.qty}`).join(', ')}</Text>
      <View style={gap}><Choices value={every} onChange={setEvery} options={[{ key: 'day', label: $t('app.shop.every_day', 'Every day') }, { key: 'week', label: $t('app.shop.some_days', 'On some days') }]} /></View>
      {every === 'week' ? <View style={[wrap, gap]}>{DAYS().map(([k, l]) => <Chip key={k} label={l} active={days.includes(k)} onPress={() => setDays(x => (x.includes(k) ? x.filter(y => y !== k) : [...x, k]))} />)}</View> : null}
      <View style={[wrap, gap]}>{TIMES.map(m => <Chip key={m} label={minuteText(m)} active={minute === m} onPress={() => setMinute(m)} />)}</View>
      <Text style={[T.small, gap]}>{$t('app.shop.repeat_note', 'Each time is a new order with the price of that day. If the price went up, you are asked first.')}</Text>
      <View style={[wrap, gap]}><Btn small title={$t('app.shop.repeat_start', 'Start')} disabled={busy || (every === 'week' && !days.length)} onPress={save} /><Btn small kind="ghost" title={$t('app.shop.not_now', 'Not now')} onPress={() => navigation.goBack()} /></View></Card> : null}
    {state}{d && !d.length && !make ? <LoadState empty={$t('app.shop.no_repeats', 'Nothing comes again yet. Open an order and tap “Every day or week”.')} {...nextStep({ route: 'ShopOrders', title: $t('app.next.orders', 'My orders') })} /> : null}
    {d?.filter(r => r.state !== 'ended').map(r => <Card key={r.id} style={{ marginBottom: S.sm }}><Text style={bold()}>{r.lines.map(l => `${l.name} × ${l.qty}`).join(', ')}</Text><Text style={T.small}>{when(r)}</Text><Text style={T.small}>{r.state === 'paused' ? $t('app.shop.paused', 'Paused') : r.nextAt ? $t('app.shop.next', 'Next: {d}').replace('{d}', dateTime(r.nextAt)) : ''}</Text>
      <View style={[wrap, gap]}>{r.state === 'on' ? <Chip label={$t('app.shop.pause', 'Pause')} onPress={() => run(() => shop.setRepeat(r.id, 'paused'))} /> : on ? <Chip label={$t('app.shop.go_on', 'Go on')} onPress={() => run(() => goOn(r))} /> : null}
        <Chip label={$t('app.shop.stop', 'Stop it')} onPress={() => run(async () => { if (await confirm({ title: $t('app.shop.stop_q', 'Stop this order for good?'), ok: $t('app.shop.stop', 'Stop it'), destructive: true })) await shop.dropRepeat(r.id); })} /></View></Card>)}
  </ShopPage>;
}
