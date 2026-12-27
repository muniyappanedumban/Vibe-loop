// What will you cook, and for how many (features.shopCookFor, OFF; server shop_cooking.py). The dishes are My Day's checked recipes. The server says which product of a store near fits;
// only an exact one is ticked here, the buyer decides, and it goes into the shop's own cart. Nothing is ordered on this page.
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { Btn, Chip, Header, LoadState, Row, useToast } from '../../components/UI';
import { Card } from '../../components/CompactCard';
import { call } from '../../lib/api';
import { t as $t, useSwitch } from '../../lib/config';
import { ingredientLine } from '../../lib/myDayRecipes';
import { shop } from '../../shop/api';
import { amountOf, startOf, type CookStore, type Took } from '../../shop/cookRules';
import { kmText } from '../../shop/rules';
import { CountStep, KindTiles } from '../../shop/ShopLook';
import { S, T } from '../../theme/tokens';
import { dietWord } from '../MyDayRecipes';
import { bold, CartButton, failed, gap, head, keepCart, Pic, rupees, ShopPage, useLoad, wrap } from './bits';

const K = 'app.shop.Cook.', e = encodeURIComponent, FAST = [2, 4, 10, 20, 50];
type Card_ = { slug: string; title: string; diet: string; minutes: number; checkedBy: { name: string; role: string } };
type Dish = Card_ & { people: number; address: boolean; parts: { name: string; qty?: number | null; unit?: string | null; home: boolean }[]; stores: CookStore[] };
const mins = (n: number) => $t(K + 'minutes', '{n} minutes').replace('{n}', String(n)), about = (x: Card_) => [dietWord(x.diet), mins(x.minutes)].join(', ');

export function ShopCook({ navigation, route }: any) {
  const on = useSwitch('shop'), part = useSwitch('shopCookFor'), only: string | undefined = route?.params?.storeId; const [slug, setSlug] = useState<string | null>(route?.params?.slug ?? null); const [people, setPeople] = useState(4);
  const title = $t(K + 'title', 'What will you cook?');
  if (!on || !part) return <ShopPage><Header title={title} /><LoadState empty={$t('app.shop.part_off', 'This part is turned off.')} /></ShopPage>;
  return <Dishes {...{ navigation, only, slug, setSlug, people, setPeople, title }} />;
}

function Dishes({ navigation, only, slug, setSlug, people, setPeople, title }: { navigation: any; only?: string; slug: string | null; setSlug: (s: string) => void; people: number; setPeople: (n: number) => void; title: string }) {
  const { toast, show } = useToast(); const { d, load, state } = useLoad(() => call<{ items: Card_[]; most: number }>('GET', '/shop/cook'), []); const most = d?.most ?? 50;
  const step = (n: number) => setPeople(Math.max(1, Math.min(most, n))), less = $t(K + 'less', 'One less'), more = $t(K + 'more', 'One more');
  return <ShopPage onRefresh={load} toast={toast}><Header title={title} right={<CartButton navigation={navigation} />} />
    <Card><Text style={T.h3} accessibilityRole="header">{$t(K + 'people', 'How many people eat?')}</Text>
      <View style={gap}><CountStep value={people} least={1} most={most} less={less} more={more} onChange={step}><View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md }}><Btn small kind="ghost" title={less} disabled={people <= 1} onPress={() => step(people - 1)} /><Text style={T.h3} accessibilityLiveRegion="polite">{people}</Text><Btn small kind="ghost" title={more} disabled={people >= most} onPress={() => step(people + 1)} /></View></CountStep></View>
      <View style={[wrap, gap]}>{FAST.filter(n => n <= most).map(n => <Chip key={n} label={String(n)} active={n === people} onPress={() => step(n)} />)}</View></Card>
    <Text style={head()} accessibilityRole="header">{$t(K + 'dish', 'Choose a dish')}</Text>{state}
    {d && !d.items.length ? <LoadState empty={$t(K + 'none', 'No dishes yet. Each one is checked by a named person before it is shown.')} /> : null}
    {d?.items.length ? <KindTiles kinds={d.items.map(x => ({ id: x.slug, name: x.title, note: about(x) }))} value={slug} icon="book" onPick={setSlug}><Card>{d.items.map(x => <Row key={x.slug} icon={x.slug === slug ? 'check' : 'book'} title={x.title} sub={about(x)} onPress={() => setSlug(x.slug)} />)}</Card></KindTiles> : null}
    {slug ? <Needs {...{ navigation, slug, people, only, show }} /> : null}</ShopPage>;
}

