// Shopping tags (vlq #118). ProductTags: "Shop · n" chip under a Drop that carries canvas.products; tap → product cards,
// card → ProductView. ProductTagPicker: in the composer, pick up to 5 of your own active Stash products.
// Both hide when features.shoppingTags or features.store is off.
import { vfs, vsp } from '../theme/tokens';
import { noGreen, noGreenSoft } from '../theme/skylineTheme';   // R190: no green under Skyline
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, ActivityIndicator, Image } from 'react-native';
import { C, R } from '../theme/tokens';
import { Icon } from './Icon';
import { Chip } from './UI';
import { call, useSession } from '../lib/api';
import { useFeature, useSwitch } from '../lib/config';
import { showUrl } from '../lib/showUrl';
import { PauseDoor } from './engines/live27/shop';
import { plural } from '../lib/plural';

export type TagProduct = { id: string; creatorId: string; title: string; price: { amount: number; currency: string; display: string }; mediaUrl: string | null; kind: string; demo: boolean; shop?: boolean; picture?: string | null; stock?: number | null; store?: { id: string; name: string } };
const useShop = () => { const shop = useSwitch('shop'); const posts = useSwitch('shopPosts'); return shop && posts; };   // products of the shop (server: shop_creators.py)
const useOn = () => { const tags = useFeature('shoppingTags'); const store = useFeature('store'); const shop = useShop(); return tags && (store || shop); };   // every hook on every render

/** `dark`: on a video. `by`: who shows it, for the line that says they may earn. */
export function ProductTags({ postId, count, navigation, dark, by, onOpen }: { onOpen?: (open: boolean) => void; postId: string; count: number; navigation: any; dark?: boolean; by?: { id: string; name: string; mine?: boolean } }) {
  const on = useOn(); const creators = useSwitch('shopCreators'); const [open, setOpen] = useState(false); const [items, setItems] = useState<TagProduct[] | null>(null);
  if (!on || !count) return null;
  const toggle = async () => {
    setOpen(!open); onOpen?.(!open);
    if (!items) { try { setItems((await call<{ products: TagProduct[] }>('GET', `/posts/${postId}/products`)).products); } catch { setItems([]); } }
  };
  const open1 = async (p: TagProduct) => {
    if (p.shop) { try { await call('POST', `/posts/${postId}/products/${p.id}/open`); navigation.navigate('ShopProduct', { id: p.id, door: 'post' }); } catch (e: any) { if (e?.status === 404) setItems(x => (x ?? []).filter(y => y.id !== p.id)); } return; }      // sold out or closed meanwhile: it goes from the list
    if ((p as any).orderInChat) navigation.navigate('BizShop', { id: p.creatorId }); else navigation.navigate('ProductView', { id: p.id, product: p });
  };
  const earns = creators && !!by && !by.mine && !!items?.some(p => p.shop && p.creatorId !== by.id);
  return (
    <View style={{ marginHorizontal: dark ? 0 : 12, marginTop: 8 }}>
      <Pressable hitSlop={{ top: 9, bottom: 9, left: 12, right: 12 }} onPress={toggle} accessibilityRole="button" accessibilityLabel={`Shop ${count} ${plural(count, $t("app.components.ProductTags.tagged_product_one", "tagged product"), $t("app.components.ProductTags.tagged_product_other", "tagged products"))}`}
        style={{ flexDirection: 'row', alignItems: 'center', gap: 6, alignSelf: 'flex-start', paddingHorizontal: vsp(10), paddingVertical: vsp(5), borderRadius: 999, backgroundColor: noGreenSoft('#E5F6EE') }}>
        <Icon name="shop" size={13} color={noGreen('#0D795C')} /><Text style={{ color: noGreen('#0E7A4F'), fontWeight: '700', fontSize: vfs(12) }}>{$t("app.components.ProductTags.shop", "Shop ·")} {count}</Text>
      </Pressable>
      {open ? (items === null ? <ActivityIndicator color={C.violet} style={{ marginTop: 6 }} /> : (
        <View style={{ gap: 6, marginTop: 6 }}>
          {items.map(p => (
            <Pressable key={p.id} onPress={() => open1(p)} accessibilityRole="button" accessibilityLabel={`${p.title}, ${p.price.display}`}
              style={{ flexDirection: 'row', alignItems: 'center', gap: 10, padding: vsp(10), borderRadius: R.md, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line }}>
              {p.picture ? <Image source={{ uri: showUrl(p.picture) ?? undefined }} style={{ width: 40, height: 40, borderRadius: 10 }} /> : <Icon name="shop" size={18} color={C.violet} />}
              <View style={{ flex: 1 }}><Text style={{ fontWeight: '700', color: C.ink }} numberOfLines={1}>{p.title}</Text>{p.store ? <Text style={{ color: C.inkSoft, fontSize: vfs(12) }} numberOfLines={1}>{p.stock === 0 ? $t('app.components.ProductTags.out', 'Out of stock') : p.store.name}</Text> : null}</View>
              <Text style={{ fontWeight: '800', color: noGreen('#0E7A4F') }}>{p.price.display}</Text>
            </Pressable>))}
          {earns ? <Pressable hitSlop={{ top: 10, bottom: 10, left: 12, right: 12 }} accessibilityRole="link" onPress={() => navigation.navigate('ShopCorner', { id: by!.id })}><Text style={{ color: dark ? 'rgba(255,255,255,0.9)' : C.inkSoft, fontSize: vfs(12) }}>{$t('app.components.ProductTags.earns', '{name} may earn when you buy this. See their corner').replace('{name}', by!.name)}</Text></Pressable> : null}
          {items.length ? <PauseDoor post={postId} navigation={navigation} /> : null}
          {!items.length ? <Text style={{ color: C.inkSoft, fontSize: vfs(12) }}>{$t("app.components.ProductTags.these_products_are_no_longer_available", "These products are no longer available.")}</Text> : null}
        </View>)) : null}
    </View>
  );
}

export function ProductTagPicker({ value, onChange }: { value: string[]; onChange: (ids: string[]) => void }) {
  const on = useOn(); const store = useFeature('store'); const shop = useShop(); const me = useSession(s => s.activeId); const [mine, setMine] = useState<TagProduct[] | null>(null);
  useEffect(() => { if (!on || !me) return; let live = true;
    const stash = store ? call<TagProduct[]>('GET', `/store?creator=${encodeURIComponent(me)}`).catch(() => []) : Promise.resolve([]); const sold = shop ? call<{ own: TagProduct[]; picks: TagProduct[] }>('GET', '/shop/taggable').catch(() => ({ own: [], picks: [] })) : Promise.resolve({ own: [], picks: [] });
    Promise.all([stash, sold]).then(([a, b]) => { const top = [...b.own, ...b.picks]; if (live) setMine([...top, ...a.filter(x => !top.some(y => y.id === x.id))]); }); return () => { live = false; }; }, [on, me, store, shop]);
  if (!on || !mine || !mine.length) return null;
  return (
    <View style={{ marginTop: 10 }}>
      <Text style={{ fontSize: vfs(11), fontWeight: '700', color: C.inkSoft, marginBottom: 8 }}>{$t("app.components.ProductTags.tag_products_from_your_stash_up_to_5", "TAG PRODUCTS FROM YOUR STASH (UP TO 5)")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
        {mine.map(p => { const sel = value.includes(p.id); return <Chip key={p.id} icon="shop" label={`${p.title} · ${p.price.display}`} active={sel}
          onPress={() => onChange(sel ? value.filter(x => x !== p.id) : value.length >= 5 ? value : [...value, p.id])} />; })}
      </View>
    </View>
  );
}
