import { withParams } from '../components/RouteGuard';
import { StoreMore } from './MoreParts';
import { StarsDoor } from './StoreRatings';
import { HourDoor, WindowDoor } from '../components/engines/live27/shop';
import { SmallPic } from '../components/SmallPic';
// A store as people see it: what it sells, when it is open, how to reach it (server: GET /shop/stores/{id}, /shop/search?store=).
import { StoreExtras } from './NextShop';
import { moduleOfStore, TourSpot, useTourModule } from '../components/Tour';
import { ShopBar } from '../screens/shop/ShopBar';
import { vsp } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { Image, Linking, Pressable, Text, View } from 'react-native';
import QRCode from 'react-native-qrcode-svg';
import * as Clipboard from 'expo-clipboard';
import { MapPreview } from '../components/LocationPicker';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Section, useToast } from '../components/UI';
import { call, online } from '../lib/api';
import { t as $t, useFeature, useSwitch } from '../lib/config';
import { confirm } from '../lib/dialog';
import { inr } from '../lib/locale';
import { showUrl } from '../lib/showUrl';
import { twoLines } from '../lib/tall';
import { C, R, S, T } from '../theme/tokens';
import { ShopBanners } from './Banners';
import { StoreGallery, StoreStars } from './StorePlace';
import { useCameFrom } from './StoreFrom';
import { keep } from './storeApi';
import { DAYWORD } from './StoreOpen';
import { Off, Pic, Wait, failed, useLoad, wrap, goTo } from './storeKit';
import { StoreLicences } from '../catering/kit';      // licence badges + admin footer (owner 28 Dec), only while `catering` is on
import { hostOf, hourLines } from './storeRules';
import { vegs } from './FoodFind';
import type { Veg } from './rules';
import type { Hours } from './storeTypes';

const K = 'app.shop.store.';

type Seen = { id: string; name: string; open: boolean; until: string | null; km: number | null; lat: number | null; lng: number | null; kind: string | null; logo: string | null; banner: string | null; about: string; address: string; town: string; hours: Hours; /** shopDays (OFF): the next two weeks */ special?: { date: string; name: string; closed: boolean; hours: string[][]; notice: string }[]; products: number; /** shopFoodFind (OFF) */ cuisines?: string[]; /** shopStoreStars, shopGallery (OFF) */ stars?: { stars: number; count: number }; gallery?: string[]; chat: string; ways: { id: string; name: string; note: string | null; open: boolean }[]; siteUrl?: string | null; appUrl?: string | null };
type Card1 = { id: string; name: string; price: number; was: number | null; picture: string | null; unit?: string; section?: string | null; veg?: 'veg' | 'egg' | 'nonveg' | null };
export const storeLink = (id: string, door?: 'qr' | 'web') => `loopvib://open/ShopStorePage?id=${encodeURIComponent(id)}${door ? `&door=${door}` : ''}`;

