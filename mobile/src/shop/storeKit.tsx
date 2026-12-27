import { MissingParam } from '../components/RouteGuard';
import { usePageWindow } from '../lib/pageWidth';
import { OffNote } from '../components/OffNote';
import { SmallPic } from '../components/SmallPic';
// The store's own side: what its pages share. A phone shows one page at a time; from 960 wide the store's menu stays on the left (the same pages, no second app).
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Pressable, ScrollView, Text, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { Header, LoadState, Screen, FooterHost } from '../components/UI';
import { Icon, type IconName } from '../components/Icon';
import { scope, same } from '../lib/accountScope';
import { online } from '../lib/api';
import { t as $t, useConfig, useSwitch } from '../lib/config';
import { pickMany, uploadPicked } from '../lib/media';
import { showUrl } from '../lib/showUrl';
import { usePulled } from '../lib/usePulled';
import { C, R, S, T } from '../theme/tokens';
import { keep } from './storeApi';
import { jumpOf, sees } from './storeRules';
import { inr } from '../lib/locale';
import { confirm } from '../lib/dialog';
import { guidesAsked } from './guideRules';
import type { MyStore } from './storeTypes';

export const K = 'app.shop.store.';
export const WIDE = 960;
export const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: S.sm } as const;
export const failed = (e: any): string => e?.message ?? $t(K + 'failed', "That didn't work. Try again.");

/** Loads once, again when pulled down, and drops an answer that belongs to another account. */
export function useLoad<X>(f: (() => Promise<X>) | null, deps: unknown[]): { v: X | null; err: string | null; load: () => void; set: (x: X) => void } {
  const [v, set] = useState<X | null>(null), [err, setErr] = useState<string | null>(null); const n = useRef(0);
  const load = useCallback(() => { if (!f || !online()) return; const me = scope(), my = ++n.current; setErr(null); f().then(x => { if (same(me) && my === n.current) set(x); }).catch(e => { if (same(me) && my === n.current) setErr(failed(e)); }); }, deps);
  useEffect(() => { load(); return () => { n.current++; }; }, [load]); usePulled(load); return { v, err, load, set };
}

/** One of my stores by its id. */
export function useStore(id: string) {
  const on = useSwitch('shop'); const l = useLoad(on || id ? () => keep.mine().then(r => r.items.find(s => s.id === id) ?? Promise.reject(new Error($t(K + 'not_yours', 'This store is not yours, or it was closed.')))) : null, [id, on]); return { ...l, store: l.v };
}

