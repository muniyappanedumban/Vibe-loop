// Help in the Shop (owner's yes, 26 Dec 2026; every one OFF): what this person nearly always takes and forgot today, how heavy the things are to carry, whether a
// size runs small, and what is missing in an address. Their own last orders and the reviews are read; everything is worked out on the phone.
import React, { useEffect, useMemo, useState } from 'react';
import { Text } from 'react-native';
import { online, useSession } from '../../lib/api';
import { t as $t } from '../../lib/config';
import { shop } from '../../shop/api';
import type { CartPart, Order, ProductFull } from '../../shop/types';
import { S, T } from '../../theme/tokens';
import { addressParts, canCarry, forgotten, kgIn, runs } from '../lib/core';
import { useHandy } from '../store';
import { Strip } from './Strip';

const K = 'app.handy.live.', TEN = 600_000;
const fill = (s: string, v: Record<string, string | number>) => s.replace(/\{(\w+)\}/g, (_, k: string) => String(v[k] ?? ''));
const num = (x: number) => x.toLocaleString('en-IN', { maximumFractionDigits: 1 });

type Had = { id: string; name: string; variantId: string | null };
let old: { who: string | null; at: number; baskets: Had[][] } = { who: null, at: 0, baskets: [] };
/** This person's own last orders, asked for at most every ten minutes. */
async function baskets(): Promise<Had[][]> {
  const who = useSession.getState().activeId; if (old.who === who && Date.now() - old.at < TEN) return old.baskets; const r = await shop.orders('all', ''); if (useSession.getState().activeId !== who) return [];
  old = { who, at: Date.now(), baskets: r.items.map((o: Order) => o.parts.filter(p => p.state !== 'refused' && p.state !== 'cancelled').flatMap(p => p.lines.map(l => ({ id: l.productId, name: l.name, variantId: l.variantId ?? null })))).filter(b => b.length) }; return old.baskets;
}
/** In the cart: something from their own usual orders is not in it today. */
export function ForgotSomething({ parts, busy, onAdd, navigation }: { parts: CartPart[]; busy: boolean; onAdd: (id: string, variantId: string | null) => unknown; navigation: any }) {
  const on = useHandy('shop-forgot-something'), cart = parts.flatMap(p => p.lines.map(l => l.productId)), key = cart.join(); const [all, setAll] = useState<Had[][]>([]), [no, setNo] = useState<string[]>([]);
  useEffect(() => { if (!on || !key || !online()) return; let live = true; baskets().then(b => { if (live) setAll(b); }).catch(() => {}); return () => { live = false; }; }, [on, key]);
  const id = useMemo(() => (on && all.length ? forgotten(all.map(b => b.map(x => x.id)), [...cart, ...no]) : null), [on, all, key, no]), x = id ? all.flat().find(y => y.id === id) : undefined; if (!x) return null;
  return <Strip key={x.id} id="shop-forgot-something" icon="shop" navigation={navigation} big={fill($t(K + 'forgot', 'Did you forget {x}?'), { x: x.name })} sub={$t(K + 'forgot_words', 'You nearly always take it with these things. Only you see this.')}
    acts={[{ label: $t(K + 'forgot_add', 'Add it'), main: true, on: () => (busy ? undefined : onAdd(x.id, x.variantId)) }, { label: $t(K + 'forgot_no', 'Not today'), on: () => setNo(q => [...q, x.id]) }]} />;
}
/** When the person fetches it: how heavy it is altogether. Only what says its weight in its name is counted. */
export function CarryHelp({ p, bring, navigation }: { p: CartPart; bring?: () => unknown; navigation: any }) {
  const on = useHandy('shop-can-i-carry-it') && p.way === 'collect'; if (!on) return null;
  const kg = p.lines.reduce((s, l) => s + kgIn(`${l.name} ${l.variant ?? ''}`) * l.qty, 0), foot = canCarry(1, 'On foot'), two = canCarry(1, 'Scooter'); if (kg <= foot) return null;
  return <Strip key={kg > two ? 'car' : 'two'} id="shop-can-i-carry-it" icon="archive" navigation={navigation} big={fill($t(K + 'carry', 'About {kg} kg to carry'), { kg: num(kg) })} sub={kg > two ? $t(K + 'carry_car', 'That is too much for a scooter. Take a car, or let it be brought.') : $t(K + 'carry_two', 'That is a lot on foot. Take a scooter, or let it be brought.')}
    acts={bring ? [{ label: $t(K + 'carry_bring', 'Let it be brought'), main: true, on: bring }] : undefined} />;
}
const SIZE = /^(xxs|xs|s|m|l|xl|xxl|xxxl|[2-9]xl|(uk|eu|us)?\s*\d{1,2}(\.5)?|small|medium|large)\b/i;
/** On a product that comes in sizes: what the people who bought it say about the size. */
export function RunsSmall({ d, navigation }: { d: ProductFull; navigation: any }) {
  const on = useHandy('shop-runs-small') && d.reviews >= 3 && d.variants.some(v => SIZE.test(v.name.trim())); const [q, setQ] = useState<string[]>([]);
  useEffect(() => { if (!on || !online()) return; let live = true; shop.reviews(d.id).then(r => { if (live) setQ(r.items.map(x => x.text).filter(Boolean)); }).catch(() => {}); return () => { live = false; }; }, [on, d.id]);
  if (!on || q.length < 3) return null; const r = runs(q), n = Math.max(r.small, r.large); if (n < 2 || Math.abs(r.by) <= 0.2) return null;
  return <Strip id="shop-runs-small" icon="users" navigation={navigation} big={r.by > 0 ? $t(K + 'runs_small', 'It runs small') : $t(K + 'runs_large', 'It runs large')} sub={fill(r.by > 0 ? $t(K + 'runs_up', '{n} of {all} buyers say so. Take one size bigger.') : $t(K + 'runs_down', '{n} of {all} buyers say so. Take one size smaller.'), { n, all: q.length })} />;
}
/** Under an address while it is written: what a driver would still ask for. */
export function AddressHelp({ text }: { text: string }) {
  const on = useHandy('move-address-doctor'); const x = text.trim(); if (!on || x.length < 6) return null; const has = addressParts(x), miss = [has[0][1] ? '' : $t(K + 'addr_house', 'the house or door number'), has[1][1] ? '' : $t(K + 'addr_street', 'the street'), has[2][1] ? '' : $t(K + 'addr_mark', 'a landmark (near, opposite, behind)')].filter(Boolean);
  return <Text accessibilityLiveRegion="polite" style={[T.small, { marginBottom: S.sm }]}>{miss.length ? fill($t(K + 'addr_miss', 'The driver may still ask for: {x}'), { x: miss.join(', ') }) : $t(K + 'addr_ok', 'A driver can find this address')}</Text>;
}
