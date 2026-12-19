// The Shop's own bar (owner 19 Dec: small unique icons in every module's nav, no words; the word is the accessibility name).
// Uses vibeloop2's OwnBar, so it follows the shared sizes and light/dark/glass. Shown only while features.skyline is on.
import React from 'react';
import Svg, { Circle, Path, Rect } from 'react-native-svg';
import { useNavigation, useNavigationState } from '@react-navigation/native';
import { OwnBar } from '../../navigation/SkylineTabBar';
import { useSkyline } from '../../theme/skylineHooks';
import { useShop } from '../../shop/api';
import { TourSpot } from '../../components/Tour';
import { t as $t } from '../../lib/config';

type K = 'home' | 'kinds' | 'wish' | 'cart' | 'orders';
/** Our own Shop icons: a shop front with an awning, four rounded tiles, a heart with a tag hole, a bag with a smile, a parcel. */
export function ShopIcon({ k, color, size = 20 }: { k: K; color: string; size?: number }) {
  const p = { stroke: color, strokeWidth: 1.8, fill: 'none', strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const };
  return <Svg width={size} height={size} viewBox="0 0 24 24">
    {k === 'home' ? <><Path {...p} d="M4 9l1.5-4.5h13L20 9" /><Path {...p} d="M4 9c0 1.4 1.2 2.4 2.7 2.4S9.3 10.4 9.3 9c0 1.4 1.2 2.4 2.7 2.4s2.7-1 2.7-2.4c0 1.4 1.2 2.4 2.6 2.4S20 10.4 20 9" /><Path {...p} d="M5.5 11.5V19.5h13v-8" /><Path {...p} d="M10 19.5v-4.5h4v4.5" /></> : null}
    {k === 'kinds' ? <><Rect {...p} x="4" y="4" width="7" height="7" rx="2.2" /><Rect {...p} x="13" y="4" width="7" height="7" rx="3.5" /><Rect {...p} x="4" y="13" width="7" height="7" rx="3.5" /><Rect {...p} x="13" y="13" width="7" height="7" rx="2.2" /></> : null}
    {k === 'wish' ? <><Path {...p} d="M12 19.5s-7.5-4.4-7.5-9.6A4 4 0 0112 7.6a4 4 0 017.5 2.3c0 5.2-7.5 9.6-7.5 9.6z" /><Circle cx="15.6" cy="10" r="1" fill={color} /></> : null}
    {k === 'cart' ? <><Path {...p} d="M5 8h14l-1.2 11.5H6.2L5 8z" /><Path {...p} d="M9 8V6.5a3 3 0 016 0V8" /><Path {...p} d="M9.5 12.5a2.8 2.8 0 005 0" /></> : null}
    {k === 'orders' ? <><Path {...p} d="M12 3.5l7.5 4v9L12 20.5l-7.5-4v-9z" /><Path {...p} d="M4.5 7.5L12 11.5l7.5-4M12 11.5v9" /><Path {...p} d="M8.2 5.5l7.5 4" /></> : null}
  </Svg>;
}

const PLACES: { k: K; route: string; word: string; plain: string }[] = [
  { k: 'home', route: 'ShopHome', word: 'app.shop.bar_home', plain: 'Shop' },
  { k: 'kinds', route: 'ShopKinds', word: 'app.shop.bar_kinds', plain: 'All kinds' },
  { k: 'wish', route: 'ShopWishes', word: 'app.shop.bar_wish', plain: 'Wish list' },
  { k: 'cart', route: 'ShopCart', word: 'app.shop.bar_cart', plain: 'Cart' },
  { k: 'orders', route: 'ShopOrders', word: 'app.shop.bar_orders', plain: 'My orders' },
];

/** tour: the store's tour module (food or quickstore); its orders or cart icon is marked for that tour's step. */
export function ShopBar({ tour }: { tour?: string | null } = {}) {
  const navigation = useNavigation<any>(); const sky = useSkyline('glow'); const cart = useShop(s => s.cart);
  const now = useNavigationState(s => s?.routes?.[s.index]?.name);
  if (!sky) return null;
  return <OwnBar sky={sky} make={{ label: $t('app.shop.bar_search', 'Search the shop'), onPress: () => navigation.navigate('ShopSearch') }}
    items={PLACES.map(p => ({ key: p.route, label: $t(p.word, p.plain), focused: now === p.route, badge: p.k === 'cart' ? cart : 0,
      iconEl: (color: string, size: number) => { const icon = <ShopIcon k={p.k} color={color} size={size} />; const spot = tour === 'food' && p.k === 'orders' ? 'food.orders' : tour === 'quickstore' && p.k === 'cart' ? 'quickstore.cart' : null; return spot ? <TourSpot id={spot}>{icon}</TourSpot> : icon; }, onPress: () => navigation.navigate(p.route) }))} />;
}
