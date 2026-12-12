// Shopping tags (vlq #118). ProductTags: "Shop · n" chip under a Drop that carries canvas.products; tap → product cards,
// card → ProductView. ProductTagPicker: in the composer, pick up to 5 of your own active Stash products.
// Both hide when features.shoppingTags or features.store is off.
import { noGreen } from '../theme/skylineTheme';   // R190: no green under Skyline
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, ActivityIndicator } from 'react-native';
import { C, R } from '../theme/tokens';
import { Icon } from './Icon';
import { Chip } from './UI';
import { call, useSession } from '../lib/api';
import { useFeature } from '../lib/config';

export type TagProduct = { id: string; creatorId: string; title: string; price: { amount: number; currency: string; display: string }; mediaUrl: string | null; kind: string; demo: boolean };
const useOn = () => { const tags = useFeature('shoppingTags'); const store = useFeature('store'); return tags && store; };   // both hooks on every render

export function ProductTags({ postId, count, navigation }: { postId: string; count: number; navigation: any }) {
  const on = useOn(); const [open, setOpen] = useState(false); const [items, setItems] = useState<TagProduct[] | null>(null);
  if (!on || !count) return null;
  const toggle = async () => {
    setOpen(!open);
    if (!items) { try { setItems((await call<{ products: TagProduct[] }>('GET', `/posts/${postId}/products`)).products); } catch { setItems([]); } }
  };
  return (
    <View style={{ marginHorizontal: 12, marginTop: 8 }}>
      <Pressable onPress={toggle} accessibilityRole="button" accessibilityLabel={`Shop ${count} tagged product${count === 1 ? '' : 's'}`}
        style={{ flexDirection: 'row', alignItems: 'center', gap: 6, alignSelf: 'flex-start', paddingHorizontal: 10, paddingVertical: 5, borderRadius: 999, backgroundColor: '#E5F6EE' }}>
        <Icon name="shop" size={13} color={noGreen('#0D795C')} /><Text style={{ color: '#0E7A4F', fontWeight: '700', fontSize: 12 }}>{$t("app.components.ProductTags.shop", "Shop ·")} {count}</Text>
      </Pressable>
      {open ? (items === null ? <ActivityIndicator color={C.violet} style={{ marginTop: 6 }} /> : (
        <View style={{ gap: 6, marginTop: 6 }}>
          {items.map(p => (
            <Pressable key={p.id} onPress={() => (p as any).orderInChat ? navigation.navigate('BizShop', { id: p.creatorId }) : navigation.navigate('ProductView', { id: p.id, product: p })} accessibilityRole="button" accessibilityLabel={`${p.title}, ${p.price.display}`}
              style={{ flexDirection: 'row', alignItems: 'center', gap: 10, padding: 10, borderRadius: R.md, backgroundColor: C.surface, borderWidth: 1, borderColor: C.line }}>
              <Icon name="shop" size={18} color={C.violet} />
              <Text style={{ flex: 1, fontWeight: '700', color: C.ink }} numberOfLines={1}>{p.title}</Text>
              <Text style={{ fontWeight: '800', color: '#0E7A4F' }}>{p.price.display}</Text>
            </Pressable>))}
          {!items.length ? <Text style={{ color: C.inkSoft, fontSize: 12 }}>{$t("app.components.ProductTags.these_products_are_no_longer_available", "These products are no longer available.")}</Text> : null}
        </View>)) : null}
    </View>
  );
}

export function ProductTagPicker({ value, onChange }: { value: string[]; onChange: (ids: string[]) => void }) {
  const on = useOn(); const me = useSession(s => s.activeId); const [mine, setMine] = useState<TagProduct[] | null>(null);
  useEffect(() => { if (on && me) call<TagProduct[]>('GET', `/store?creator=${encodeURIComponent(me)}`).then(setMine).catch(() => setMine([])); }, [on, me]);
  if (!on || !mine || !mine.length) return null;
  return (
    <View style={{ marginTop: 10 }}>
      <Text style={{ fontSize: 11, fontWeight: '700', color: C.inkSoft, marginBottom: 8 }}>{$t("app.components.ProductTags.tag_products_from_your_stash_up_to_5", "TAG PRODUCTS FROM YOUR STASH (UP TO 5)")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
        {mine.map(p => { const sel = value.includes(p.id); return <Chip key={p.id} icon="shop" label={`${p.title} · ${p.price.display}`} active={sel}
          onPress={() => onChange(sel ? value.filter(x => x !== p.id) : value.length >= 5 ? value : [...value, p.id])} />; })}
      </View>
    </View>
  );
}
