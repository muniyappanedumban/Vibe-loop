// What this phone knows about the driver's running jobs: one store for the work page and for the bar that shares the place. Filled only for a person who opened the work page as a driver.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { create } from 'zustand';
import { call, useSession } from '../lib/api';
import { askPlace } from '../lib/placePerm';
import { useConfig } from '../lib/config';
import type { At, Jobs } from './driver';

const KEY = 'vibeloop.drive.';
export const useDrive = create<{ of: string | null; jobs: Jobs | null; at: At | null }>(() => ({ of: null, jobs: null, at: null }));
const me = () => useSession.getState().activeId;
/** Battery: a driver who stands still gets a fix of the cheaper kind, and for a minute the last one; a phone at 20 % or less never asks for the costly kind. */
let last: { at: At; t: number; still: number } | null = null;
const low = async () => { try { const B = await import('expo-battery'); const n = await B.getBatteryLevelAsync(); return n >= 0 && n <= 0.2; } catch { return false; } };
const metres = (a: { lat: number; lng: number }, b: { lat: number; lng: number }) => { const k = Math.PI / 180, x = (b.lng - a.lng) * k * Math.cos(((a.lat + b.lat) / 2) * k), y = (b.lat - a.lat) * k; return Math.hypot(x, y) * 6_371_000; };
/** The phone's place. ask: from a tap only. Nothing is sent by this function. */
export async function here(ask = false): Promise<At | null> {
  const L = require('expo-location'); const ok = await (ask ? askPlace(L) : L.getForegroundPermissionsAsync()).catch(() => null); if (!ok?.granted) return null;
  const was = last; if (was && !ask && was.still >= 2 && Date.now() - was.t < 60_000) return was.at;      // standing still: the last fix holds for a minute
  const cheap = (was !== null && was.still >= 2) || await low();
  let t: any; const p = await Promise.race([L.getCurrentPositionAsync({ accuracy: cheap ? L.Accuracy.Balanced : L.Accuracy.High }).catch(() => null), new Promise(r => { t = setTimeout(() => r(null), 12_000); })]).finally(() => clearTimeout(t)) as any;
  if (!p) return null; const at = { lat: p.coords.latitude, lng: p.coords.longitude }; useDrive.setState({ at }); const out = { ...at, ...(p.mocked ? { mock: true } : {}), ...(p.timestamp ? { fixAt: Math.round(p.timestamp) } : {}) } as At;      // mapGuard: a fake place app, and when the fix was taken
  last = { at: out, t: Date.now(), still: was && metres(was.at, at) < 25 ? was.still + 1 : 0 }; return out;
}
export async function loadJobs(at: At | null = useDrive.getState().at): Promise<Jobs | null> {
  const of = me(); if (!of) return null; const jobs = await call<Jobs>('POST', '/me/driver/jobs', at ? { at } : {}); if (me() !== of) return null;
  useDrive.setState({ of, jobs }); AsyncStorage.setItem(KEY + of, jobs.running.length ? '1' : '').catch(() => {});
  // driverKeep (OFF): the running job, with the address the driver is already on the way to, stays on this phone until it is over, so a restart without network still shows it
  if (jobs.running.length && keepOn()) AsyncStorage.setItem(KEY + of + '.jobs', JSON.stringify({ t: Date.now(), jobs: { ...jobs, free: [] } })).catch(() => {}); else AsyncStorage.removeItem(KEY + of + '.jobs').catch(() => {});
  return jobs;
}
const keepOn = () => (useConfig.getState().cfg.features as any)?.driverKeep === true;
/** The jobs kept by loadJobs for this account, if they are younger than a day. */
export async function keptJobs(of: string): Promise<Jobs | null> { try { const raw = await AsyncStorage.getItem(KEY + of + '.jobs'); if (!raw) return null; const { t, jobs } = JSON.parse(raw); return Date.now() - t < 86_400_000 ? jobs : null; } catch { return null; } }
/** After a restart: only somebody who was bringing something is asked about again. */
export async function wake() { const of = me(); useDrive.setState({ of, jobs: null, at: null }); if (of && (await AsyncStorage.getItem(KEY + of).catch(() => null)) === '1') await loadJobs().catch(async () => { const jobs = keepOn() ? await keptJobs(of) : null; if (jobs && me() === of && !useDrive.getState().jobs) useDrive.setState({ of, jobs }); }); }
