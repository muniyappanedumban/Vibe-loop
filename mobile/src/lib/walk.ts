// My Day: one walk, jog or ride at a time, kept while the person looks at other screens. The phone's place is read only between Start and Stop,
// only while LoopVib is open, and stays on this phone. Steps come from the phone's own counter where it has one (expo-sensors, from the next app build).
import { create } from 'zustand';
import { askPlace } from './placePerm';
import { Platform } from 'react-native';
import { addPoint, lengthOf, thin, type Mode, type Pt, type Trip } from './myDayMove';
import { dayOf, saveMyDay } from './myDayStore';
import { useSession } from './api';

type W = { on: boolean; paused: boolean; mode: Mode; line: Pt[]; metres: number; from: number; before: number; uid: string | null };
export const useWalk = create<W>(() => ({ on: false, paused: false, mode: 'walk', line: [], metres: 0, from: 0, before: 0, uid: null }));
let stopWatch: (() => void) | null = null; let turn = 0;
const off = () => { turn++; stopWatch?.(); stopWatch = null; };
export const secondsOf = (w: W, now = Date.now()) => Math.max(0, w.before + (w.on && !w.paused ? (now - w.from) / 1000 : 0));

async function watch(): Promise<void> {
  const mine = ++turn; const L = require('expo-location');
  const s = await L.watchPositionAsync({ accuracy: L.Accuracy.High, distanceInterval: 8, timeInterval: 3000 }, (p: any) => {
    const w = useWalk.getState(); if (mine !== turn || !w.on || w.paused) return;
    const line = addPoint(w.line, { lat: p.coords.latitude, lng: p.coords.longitude, at: p.timestamp, acc: p.coords.accuracy }, w.mode);
    if (line !== w.line) useWalk.setState({ line, metres: w.metres + (w.line.length ? lengthOf(line.slice(-2)) : 0) });
  });
  if (mine !== turn) s.remove(); else stopWatch = () => s.remove();
}
/** 'ok', or why it couldn't start. */
export async function startWalk(mode: Mode): Promise<'ok' | 'no-permission' | 'no-place'> {
  if (useWalk.getState().on) return 'ok';
  try {
    const L = require('expo-location'); if (!(await askPlace(L)).granted) return 'no-permission';
    useWalk.setState({ on: true, paused: false, mode, line: [], metres: 0, from: Date.now(), before: 0, uid: useSession.getState().activeId }); await watch(); return 'ok';
  } catch { off(); useWalk.setState({ on: false }); return 'no-place'; }
}
export function pauseWalk() { const w = useWalk.getState(); if (!w.on || w.paused) return; off(); useWalk.setState({ paused: true, before: secondsOf(w) }); }
/** After a pause the line starts from where the person is now: the gap isn't counted. */
export async function resumeWalk() { const w = useWalk.getState(); if (!w.on || !w.paused) return; useWalk.setState({ paused: false, from: Date.now() }); try { await watch(); } catch { pauseWalk(); } }
export function dropWalk() { off(); useWalk.setState({ on: false, paused: false, line: [], metres: 0, before: 0 }); }
/** Saves the trip on this phone. Kept running if the phone couldn't save it. */
export async function endWalk(): Promise<void> {
  const w = useWalk.getState(); if (!w.on) return; pauseWalk(); const at = Date.now();
  await saveMyDay<Trip>('route', { mode: w.mode, sec: Math.round(secondsOf(w, at)), metres: Math.round(w.metres), line: thin(w.line).map(p => [+p.lat.toFixed(5), +p.lng.toFixed(5)]) }, { day: dayOf(at), at });
  dropWalk();
}
useSession.subscribe(s => { const w = useWalk.getState(); if (w.on && w.uid !== s.activeId) dropWalk(); });      // another account never gets this person's walk

let P: any = null; try { P = require('expo-sensors').Pedometer; } catch { /* not in this build */ }
export type Steps = { state: 'none' | 'ask' | 'live'; n: number | null };
/** iPhone: today's steps. Android gives only the steps since the screen opened, so those are added to what was saved earlier today. */
export async function followSteps(ask: boolean, on: (n: number, whole: boolean) => void): Promise<{ state: Steps['state']; stop: () => void }> {
  const no = { state: 'none' as const, stop: () => {} }; if (!P || Platform.OS === 'web') return no;
  try {
    if (!(await P.isAvailableAsync())) return no;
    const p = ask ? await P.requestPermissionsAsync() : await P.getPermissionsAsync(); if (!p.granted) return { state: 'ask', stop: () => {} };
    if (Platform.OS === 'ios') {
      const read = () => { const d = new Date(); d.setHours(0, 0, 0, 0); P.getStepCountAsync(d, new Date()).then((r: any) => on(r.steps, true)).catch(() => {}); };
      read(); const s = P.watchStepCount(read); return { state: 'live', stop: () => s.remove() };
    }
    const s = P.watchStepCount((r: any) => on(r.steps, false)); return { state: 'live', stop: () => s.remove() };
  } catch { return no; }
}