type Door = { to: string; icon: IconName; name: string; page: Parameters<typeof sees>[1]; sw?: string };
export const DOORS = (): Door[] => [
  { to: 'ShopStoreOneList', icon: 'layers', name: $t(K + 'ol_title', 'All orders in one list'), page: 'orders', sw: 'ownStore' }, { to: 'ShopStoreGrow', icon: 'chart', name: $t(K + 'gr_title', 'Grow my store'), page: 'products', sw: 'ownGrow|growthView|contentPlan' },
  { to: 'ShopStoreOrders', icon: 'archive', name: $t(K + 'orders', 'Orders'), page: 'orders' }, { to: 'ShopStoreProducts', icon: 'shop', name: $t(K + 'products', 'Products'), page: 'products' }, { to: 'ShopStoreStock', icon: 'layers', name: $t(K + 'stock', 'Stock'), page: 'stock' },
  { to: 'ShopStoreKitchen', icon: 'flame', name: $t(K + 'kitchen', 'Kitchen'), page: 'kitchen', sw: 'shopKitchen' }, { to: 'CateringSetup', icon: 'gift', name: $t('app.catering.door', 'Catering and events'), page: 'visits', sw: 'catering' }, { to: 'ShopPrints', icon: 'archive', name: $t(K + 'print_jobs', 'Printing'), page: 'visits', sw: 'shopPrint' }, { to: 'HomeSetup', icon: 'home', name: $t('app.home.my_page', 'My own page as a helper'), page: 'visits', sw: 'shopHome' }, { to: 'ShopBookings', icon: 'calendar', name: $t(K + 'visits', 'Bookings'), page: 'visits', sw: 'shopBookings' },
  { to: 'ShopStorePrices', icon: 'chart', name: $t(K + 'pm_title', 'Prices'), page: 'products', sw: 'shopPriceMany' }, { to: 'ShopAgreements', icon: 'check', name: $t('app.shop.agr.list', 'Agreements'), page: 'people', sw: 'shopAgreements' }, { to: 'ShopStoreDays', icon: 'calendar', name: $t(K + 'sd_title', 'Special days'), page: 'settings', sw: 'shopDays' }, { to: 'ShopStorePantry', icon: 'layers', name: $t('app.shop.pantry.title', 'Ingredients'), page: 'stock', sw: 'shopPantry' }, { to: 'ShopStorePickups', icon: 'shop', name: $t(K + 'pu_title', 'To be collected'), page: 'orders', sw: 'shopPickupPlan' },
  { to: 'ShopStoreTables', icon: 'layers', name: $t('app.screens.ShopTables.title', 'Tables'), page: 'visits', sw: 'tablePlan' }, { to: 'ShopStoreWaits', icon: 'users', name: $t('app.screens.ShopTables.line', 'Waiting list'), page: 'visits', sw: 'tableWait' }, { to: 'ShopStoreBookDays', icon: 'calendar', name: $t('app.screens.ShopTables.days', 'Booking days'), page: 'visits', sw: 'bookDays' },
  { to: 'ShopStoreOffers', icon: 'gift', name: $t(K + 'offers', 'Offers'), page: 'offers', sw: 'shopOffers' }, { to: 'ShopStoreMoney', icon: 'wallet', name: $t(K + 'money', 'Money'), page: 'money' },
  { to: 'ShopStoreAlerts', icon: 'bell', name: $t(K + 'alerts', 'Order alerts'), page: 'orders', sw: 'shopRing' }, { to: 'ShopPlans', icon: 'star', name: $t(K + 'plan', 'Plan and level'), page: 'people' },
  { to: 'LoopPassport', icon: 'star', name: $t('app.screens.LoopPassport.t_store', 'Store Passport'), page: 'people', sw: 'loopPassport' }, { to: 'ShopStorePapers', icon: 'shield', name: $t(K + 'papers', 'Papers'), page: 'people' }, { to: 'ShopStorePeople', icon: 'users', name: $t(K + 'people', 'People'), page: 'people' }, { to: 'ShopStoreLogo', icon: 'palette', name: $t(K + 'logo', 'Name and logo'), page: 'settings', sw: 'shopLogo' }, { to: 'ShopStoreSettings', icon: 'gear', name: $t(K + 'settings', 'Store details'), page: 'settings' },
  { to: 'ShopStoreLinks', icon: 'link', name: $t('app.shop.links.title', 'Products of other pages'), page: 'products', sw: 'shopLinks' }, { to: 'ShopBrands', icon: 'check', name: $t('app.shop.links.brands', 'Brands I sell'), page: 'products' }, { to: 'ShopMyBanners', icon: 'spark', name: $t('app.shop.ban.mine', 'My promotions'), page: 'offers', sw: 'shopFeatured' },
];
/** Printing and bookings are pages of their own: there `id` is one job, so the store goes as storeId. */
export const doorTo = (to: string, id: string) => (to === 'LoopPassport' ? { page: 'store', storeId: id } : to === 'ShopPrints' || to === 'ShopBookings' ? { storeId: id } : { id });
export function useDoors(s: MyStore | null): Door[] { const f = useConfig(x => x.cfg.features as any); return s ? DOORS().filter(d => sees(s.role, d.page) && (d.to !== 'HomeSetup' || s.kind.startsWith('home_')) && (d.to !== 'CateringSetup' || ['catering', 'event_plan', 'restaurant'].includes(s.kind) || s.kind.startsWith('food')) && (!d.sw || d.sw.split('|').some(k => f[k] === true))) : []; }

