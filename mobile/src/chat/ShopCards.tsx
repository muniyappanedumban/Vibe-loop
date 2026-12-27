// Order in the store's own Hush chat (server: backend/app/shop_hush.py; switch shopInHush, OFF; the admin opens it by place).
// The card to swipe that a store sends with some of its products, the store's picker for it, and the buyer's way from the chat into the store's own Shop.
// Nothing here is a second shop: a card opens the product, and the cart and the pay page are the Shop's. The server makes each card anew for each reader.
import React, { useEffect, useState } from 'react';
import { Image, Pressable, ScrollView, Text, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { CBtn, CCard, CChip, CInput, ct } from './ui';
import { CC } from './theme';
import { S } from '../theme/tokens';
import { call } from '../lib/api';
import { t as $t } from '../lib/config';
import { mediaUri } from '../lib/mediaUri';
import { rupeesOf } from '../lib/bizShopRules';
import { OrderSheet, useChatStore } from './ChatOrder';
import { toggle, type HushItem, type RowRef } from '../lib/shopHush';
import { inkOn } from '../lib/contrast';

const K = 'app.chat.ShopCards.';

const when = (x: HushItem) => x.stock === 0 ? $t(K + 'sold_out', 'Sold out') : !x.storeOpen ? $t(K + 'closed', 'Store closed now') : x.way === 'quick' ? $t(K + 'quick', 'Quick · today') : '';

/** The first letter of a product with no picture, on the store colour: never an empty grey box. */
const Mark = ({ name }: { name: string }) => <View style={{ height: 104, backgroundColor: CC.tealSoft, alignItems: 'center', justifyContent: 'center' }} accessible={false}>
  <Text style={{ fontSize: 34, fontWeight: '800', color: CC.teal }}>{(name.trim()[0] ?? '•').toUpperCase()}</Text></View>;

/** A store's products as one card to swipe, inside a message. Two cards show whole on a 320-point phone; more come with a swipe.
 * The cards are white on both sides of the chat, so their words keep the same contrast in the sender's coloured bubble. */
export function ShopCards({ cards, convId, show }: { cards: RowRef; convId: string; show: (m: string, k?: 'err') => void }) {
  const nav = useNavigation<any>(); const store = useChatStore(s => s[convId]); const [sheet, setSheet] = useState<HushItem | null>(null); const [bad, setBad] = useState<string[]>([]);      // pictures that didn't load: the letter tile instead
  const here = !!store?.cart && store.id === cards.store.id;      // shopChatCart: the buyer orders inside the chat; else the product's own page
  const open = (x: HushItem) => { if (here) setSheet(x); else nav.navigate('ShopProduct', { id: x.id, door: 'chat' }); };
  return <><ScrollView horizontal showsHorizontalScrollIndicator={false} snapToInterval={148} decelerationRate="fast" style={{ maxWidth: 292 }} contentContainerStyle={{ gap: S.sm }}>
    {cards.items.map(x => { const price = (x.price !== null ? rupeesOf(x.price) : null) ?? $t(K + 'ask', 'Ask for the price'); const was = x.was && x.price && x.was > x.price ? rupeesOf(x.was) : null; const gone = x.stock === 0;
      return <Pressable key={x.id} onPress={() => open(x)} accessibilityRole="button" accessibilityLabel={`${x.name}, ${price}, ${gone ? $t(K + 'see', 'See it') : $t(K + 'order', 'Order')}`}
        style={({ pressed }) => ({ width: 140, borderRadius: 16, overflow: 'hidden', borderWidth: 1, borderColor: CC.line, backgroundColor: CC.surface, opacity: pressed ? 0.85 : 1 })}>
        {x.picture && !bad.includes(x.id) ? <Image source={{ uri: mediaUri(x.picture) ?? x.picture }} onError={() => setBad(b => [...b, x.id])} style={{ width: '100%', height: 104, backgroundColor: CC.line }} accessible={false} /> : <Mark name={x.name} />}
        <View style={{ padding: S.sm, gap: 2 }}>
          <Text numberOfLines={2} style={{ fontWeight: '700', color: CC.ink, minHeight: 36 }}>{x.name}</Text>
          <Text style={{ color: CC.ink }}><Text style={{ fontWeight: '800' }}>{price}</Text>{was ? <Text style={{ color: CC.inkSoft, textDecorationLine: 'line-through' }}>{`  ${was}`}</Text> : null}</Text>
          {when(x) ? <Text numberOfLines={1} style={{ color: gone ? CC.coral : CC.inkSoft, fontSize: 13 }}>{when(x)}</Text> : null}
          <View style={{ marginTop: 6, minHeight: 32, borderRadius: 999, alignItems: 'center', justifyContent: 'center', backgroundColor: gone ? CC.line : CC.aqua }}>
            <Text style={{ fontWeight: '800', color: gone ? CC.ink : inkOn(CC.aqua) }}>{gone ? $t(K + 'see', 'See it') : $t(K + 'order', 'Order')}</Text></View>
        </View></Pressable>; })}
  </ScrollView>{here && store ? <OrderSheet card={sheet} store={store} onClose={() => setSheet(null)} show={show} /> : null}</>;
}

/** The store's owner picks up to 10 of its products and sends them into this chat as one card. */
export function ShareProducts({ cid, onClose, show }: { cid: string; onClose: () => void; show: (m: string) => void }) {
  const [all, setAll] = useState<HushItem[] | null>(null); const [pick, setPick] = useState<string[]>([]); const [q, setQ] = useState(''); const [busy, setBusy] = useState(false);
  const bad = (e: any) => show(e?.message ?? $t(K + 'failed', 'That didn’t work. Try again.')), u = `/conv/${encodeURIComponent(cid)}/shop`;
  useEffect(() => { let live = true; call<{ items: HushItem[] }>('GET', `${u}/products`).then(r => { if (live) setAll(r.items); }).catch(e => { if (live) { setAll([]); bad(e); } }); return () => { live = false; }; }, [cid]);      // eslint-disable-line react-hooks/exhaustive-deps
  const w = q.trim().toLowerCase(), list = all?.filter(x => !w || x.name.toLowerCase().includes(w)) ?? null;
  const flip = (id: string) => setPick(p => toggle(p, id, 10));
  const send = () => { if (busy) return; setBusy(true); call('POST', `${u}/row`, { ids: pick }).then(() => onClose()).catch(bad).finally(() => setBusy(false)); };
  return <CCard style={{ marginTop: S.sm, gap: S.sm }}>
    <Text style={ct.h3}>{$t(K + 'pick', 'Send products into this chat')}</Text>
    <Text style={ct.small}>{$t(K + 'pick_sub', 'Up to 10, as one card to swipe. They see your price, stock and delivery as in your Shop.')}</Text>
    <CInput label={$t(K + 'find', 'Find a product')} value={q} onChangeText={setQ} maxLength={80} />
    {!list ? <Text style={ct.small}>{$t('app.chat.BizChatTools.loading', 'Loading…')}</Text> : !list.length ? <Text style={ct.small}>{$t(K + 'none', 'No products found.')}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>{list?.map(x => <CChip key={x.id} active={pick.includes(x.id)} label={`${x.name}${x.price ? ` · ${rupeesOf(x.price)}` : ''}`} onPress={() => flip(x.id)} />)}</View>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
      <CBtn small title={pick.length ? $t(K + 'send_n', 'Send {n}').replace('{n}', String(pick.length)) : $t(K + 'send', 'Send')} disabled={busy || !pick.length} onPress={send} />
      <CBtn small kind="ghost" title={$t('app.chat.Upi.close', 'Close')} onPress={onClose} /></View>
  </CCard>;
}
