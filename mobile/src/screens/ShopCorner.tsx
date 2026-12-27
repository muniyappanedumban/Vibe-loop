// A creator's corner in the shop (server: backend/app/shop_creators.py; switches shop + shopCreators, shopPosts; all OFF): own products and picks from other stores.
// ShownBy is drawn on the product page: who shows this product, and "add to my picks" where the store allows it.
import { useEditGuard } from '../lib/unsaved';
import { useScreenKey } from '../lib/usePulled';
import React, { useCallback, useEffect, useState } from 'react';
import { Image, Pressable, ScrollView, Text, View } from 'react-native';
import { S, T, R } from '../theme/tokens';
import { Btn, Card, Chip, Header, LoadState, Row, Screen, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { call, useSession } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { rupeesOf } from '../lib/bizShopRules';
import { showUrl } from '../lib/showUrl';

const K = 'app.screens.ShopCorner.';
const failed = (e: any) => e?.message ?? $t(K + 'failed', 'Not done. Try again.');
type Item = { id: string; name: string; picture: string | null; price: number | null; stock: number | null; store: { id: string; name: string } };
type Corner = { user: { id: string; name: string; handle: string }; mine: boolean; products: Item[]; picks: Item[]; disclosure: string };

const Line = ({ x, onPress, right }: { x: Item; onPress: () => void; right?: React.ReactNode }) => <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, marginBottom: S.sm }}>
  <Pressable accessibilityRole="button" accessibilityLabel={x.name} onPress={onPress} style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, flex: 1, minHeight: 56 }}>
    {x.picture ? <Image source={{ uri: showUrl(x.picture) ?? undefined }} style={{ width: 56, height: 56, borderRadius: R.md }} /> : null}
    <View style={{ flex: 1 }}><Text style={[T.body, { fontWeight: '700' }]} numberOfLines={2}>{x.name}</Text><Text style={T.small} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{[x.price === null ? $t(K + 'ask', 'Ask the price') : rupeesOf(x.price), x.stock === 0 ? $t(K + 'out', 'Out of stock') : x.store.name].join(', ')}</Text></View></Pressable>{right}</View>;

export function ShopCorner({ navigation, route }: any) {
  useEditGuard(navigation, useScreenKey());   // 26 Dec: ask before leaving typed, unsaved text
  const shop = useSwitch('shop'); const part = useSwitch('shopCreators'); const on = shop && part; const me = useSession(s => s.activeId); const id: string = route?.params?.id ?? me ?? ''; const { toast, show } = useToast(); const [d, setD] = useState<Corner | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(() => { if (!on || !id) return; setErr(null); call<Corner>('GET', `/shop/corner/${encodeURIComponent(id)}`).then(setD).catch(e => setErr(failed(e))); }, [on, id]); useEffect(() => { load(); return navigation?.addListener?.('focus', load); }, [load, navigation]);
  const off = async (x: Item) => { if (busy) return; setBusy(true); try { await call('PUT', '/shop/corner/picks', { productId: x.id, on: false }); load(); } catch (e) { show(failed(e), 'err'); } setBusy(false); };
  const title = d && !d.mine ? $t(K + 'of', '{name}’s corner').replace('{name}', d.user.name) : $t(K + 'mine', 'My shop corner'); const go = (x: Item) => navigation.navigate('ShopProduct', { id: x.id, door: 'post' });
  if (!on) return <Screen><Header title={title} /><OffNote text={$t(K + 'off', 'This isn’t open here now.')} of={['shop', 'shopCreators']} /></Screen>;
  return <View style={{ flex: 1 }}><Screen onRefresh={load}><Header title={title} />
    {!d ? <LoadState loading={!err} err={err ?? undefined} onRetry={load} /> : <>
      {d.products.length ? <Card style={{ marginBottom: S.md }}>{d.products.map(x => <Line key={x.id} x={x} onPress={() => go(x)} />)}</Card> : d.mine ? <Card style={{ marginBottom: S.md }}><Text style={T.body}>{$t(K + 'one', 'One product of your own is enough for a shop.')}</Text><Btn small title={$t(K + 'open_shop', 'Open my shop')} style={{ alignSelf: 'flex-start', marginTop: S.sm }} onPress={() => navigation.navigate('ShopStores')} /></Card> : null}
      {d.picks.length || d.mine ? <Card><Text style={[T.h3, { marginBottom: S.sm }]} accessibilityRole="header">{$t(K + 'picks', 'Picks from other shops')}</Text>
        {d.picks.map(x => <Line key={x.id} x={x} onPress={() => go(x)} right={d.mine ? <Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} disabled={busy} onPress={() => off(x)} /> : undefined} />)}
        <Text style={T.small}>{d.picks.length ? d.mine ? $t(K + 'tag', 'Tag them when you make a post or a video. You may earn when somebody buys.') : d.disclosure : $t(K + 'no_picks', 'Open a product and tap “Add to my picks”. Then tag it in a video or a post.')}</Text></Card> : null}
      {!d.mine && !d.products.length && !d.picks.length ? <Text style={T.small}>{$t(K + 'empty', 'Nothing here yet.')}</Text> : null}
      {d.mine ? <Card style={{ marginTop: S.md }}><Row icon="chart" title={$t(K + 'numbers', 'Opened and bought')} sub={$t(K + 'numbers_sub', 'Counted when the order is delivered and not sent back')} onPress={() => navigation.navigate('AffiliateLinks')} /></Card> : null}</>}
  </Screen>{toast}</View>;
}

/** On the product page: the videos and posts that show it, and "Add to my picks" where the store allows it. Draws nothing when there is neither. */
export function ShownBy({ productId, navigation }: { productId: string; navigation: any }) {
  const shop = useSwitch('shop'); const posts = useSwitch('shopPosts'); const creators = useSwitch('shopCreators'); const on = shop && (posts || creators); const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const [d, setD] = useState<{ items: { id: string; kind: string; by: string }[]; pick: boolean | null } | null>(null);
  useEffect(() => { setD(null); if (!on) return; let live = true; call<NonNullable<typeof d>>('GET', `/shop/products/${encodeURIComponent(productId)}/posts`).then(r => { if (live) setD(r); }).catch(() => {}); return () => { live = false; }; }, [on, productId]);
  if (!on || !d || (!d.items.length && d.pick === null)) return null;
  const put = async () => { if (busy) return; setBusy(true); try { await call('PUT', '/shop/corner/picks', { productId, on: !d.pick }); setD({ ...d, pick: !d.pick }); } catch (e) { show(failed(e), 'err'); } setBusy(false); };
  return <View style={{ marginVertical: S.md, gap: S.sm }}>{d.items.length ? <><Text style={T.h3} accessibilityRole="header">{$t(K + 'seen', 'Seen in')}</Text><ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm }}>{d.items.map(p => <Chip key={p.id} icon={p.kind === 'motion' ? 'play' : 'image'} label={p.kind === 'motion' ? $t(K + 'video', 'Video by {name}').replace('{name}', p.by) : $t(K + 'post', 'Post by {name}').replace('{name}', p.by)} onPress={() => navigation.navigate('PostDetail', { id: p.id })} />)}</ScrollView></> : null}
    {d.pick === null ? null : <Btn small kind="ghost" icon={d.pick ? 'check' : 'plus'} title={d.pick ? $t(K + 'picked', 'In my picks') : $t(K + 'add', 'Add to my picks')} disabled={busy} style={{ alignSelf: 'flex-start' }} onPress={put} />}{toast}</View>;
}
