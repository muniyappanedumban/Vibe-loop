// The driver's lifts this phone knows about: one store for the work page and for the part that shares the place. Filled only for somebody who opened the work page.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import { call, useSession } from '../lib/api';
import type { Work } from './drive';
const KEY = 'vibeloop.lift.', me = () => useSession.getState().activeId;
export const useLiftWork = create<{ of: string | null; work: Work | null; load: () => Promise<Work | null> }>(set => ({ of: null, work: null,
  load: async () => { const of = me(); if (!of) return null; const work = await call<Work>('GET', '/lift/work'); if (me() !== of) return null; set({ of, work }); AsyncStorage.setItem(KEY + of, work.running.length ? '1' : '').catch(() => {}); return work; } }));
/** After a restart: only somebody who had a booked order is asked about again. */
export async function wakeLift() { const of = me(); useLiftWork.setState({ of, work: null }); if (of && (await AsyncStorage.getItem(KEY + of).catch(() => null)) === '1') await useLiftWork.getState().load().catch(() => {}); }
/** Orders whose place may be shared now: booked and less than an hour before the beginning, or begun. The server decides again. */
export const sharing = (w: Work | null, now: number) => (w?.running ?? []).filter(o => ['booked', 'here', 'riding'].includes(o.state) && (o.laterAt ?? 0) < now + 3_600_000).map(o => o.id);