function ShopStorePagePage({ navigation, route }: any) {
  const together = useSwitch('shopGroupCart'), from = useSwitch('leadDoors'); useCameFrom(route?.params?.id, route?.params?.door);
  const id = String(route?.params?.id ?? ''), on = useSwitch('shop'), cook = useSwitch('shopCookFor'), book = useSwitch('shopBookings'), dine = useSwitch('dineIn'); const s = useLoad<Seen>(id && on ? () => keep.seen(id) : null, [id, on]); const [q, setQ] = useState(''), [ask, setAsk] = useState(''), [more, setMore] = useState<Card1[]>([]), [next, setNext] = useState<string | null>(null), [busy, setBusy] = useState(false), [code, setCode] = useState(false); const { toast, show } = useToast(); const finding = useSwitch('shopFoodFind'), [veg, setVeg] = useState<Veg | null>(null);
  useEffect(() => { const t = setTimeout(() => setAsk(q.trim()), 350); return () => clearTimeout(t); }, [q]); const find = (cursor?: string | null) => call<{ items: Card1[]; total: number; next: string | null }>('GET', `/shop/search?store=${encodeURIComponent(id)}${ask ? `&q=${encodeURIComponent(ask)}` : ''}${finding && veg ? `&veg=${veg}` : ''}${cursor ? `&cursor=${encodeURIComponent(cursor)}` : ''}`);
  const compact = useFeature('lookCompact');      // the shop's own bar with cart and orders, only in the compact look (OFF = today)
  useTourModule(route?.name ?? null, moduleOfStore(s.v?.kind));      // a food or daily-needs store shows the Food or Quick store tour (appTour, OFF)
  const p = useLoad(id && on ? () => find() : null, [id, on, ask, veg, finding]); useEffect(() => { setMore([]); setNext(p.v?.next ?? null); }, [p.v]); if (!on) return <Off title={$t(K + 'store', 'Store')} />;
  const v = s.v, items = [...(p.v?.items ?? []), ...more]; const chat = async () => { if (busy) return; setBusy(true); try { const r = await call<{ convId: string }>('POST', `/shop/stores/${encodeURIComponent(id)}/chat`, {}); navigation.navigate('ChatRoom', { id: r.convId }); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const out = async (url: string) => { if (await confirm({ title: $t(K + 'p_out_t', 'Open {host}?').replace('{host}', hostOf(url)), message: $t(K + 'p_out_m', 'This is the store’s own page. Orders and payments there are not with LoopVib.'), ok: $t(K + 'p_out_ok', 'Open') })) Linking.openURL(url).catch(() => show($t(K + 'failed', "That didn't work. Try again."), 'err')); };
  return <View style={{ flex: 1 }}><Screen><Header title={v?.name ?? $t(K + 'store', 'Store')} sub={v ? [v.open ? v.until === '24:00' ? $t(K + 'p_midnight', 'Open until midnight') : v.until ? $t(K + 'p_open_until', 'Open until {t}').replace('{t}', v.until) : $t(K + 'p_open', 'Open') : v.until ? $t(K + 'p_opens', 'Closed, opens at {t}').replace('{t}', v.until) : $t(K + 'p_closed', 'Closed now'), v.town, v.km != null ? `${v.km} km` : ''].filter(Boolean).join(', ') : undefined} /><Wait v={v} err={s.err} load={s.load} />{v ? <>
    {v.banner ? <Image source={{ uri: showUrl(v.banner) ?? v.banner }} style={{ width: '100%', aspectRatio: 3, borderRadius: R.lg, backgroundColor: C.violetSoft, marginBottom: S.md }} accessible={false} /> : null}
    <View style={{ flexDirection: 'row', gap: S.md, alignItems: 'center' }}>{v.logo ? <Pic uri={v.logo} size={64} /> : null}<View style={[wrap, { flex: 1 }]}><Btn small icon="chat" title={$t(K + 'p_chat', 'Write to them')} disabled={busy} onPress={chat} /><Btn small kind="ghost" icon="user" title={$t(K + 'p_who', 'Posts and videos')} onPress={() => navigation.navigate('CreatorProfile', { id: v.chat })} /></View></View>
    <WindowDoor store={id} some={items.length > 0} navigation={navigation} />
    <StoreStars stars={v.stars} />
    {v.about ? <Text style={[T.body, { marginTop: S.md }]}>{v.about}</Text> : null}
    <StoreGallery items={v.gallery} name={v.name} />
    <StoreLicences id={id} />
    {together && v.open !== undefined ? <Card style={{ marginTop: S.md }}><Row icon="users" title={$t('app.own.p.together', 'Order together')} sub={$t('app.own.p.together_sub', 'Everyone adds their own, one person orders')} onPress={() => navigation.navigate('OwnTogether', { storeId: id, storeName: v.name })} /></Card> : null}
    {book && v.open !== undefined ? <Card style={{ marginTop: S.md }}><Row icon="calendar" title={dine && /food|restaurant|cafe|bakery|kitchen/i.test(v.kind ?? '') ? $t(K + 'p_table', 'Book a table') : $t('app.shop.book', 'Book a visit')} onPress={() => navigation.navigate('ShopBook', { storeId: id })} /></Card> : null}
    {v.cuisines?.length ? <Text style={[T.small, { marginTop: S.sm }]}>{v.cuisines.join(', ')}</Text> : null}
    {finding && (veg || items.some(x => x.veg)) ? <View style={[wrap, { marginTop: S.md }]}>{vegs().map(([k, l]) => <Chip key={k} label={l} active={veg === k} onPress={() => setVeg(veg === k ? null : k)} />)}</View> : null}
    {v.products > 6 || ask ? <TourSpot id={moduleOfStore(v.kind) === 'quickstore' ? 'quickstore.search' : 'food.search'}><View style={{ marginTop: S.md }}><Field label={$t(K + 'find_product', 'Find a product')} value={q} onChangeText={setQ} /></View></TourSpot> : null}
    <Section title={$t(K + 'products', 'Products')}><LoadState loading={!p.v && !p.err} err={p.err} onRetry={p.load} offline={!online()} empty={p.v && !items.length ? ask || veg ? $t(K + 'p_none_q', 'Nothing found here.') : $t(K + 'p_none', 'Nothing for sale yet.') : null} />
      {(() => { const secs = [...new Set(items.map(x => x.section ?? ''))]; const grid = (xs: typeof items) => <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{xs.map(x => <Pressable key={x.id} accessibilityRole="button" accessibilityLabel={`${x.name}, ${inr(x.price)}`} onPress={() => goTo(navigation, 'ShopProduct', { id: x.id })} style={{ flexGrow: 1, flexBasis: 150, maxWidth: 260, borderRadius: R.lg, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line, overflow: 'hidden' }}>
        {x.picture ? <SmallPic uri={showUrl(x.picture) ?? x.picture} side={180} style={{ width: '100%', aspectRatio: 1, backgroundColor: C.violetSoft }} /> : <View style={{ width: '100%', aspectRatio: 1, backgroundColor: C.violetSoft, alignItems: 'center', justifyContent: 'center' }}><Pic size={64} /></View>}<View style={{ padding: S.md }}>{x.veg ? <View accessibilityLabel={x.veg === 'veg' ? 'Vegetarian' : x.veg === 'egg' ? 'Has egg' : 'Non-vegetarian'} style={{ width: 12, height: 12, borderRadius: 2, borderWidth: 1.5, borderColor: x.veg === 'veg' ? C.money : x.veg === 'egg' ? C.warn : C.danger, alignItems: 'center', justifyContent: 'center', marginBottom: 4 }}><View style={{ width: 6, height: 6, borderRadius: 3, backgroundColor: x.veg === 'veg' ? C.money : x.veg === 'egg' ? C.warn : C.danger }} /></View> : null}<Text style={[T.body, twoLines(T.body.fontSize)]} numberOfLines={2}>{x.name}</Text><Text style={[T.h3, { marginTop: 2 }]}>{inr(x.price)}{x.was ? <Text style={[T.small, { textDecorationLine: 'line-through' }]}>{'  '}{inr(x.was)}</Text> : null}</Text></View></Pressable>)}</View>; return secs.length > 1 || secs[0] ? secs.map(sec => <View key={sec} style={{ marginTop: S.sm }}><Text accessibilityRole="header" style={[T.h3, { marginBottom: S.xs }]}>{sec || $t(K + 'p_more', 'More')}</Text>{grid(items.filter(x => (x.section ?? '') === sec))}</View>) : grid(items); })()}
      {next ? <View style={{ alignItems: 'flex-start', marginTop: S.md }}><Chip label={$t(K + 'more', 'Show more')} onPress={() => find(next).then(r => { setMore(m => [...m, ...r.items]); setNext(r.next); }).catch(e => show(failed(e), 'err'))} /></View> : null}</Section>
    {v.siteUrl || v.appUrl ? <Section title={$t(K + 'p_own', 'Their own pages')}><Card>{v.siteUrl ? <Row icon="globe" title={hostOf(v.siteUrl)} sub={$t(K + 'p_site', 'Website')} onPress={() => out(v.siteUrl!)} /> : null}{v.appUrl ? <Row icon="link" title={hostOf(v.appUrl)} sub={$t(K + 'p_app', 'App')} onPress={() => out(v.appUrl!)} /> : null}</Card></Section> : null}
    <Section title={$t(K + 'p_where', 'Where and when')}><Card>{v.address ? <Text style={T.body}>{v.address}</Text> : null}{v.lat != null && v.lng != null ? <View style={{ marginVertical: S.md }}><MapPreview lat={v.lat} lng={v.lng} name={v.name} /></View> : null}{v.special?.map(d => <View key={d.date} style={{ paddingVertical: vsp(3) }}><Text style={[T.small, { fontWeight: '700' }]}>{[d.date, d.name, d.closed ? $t(K + 'closed', 'Closed') : d.hours.map(h => h.join(' - ')).join(', ')].filter(Boolean).join(', ')}</Text>{d.notice ? <Text style={T.small}>{d.notice}</Text> : null}</View>)}{hourLines(v.hours ?? {}).map(h => <View key={h.days.join()} style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.md, paddingVertical: vsp(3) }}><Text style={T.small}>{DAYWORD(h.days)}</Text><Text style={[T.small, { color: C.ink }]}>{h.times}</Text></View>)}</Card></Section>
    <StarsDoor id={id} name={v.name} navigation={navigation} />
    <HourDoor store={id} items={items} navigation={navigation} />
    <StoreExtras id={id} navigation={navigation} show={show} products={items.map(x => ({ id: x.id, name: x.name }))} />
    {cook && /grocery|supermarket|kirana|food/i.test(v.kind ?? '') ? <Card style={{ marginTop: S.md }}><Row icon="book" title={$t('app.shop.Cook.title', 'What will you cook?')} sub={$t('app.shop.Cook.sub', 'A dish for so many people, into the cart')} onPress={() => navigation.navigate('ShopCook', { storeId: id })} /></Card> : null}
    <StoreMore id={id} show={show} products={items.map(x => ({ id: x.id, name: x.name }))} />
    <ShopBanners page="store" />
    <Section title={$t(K + 'p_share', 'Share this store')}><Card>{code ? <View style={{ alignItems: 'center' }} accessible accessibilityLabel={$t(K + 'p_qr', 'Code of this store')}><View style={{ backgroundColor: '#FFFFFF', padding: S.lg, borderRadius: R.lg }}><QRCode value={storeLink(id, from ? 'qr' : undefined)} size={180} color="#0E1838" backgroundColor="#FFFFFF" /></View><Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'p_qr_note', 'Scan it with the camera of a phone that has LoopVib.')}</Text></View> : null}<View style={[wrap, code ? { marginTop: S.md } : null]}>{code ? null : <Btn small kind="ghost" title={$t(K + 'p_code', 'Show the code')} onPress={() => setCode(true)} />}<Btn small kind="ghost" icon="copy" title={$t(K + 'p_copy', 'Copy the link')} onPress={() => Clipboard.setStringAsync(storeLink(id, from ? 'web' : undefined)).then(() => show($t(K + 'p_copied', 'Link copied')))} /></View></Card></Section></> : null}<StoreLicences id={id} footer />{compact ? <View style={{ height: 84 }} /> : null}</Screen>{compact ? <ShopBar tour={moduleOfStore(v?.kind)} /> : null}{toast}</View>;
}
/** Opened without its item (an old link): a plain sentence instead of an empty page. */
export const ShopStorePage = withParams(ShopStorePagePage, ['id'], 'Store');