/** Every page of one store. `page`: its route, to mark it in the menu. */
export function Frame({ id, page, store, title, sub, right, children, footer, keep }: { id: string; page: string; store: MyStore | null; title: string; sub?: string; right?: React.ReactNode; children: React.ReactNode; footer?: React.ReactNode; /** UX lane 1 kept place (keptPlace, OFF) */ keep?: string }) {
  const nav = useNavigation<any>(); const wide = usePageWindow().width >= WIDE; const doors = useDoors(store);
  if (!id) return <MissingParam navigation={nav} what={title} />;   // opened without a store id: say so with a way back, never load for ever
  const inner = <><Screen keep={keep}><Header title={title} sub={sub} right={right} />{children}</Screen>{footer}</>;   // redesign 19 Dec: with a footer the keyboard lifts the footer too (FooterHost), not only the page
  const body = footer ? <FooterHost>{inner}</FooterHost> : <View style={{ flex: 1 }}>{inner}</View>;
  if (!wide) return body;
  const line = (to: string, icon: IconName, name: string) => { const on = to === page; return <Pressable key={to} accessibilityRole="link" accessibilityLabel={name} accessibilityState={{ selected: on }} onPress={() => nav.navigate(to, doorTo(to, id))} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, minHeight: 44, paddingHorizontal: S.md, borderRadius: R.md, backgroundColor: on ? C.violetSoft : 'transparent' }}><Icon name={icon} size={18} color={on ? C.violet : C.inkSoft} /><Text style={[T.body, { fontWeight: on ? '700' : '500' }]}>{name}</Text></Pressable>; };
  return <View style={{ flex: 1, flexDirection: 'row', backgroundColor: C.bg }}>
    <ScrollView style={{ width: 232, flexGrow: 0, borderRightWidth: 1, borderColor: C.line }} contentContainerStyle={{ padding: S.md, gap: 2 }} accessibilityLabel={$t(K + 'menu', "The store's menu")}>
      <Text style={[T.h3, { padding: S.md }]} numberOfLines={2}>{store?.name ?? ''}</Text>{line('ShopStoreHome', 'home', $t(K + 'today', 'Today'))}{doors.map(d => line(d.to, d.icon, d.name))}{line('ShopHelp', 'bulb', $t(K + 'help', 'Help'))}</ScrollView>
    <View style={{ flex: 1 }}>{body}</View></View>;
}
/** A step that waits for guides to be seen first opens them, and says nothing else. The person comes back to the same page. */
export function guidesFirst(e: any, nav: any, side: 'store' | 'driver', store?: string): boolean { if (!guidesAsked(e)) return false; goTo(nav, 'ShopGuides', { side, store, must: true }); return true; }
/** Saves a price; when it jumps, the person is asked once more. null: they said no, nothing was saved. */
export async function sureOf<X>(go: (sure: boolean) => Promise<X>): Promise<X | null> {
  try { return await go(false); } catch (e) {
    const j = jumpOf(e); if (!j) throw e;
    const yes = await confirm({ title: $t(K + 'pj_title', 'Is this price right?'), message: $t(K + 'pj_say', '{name}: from {a} to {b}, that is {p}%.').replace('{name}', j.name).replace('{a}', inr(j.was)).replace('{b}', inr(j.now)).replace('{p}', String(j.percent)), ok: $t(K + 'pj_yes', 'Yes, it is right'), cancel: $t(K + 'pj_no', 'Change it') });
    return yes ? go(true) : null;
  }
}
/** Waiting, no connection, or what went wrong. null = the page can be drawn. */
export const Wait = ({ v, err, load }: { v: unknown; err: string | null; load: () => void }) => (v && !err ? null : <LoadState loading={!v && !err} err={err} onRetry={load} offline={!online()} />);
export function Off({ title }: { title: string }) { return <Screen><Header title={title} /><OffNote text={$t(K + 'off', "This isn't available right now.")} /></Screen>; }      // the one look for a switched-off screen (components/OffNote)

export const Pic = ({ uri, size = 56, label }: { uri?: string | null; size?: number; label?: string }) => { const [bad, setBad] = useState<string | null>(null); return uri && uri !== bad ? <SmallPic uri={showUrl(uri) ?? uri} side={size} style={{ width: size, height: size, borderRadius: R.sm, backgroundColor: C.violetSoft }} accessible={!!label} accessibilityLabel={label} onError={() => setBad(uri)} />
  : <View style={{ width: size, height: size, borderRadius: R.sm, backgroundColor: C.violetSoft, alignItems: 'center', justifyContent: 'center' }}><Icon name="image" size={size / 2.6} color={C.inkSoft} /></View>; };   // a picture that fails to load shows the quiet tile

/** Photos from the phone, sent up one after the other. `told`: how many are there already. */
export async function photosUp(from: 'gallery' | 'camera', max: number, told?: (done: number, of: number) => void): Promise<string[]> {
  const files = await pickMany(from, { allow: 'images', max }); const out: string[] = []; told?.(0, files.length);
  for (const f of files) {      // a weak network: each picture is tried three times before the whole pick is given up; what came through is on the error (got)
    let url = '', last: any = null;
    for (const wait of [0, 1500, 4000]) { if (wait) await new Promise(r => setTimeout(r, wait)); try { url = (await uploadPicked(f)).url; break; } catch (e) { last = e; } }
    if (!url) { const e: any = last instanceof Error ? last : new Error(String(last)); e.got = out; throw e; }
    out.push(url); told?.(out.length, files.length);
  }
  return out;
}
export const Num = ({ big, small, onPress }: { big: string; small: string; onPress?: () => void }) => <Pressable disabled={!onPress} onPress={onPress} accessibilityRole={onPress ? 'button' : undefined} accessibilityLabel={`${big} ${small}`} style={{ flexGrow: 1, flexBasis: 130, minHeight: 76, padding: S.md, borderRadius: R.md, backgroundColor: C.violetSoft }}>
  <Text style={[T.h2, { fontVariant: ['tabular-nums'] }]} numberOfLines={1} adjustsFontSizeToFit>{big}</Text><Text style={T.small}>{small}</Text></Pressable>;
/** Is this page in the app? Other parts of the shop bring their own pages; a button without its page isn't drawn. */
export const hasPage = (nav: any, to: string): boolean => { let n = nav; while (n) { if (n.getState?.()?.routeNames?.includes(to)) return true; n = n.getParent?.(); } return false; };
/** Opens a page another part of the shop brings, when it is there. */
export const goTo = (nav: any, to: string, params?: object): void => { if (hasPage(nav, to)) nav.navigate(to, params); };