function Needs({ navigation, slug, people, only, show }: { navigation: any; slug: string; people: number; only?: string; show: (m: string, k?: any) => void }) {
  const [n, setN] = useState(people); useEffect(() => { const t = setTimeout(() => setN(people), 350); return () => clearTimeout(t); }, [people]);      // asked once, when the tapping stops
  const { d, load, state } = useLoad(() => call<Dish>('GET', `/shop/cook/${e(slug)}?people=${n}${only ? `&storeId=${e(only)}` : ''}`), [slug, n, only]);
  const [sid, setSid] = useState<string | null>(null), [took, setTook] = useState<Took>({}), [busy, setBusy] = useState(false), now = useRef(false); const s = d?.stores.find(x => x.id === sid) ?? d?.stores[0];
  useEffect(() => { setTook(s ? startOf(s) : {}); }, [s]);
  if (!d || d.slug !== slug) return <View style={gap}>{state}</View>;
  const put = (k: number, v: Partial<Took[number]>) => setTook({ ...took, [k]: { ...took[k], ...v } }); const a = s ? amountOf(s, took) : { n: 0, sum: 0 }; const fresh = d.people === people && !state;
  const add = async () => { if (now.current || !s) return; now.current = true; setBusy(true); try { await call('POST', `/shop/cook/${e(slug)}/cart`, { storeId: s.id, lines: s.lines.filter(l => took[l.part]?.on).map(l => ({ productId: l.productId, variantId: l.variantId, qty: took[l.part].qty })) }); shop.cart().then(keepCart).catch(() => {}); navigation.navigate('ShopCart'); } catch (x) { show(failed(x), 'err'); load(); } now.current = false; setBusy(false); };
  return <><Text style={head()} accessibilityRole="header">{$t(K + 'needs', '{dish} for {n}').replace('{dish}', d.title).replace('{n}', String(d.people))}</Text>
    <Text style={T.small}>{$t('app.screens.MyDayRecipes.checked_by', 'Checked by {name}').replace('{name}', d.checkedBy.role ? `${d.checkedBy.name}, ${d.checkedBy.role}` : d.checkedBy.name)}</Text>
    {d.stores.length > 1 ? <View style={[wrap, gap]}>{d.stores.map(x => <Chip key={x.id} label={`${x.name}, ${$t(K + 'has', '{a} of {b}').replace('{a}', String(x.found)).replace('{b}', String(x.of))}`} active={x.id === s?.id} onPress={() => setSid(x.id)} />)}</View> : null}
    {s ? <Text style={[T.body, gap]}>{[s.name, s.open ? $t('app.shop.open', 'Open') : $t('app.shop.closed', 'Closed now'), s.km === null ? '' : kmText(s.km)].filter(Boolean).join(', ')}</Text> : <View style={gap}><Text style={T.body}>{!d.address && !only ? $t(K + 'no_address', 'Add your address first, then stores near you are shown.') : $t(K + 'no_store', 'No store near you sells these things here now.')}</Text>{!d.address && !only ? <Btn small title={$t(K + 'to_cart', 'Open the cart')} style={{ alignSelf: 'flex-start', marginTop: S.sm }} onPress={() => navigation.navigate('ShopCart')} /> : null}</View>}
    {d.parts.map((x, k) => { const l = s?.lines.find(y => y.part === k), t = took[k]; return <Card key={k} style={gap}><Text style={bold()}>{ingredientLine(x)}</Text>
      {x.home ? <Text style={T.small}>{$t(K + 'home', 'From home')}</Text> : !l ? s ? <Text style={T.small}>{$t(K + 'not_here', 'Not in this store')}</Text> : null : <>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, marginTop: S.sm }}><Pic uri={l.picture} size={52} name={l.name} /><View style={{ flex: 1 }}><Text style={T.body}>{[l.name, l.size].filter(Boolean).join(', ')}</Text><Text style={T.small}>{rupees(l.price)}</Text></View></View>
        {!l.exact ? <Text style={T.small}>{$t(K + 'close', 'Not exactly the same. Take it only if it is right for you.')}</Text> : null}{!l.sized ? <Text style={T.small}>{$t(K + 'size', 'Look at the size of the pack and choose how many.')}</Text> : null}{l.short ? <Text style={T.small}>{$t(K + 'short', 'The store has fewer than you need.')}</Text> : null}
        <View style={[wrap, { alignItems: 'center', marginTop: S.sm }]}><Chip label={t?.on ? $t(K + 'taken', 'I take it') : $t(K + 'take', 'Take it')} active={!!t?.on} onPress={() => put(k, { on: !t?.on, qty: t?.qty ?? l.qty })} />
          {t?.on ? <CountStep value={t.qty} least={1} most={l.most} less={$t(K + 'less', 'One less')} more={$t(K + 'more', 'One more')} onChange={q => put(k, { qty: q })}><View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><Btn small kind="ghost" title={$t(K + 'less', 'One less')} disabled={t.qty <= 1} onPress={() => put(k, { qty: t.qty - 1 })} /><Text style={T.h3} accessibilityLiveRegion="polite">{t.qty}</Text><Btn small kind="ghost" title={$t(K + 'more', 'One more')} disabled={t.qty >= l.most} onPress={() => put(k, { qty: t.qty + 1 })} /></View></CountStep> : null}</View></>}</Card>; })}
    {s ? <View style={gap}><Btn icon="shop" title={a.n ? $t(K + 'add', 'Put {n} things in the cart, {a}').replace('{n}', String(a.n)).replace('{a}', rupees(a.sum)) : $t(K + 'choose', 'Choose what you need')} disabled={busy || !a.n || !fresh} onPress={add} />
      <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'note', 'What is in your cart already counts. The cart shows the exact price and the delivery. Nothing is ordered yet.')}</Text></View> : null}</>;
}
