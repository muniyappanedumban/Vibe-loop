// What this phone knows about the driver's running jobs: one store for the work page and for the bar that shares the place. Filled only for a person who opened the work page as a driver.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import { call, useSession } from '../lib/api';
import { askPlace } from '../lib/placePerm';
import type { At, Jobs } from './driver';

const KEY = 'vibeloop.drive.';
export const useDrive = create<{ of: string | null; jobs: Jobs | null; at: At | null }>(() => ({ of: null, jobs: null, at: null }));
const me = () => useSession.getState().activeId;
/** The phone's place. ask: from a tap only. Nothing is sent by this function. */
export async function here(ask = false): Promise<At | null> {
  const L = require('expo-location'); const ok = await (ask ? askPlace(L) : L.getForegroundPermissionsAsync()).catch(() => null); if (!ok?.granted) return null;
  let t: any; const p = await Promise.race([L.getCurrentPositionAsync({ accuracy: L.Accuracy.High }).catch(() => null), new Promise(r => { t = setTimeout(() => r(null), 12_000); })]).finally(() => clearTimeout(t)) as any;
  if (!p) return null; const at = { lat: p.coords.latitude, lng: p.coords.longitude }; useDrive.setState({ at }); return { ...at, ...(p.mocked ? { mock: true } : {}), ...(p.timestamp ? { fixAt: Math.round(p.timestamp) } : {}) } as At;      // mapGuard: a fake place app, and when the fix was taken
}
export async function loadJobs(at: At | null = useDrive.getState().at): Promise<Jobs | null> {
  const of = me(); if (!of) return null; const jobs = await call<Jobs>('POST', '/me/driver/jobs', at ? { at } : {}); if (me() !== of) return null;
  useDrive.setState({ of, jobs }); AsyncStorage.setItem(KEY + of, jobs.running.length ? '1' : '').catch(() => {}); return jobs;
}
/** After a restart: only somebody who was bringing something is asked about again. */
export async function wake() { const of = me(); useDrive.setState({ of, jobs: null, at: null }); if (of && (await AsyncStorage.getItem(KEY + of).catch(() => null)) === '1') await loadJobs().catch(() => {}); }
