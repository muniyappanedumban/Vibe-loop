// 26 Dec (owner OK six gaps): Arrange Home. Each person may put the Home parts in their own order and hide the ones they
// don't use; kept on this phone per account. Admin switch homeArrange (OFF) = today's fixed order for everyone.
// The feed tabs are never hidden (they switch what the posts show); parts above them stand before the posts, the rest after the second post.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useEffect, useState } from 'react';
import type { HomePart } from '../theme/eleven';

export type HomeLayout = { order: HomePart[]; hidden: HomePart[] };
export const PARTS: HomePart[] = ['blinks', 'tabs', 'hello', 'quick', 'stats', 'spark'];   // today's order
export const PART_NAMES: Record<HomePart, string> = { blinks: 'My Day and moods', tabs: 'Feed tabs', hello: 'Greeting', quick: 'Shortcuts', stats: 'Your numbers', spark: 'Daily Spark' };

/** Pure: which parts stand before the posts and which after. No layout = today. */
export function arrange(l: HomeLayout | null): { top: HomePart[]; later: HomePart[] } {
  const order = l ? [...l.order.filter(p => PARTS.includes(p)), ...PARTS.filter(p => !l.order.includes(p))] : PARTS;
  const uniq = order.filter((p, i) => order.indexOf(p) === i);
  const shown = uniq.filter(p => p === 'tabs' || !(l?.hidden ?? []).includes(p));
  const t = shown.indexOf('tabs');
  return { top: shown.slice(0, t + 1), later: shown.slice(t + 1) };
}
export function move(l: HomeLayout | null, p: HomePart, by: -1 | 1): HomeLayout {
  const base = l ?? { order: [...PARTS], hidden: [] }; const o = [...base.order.filter(x => PARTS.includes(x)), ...PARTS.filter(x => !base.order.includes(x))];
  const i = o.indexOf(p), j = i + by; if (i < 0 || j < 0 || j >= o.length) return { ...base, order: o };
  [o[i], o[j]] = [o[j], o[i]]; return { ...base, order: o };
}
export function toggle(l: HomeLayout | null, p: HomePart): HomeLayout {
  const base = l ?? { order: [...PARTS], hidden: [] }; if (p === 'tabs') return base;
  return { ...base, hidden: base.hidden.includes(p) ? base.hidden.filter(x => x !== p) : [...base.hidden, p] };
}

const key = (acct: string) => 'vl.homeArrange.' + (acct || 'none');
let cur: { acct: string; l: HomeLayout | null } = { acct: '', l: null }; const subs = new Set<() => void>();
export async function loadHome(acct: string) { let l: HomeLayout | null = null; try { const s = await AsyncStorage.getItem(key(acct)); l = s ? JSON.parse(s) : null; } catch { l = null; } cur = { acct, l }; subs.forEach(f => f()); }
export function saveHome(l: HomeLayout | null) { cur = { ...cur, l }; subs.forEach(f => f()); (l ? AsyncStorage.setItem(key(cur.acct), JSON.stringify(l)) : AsyncStorage.removeItem(key(cur.acct))).catch(() => {}); }
export function useHomeLayout(acct: string | null | undefined) {
  const [, tick] = useState(0);
  useEffect(() => { const f = () => tick(n => n + 1); subs.add(f); if (cur.acct !== (acct ?? '')) loadHome(acct ?? ''); return () => { subs.delete(f); }; }, [acct]);
  return cur.acct === (acct ?? '') ? cur.l : null;
}
