// Finding food (shopFoodFind, OFF): the choices above "Shops near me" and in the search, and the store's own cuisines. Server: shop_finding.py.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { Btn, Card, Chip, LoadState, Section } from '../components/UI';
import { t as $t, useSwitch } from '../lib/config';
import { S, T } from '../theme/tokens';
import { shop } from './api';
import { keep } from './storeApi';
import { failed, useLoad, wrap } from './storeKit';
import type { FoodAsk, Veg } from './rules';

const K = 'app.shop.FoodFind.';
export type Cuisine = { id: string; name: string };
export const vegs = (): [Veg, string][] => [['veg', $t('app.shop.store.veg', 'Veg')], ['egg', $t('app.shop.store.egg', 'Egg')], ['nonveg', $t('app.shop.store.nonveg', 'Non-veg')]];
/** The admin's list; empty while the part is off or can't be read: then there is simply nothing to choose. */
export function useCuisines(on: boolean): Cuisine[] {
  const [all, setAll] = useState<Cuisine[]>([]);
  useEffect(() => { if (!on) { setAll([]); return; } let live = true; shop.cuisines().then(r => { if (live) setAll(r.items); }).catch(() => {}); return () => { live = false; }; }, [on]);
  return all;
}

/** What a person may choose above the list of places. */
export function FoodChoices({ ask, set }: { ask: FoodAsk; set: (a: FoodAsk) => void }) {
  const all = useCuisines(true), table = useSwitch('shopBookings'), collect = useSwitch('shopSelfPickup');
  const way = (w: 'collect' | 'table') => set({ ...ask, way: ask.way === w ? null : w });
  return <><View style={[wrap, { marginTop: S.sm }]}>
    <Chip label={$t(K + 'open', 'Open now')} active={ask.open} onPress={() => set({ ...ask, open: !ask.open })} />
    {collect ? <Chip label={$t(K + 'collect', 'I collect it')} active={ask.way === 'collect'} onPress={() => way('collect')} /> : null}
    {table ? <Chip label={$t(K + 'table', 'Takes bookings')} active={ask.way === 'table'} onPress={() => way('table')} /> : null}
    {vegs().map(([k, l]) => <Chip key={k} label={l} active={ask.veg === k} onPress={() => set({ ...ask, veg: ask.veg === k ? null : k })} />)}</View>
    {all.length ? <View style={[wrap, { marginTop: S.sm }]}>{all.map(c => <Chip key={c.id} label={c.name} active={ask.cuisine === c.id} onPress={() => set({ ...ask, cuisine: ask.cuisine === c.id ? null : c.id })} />)}</View> : null}
    {ask.veg ? <Text style={[T.small, { marginTop: S.sm }]}>{$t(K + 'said', 'The store marks its dishes. Dishes without a mark are left out.')}</Text> : null}</>;
}

/** The store says what it cooks; buyers find it by that. */
export function CuisinePick({ id, show }: { id: string; show: (m: string, tone?: 'err') => void }) {
  const on = useSwitch('shopFoodFind'), l = useLoad(on ? () => keep.cuisines(id) : null, [id, on]); const [ids, setIds] = useState<string[] | null>(null), [busy, setBusy] = useState(false); if (!on) return null;
  const v = l.v, now = ids ?? v?.mine ?? [];
  const save = async () => { if (busy || !ids) return; setBusy(true); try { l.set(await keep.setCuisines(id, ids)); setIds(null); show($t('app.shop.store.saved', 'Saved')); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  return <Section title={$t(K + 'mine', 'What do you cook?')}><Card><LoadState loading={!v && !l.err} err={l.err} onRetry={l.load} />{v ? <>
    <Text style={T.small}>{$t(K + 'mine_note', 'People find you by this. Choose up to {n}. Sell no food? Leave it empty.').replace('{n}', String(v.most))}</Text>
    <View style={[wrap, { marginTop: S.sm }]}>{v.items.map(c => { const has = now.includes(c.id); return <Chip key={c.id} label={c.name} active={has} onPress={() => { if (!has && now.length >= v.most) { show($t(K + 'most', 'At most {n}').replace('{n}', String(v.most)), 'err'); return; } setIds(has ? now.filter(x => x !== c.id) : [...now, c.id]); }} />; })}</View>
    {ids ? <View style={{ alignItems: 'flex-start', marginTop: S.md }}><Btn small title={$t('app.shop.store.save', 'Save')} disabled={busy} onPress={save} /></View> : null}</> : null}</Card></Section>;
}
