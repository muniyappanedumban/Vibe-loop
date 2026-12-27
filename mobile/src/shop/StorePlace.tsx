// A store as a place: its pictures, its stars, the area staff set, and bookings on its first page (server: shop_place.py; shopGallery, shopStoreStars, shopStoreArea, shopHomeBookings, all OFF).
import React, { useState } from 'react';
import { ScrollView, Text, View } from 'react-native';
import { Btn, Card, Row, Section, useToast } from '../components/UI';
import { SmallPic } from '../components/SmallPic';
import { t as $t, useSwitch } from '../lib/config';
import { dateTime } from '../lib/locale';
import { showUrl } from '../lib/showUrl';
import { C, R, S, T } from '../theme/tokens';
import { keep, type StorePlace } from './storeApi';
import { Num, Pic, Wait, failed, photosUp, useLoad, wrap } from './storeKit';
import type { Today } from './storeTypes';

const K = 'app.shop.store.';
export const starsWord = (s: { stars: number; count: number }): string => (s.count === 1 ? $t(K + 'pl_star_1', '{s} stars, 1 review') : $t(K + 'pl_stars', '{s} stars, {n} reviews').replace('{n}', String(s.count))).replace('{s}', String(s.stars));

/** On the public page of a store. */
export function StoreStars({ stars }: { stars?: { stars: number; count: number } }) { return stars ? <Text style={[T.body, { marginTop: S.md, fontWeight: '700' }]}>{starsWord(stars)}</Text> : null; }
export function StoreGallery({ items, name }: { items?: string[]; name: string }) {
  if (!items?.length) return null;
  return <Section title={$t(K + 'pl_pictures', 'Pictures of the store')}><ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm }}>{items.map((x, i) => <SmallPic key={x} uri={showUrl(x) ?? x} side={220} style={{ width: 220, height: 160, borderRadius: R.lg, backgroundColor: C.violetSoft }} accessible accessibilityLabel={$t(K + 'pl_pic_n', '{name}, picture {i}').replace('{name}', name).replace('{i}', String(i + 1))} />)}</ScrollView></Section>;
}

/** What belongs to the store beside its details; asked only when a part of it is on. */
export function usePlace(id: string, role?: string) {
  const a = useSwitch('shopGallery'), b = useSwitch('shopStoreArea'), on = (a || b) && !!id && (role === 'owner' || role === 'manager'); return useLoad<StorePlace>(on ? () => keep.place(id) : null, [id, on]);
}
export const areaWord = (a: { km: number; pins: string[] }): string => [$t(K + 'pl_area', 'Up to {n} km').replace('{n}', String(a.km)), a.pins.length ? $t(K + 'pl_area_pins', 'and the PIN codes {p}').replace('{p}', a.pins.join(', ')) : ''].filter(Boolean).join(' ');
/** Instead of the store's own km and PIN codes. */
export function StaffArea({ area }: { area: { km: number; pins: string[] } }) { return <View style={{ marginTop: S.md }}><Text style={T.body}>{areaWord(area)}</Text><Text style={T.small}>{$t(K + 'pl_area_note', 'LoopVib set this area for your quick orders. Write to Help if it should change.')}</Text></View>; }

export function GalleryCard({ id, l }: { id: string; l: ReturnType<typeof usePlace> }) {
  const on = useSwitch('shopGallery'), { toast, show } = useToast(), [busy, setBusy] = useState(false); const g = l.v?.gallery; if (!on || (l.v && !g)) return null;
  const put = async (make: () => Promise<string[] | null>) => { if (busy || !l.v) return; setBusy(true); try { const urls = await make(); if (urls) { const r = await keep.setGallery(id, urls); l.set({ ...l.v, gallery: r.gallery }); show($t(K + 'saved', 'Saved')); } } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const room = g ? g.most - g.items.length : 0;
  return <Section title={$t(K + 'pl_pictures', 'Pictures of the store')}><Card><Wait v={l.v} err={l.err} load={l.load} />{g ? <>
    <Text style={T.small}>{$t(K + 'pl_note', 'People see them on the page of your store. Up to {n} pictures.').replace('{n}', String(g.most))}</Text>
    <View style={[wrap, { marginTop: S.sm }]}>{g.items.map((x, i) => <View key={x} style={{ alignItems: 'center', gap: 4 }}><Pic uri={x} size={88} label={$t(K + 'pl_mine_n', 'Picture {i}').replace('{i}', String(i + 1))} /><Btn small kind="ghost" icon="trash" iconOnly title={$t(K + 'pl_drop', 'Take picture {i} away').replace('{i}', String(i + 1))} disabled={busy} onPress={() => put(async () => g.items.filter(y => y !== x))} /></View>)}</View>
    {room > 0 ? <Btn small kind="ghost" icon="plus" style={{ marginTop: S.md, alignSelf: 'flex-start' }} title={$t(K + 'pl_add', 'Add pictures')} disabled={busy} onPress={() => put(async () => { const n = await photosUp('gallery', room); return n.length ? [...g.items, ...n] : null; })} /> : <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'pl_full', 'That is the most. Take one away to add another.')}</Text>}</> : null}{toast}</Card></Section>;
}

/** The store's own first page: stars, bookings that wait, today's, and the next one. */
export function HomeStars({ d, go }: { d: Today; go: () => void }) { return d.stars ? <Num big={String(d.stars.stars)} small={d.stars.count === 1 ? $t(K + 'pl_from_1', 'stars, 1 review') : $t(K + 'pl_from', 'stars, {n} reviews').replace('{n}', String(d.stars.count))} onPress={go} /> : null; }
export function HomeBookings({ d, go }: { d: Today; go: () => void }) {
  const b = d.bookings; if (!b || !(b.asked || b.today || b.next)) return null;
  const at = b.next ? dateTime(new Date(b.next.at), { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) : '';
  return <Card style={{ marginTop: S.md }}>{b.asked ? <Row icon="bell" title={b.asked === 1 ? $t(K + 'pl_ask_1', '1 booking waits for your answer') : $t(K + 'pl_ask', '{n} bookings wait for your answer').replace('{n}', String(b.asked))} onPress={go} /> : null}
    <Row icon="calendar" title={$t(K + 'pl_today', 'Bookings today: {n}').replace('{n}', String(b.today))} sub={b.next ? [$t(K + 'pl_next', 'Next: {t}').replace('{t}', at), b.next.what, b.next.people > 1 ? $t(K + 'pl_people', '{n} people').replace('{n}', String(b.next.people)) : ''].filter(Boolean).join(', ') : undefined} onPress={go} /></Card>;
}
