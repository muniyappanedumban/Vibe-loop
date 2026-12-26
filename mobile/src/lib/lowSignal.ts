// Weak signal (features.lowSignal, OFF; owner yes 26 Dec 2026): LoopVib makes itself light while the network is poor, and full again when it is good. Small pictures, videos that wait for a tap, uploads in small pieces.
// It joins what is there: Vibe Lite (switched by hand) counts as "light", the pill of SystemStates says it, and lib/api tells how long answers take. The rules are in engines/signalRules.ts. The admin sets from when it counts as weak.
import { useEffect, useState } from 'react';
import { choiceNow } from '../engines/choice';
import { choiceOf, FROM, levelOf, lightNow, Meter, pieceOf, widthOf, type Choice, type From, type Net } from '../engines/signalRules';
import { useConfig } from './config';

let net: Net = { on: true }, pref: Choice = 'auto', from: From = '3g', sw = false, lite = false, started = false, now = false; const meter = new Meter(), subs = new Set<() => void>();
const set = () => { const v = lightNow(sw, pref, levelOf(net, meter.slow, from), lite); if (v !== now) { now = v; subs.forEach(f => f()); } };
function watch(cfg: any) {
  sw = cfg?.features?.lowSignal === true; const f = choiceNow<string>(cfg, 'signalFrom', '3g') as From; from = FROM.includes(f) ? f : '3g'; const ms = cfg?.limits?.lowSignalMs; meter.set(typeof ms === 'number' ? ms : 2500);
  if (sw && !started) { started = true;
    try { const N = require('@react-native-community/netinfo').default; N.addEventListener((n: any) => { const next: Net = { on: n.isConnected !== false, kind: n.type, gen: n.details?.cellularGeneration ?? null }; if (next.kind !== net.kind) meter.fresh(); net = next; set(); }); } catch { /* then only the answers of our server say it */ }
    try { const L = require('./vibeLite').useVibeLite; lite = L.getState().on === true; L.subscribe((x: any) => { lite = x.on === true; set(); }); } catch { /* not in this build */ } }
  set();
}
/** Is LoopVib light at this moment? Always false while the admin's switch is off. */
export const lightSignal = (cfg: any): boolean => { watch(cfg); return now; };
/** Light because the network is poor at this moment (not because the person wants it always). */
export const weakNow = () => now && levelOf(net, meter.slow, from) === 'weak';
export const setSignalPref = (c: unknown) => { const p = choiceOf(c); if (p !== pref) { pref = p; set(); } };
/** lib/api: how long an answer took, or that none came. */
export const noteAnswer = (ms: number, ok: boolean) => { if (sw) { meter.answer(ms, ok, Date.now()); set(); } };
export const onSignal = (f: () => void) => { subs.add(f); return () => { subs.delete(f); }; };
export function useLightSignal(): boolean { const v = useConfig(s => lightSignal(s.cfg)), [, tick] = useState(0); useEffect(() => onSignal(() => tick(n => n + 1)), []); return v; }

// A picture that has already come in full size stays as it is: a smaller one would cost data again and look worse.
const full = new Set<string>();
/** How wide a picture is asked for, and for how many pixels a point. */
export function pictureSize(uri: string, side: number, ratio: number, cfg: any): [number, number] {
  if (!sw && cfg?.features?.lowSignal !== true) return [side, ratio]; if (!lightSignal(cfg) || full.has(uri)) { if (full.size > 800) full.clear(); full.add(uri); return [side, ratio]; }
  const small = cfg?.limits?.lightPicture; return [widthOf(true, side, typeof small === 'number' ? small : 240), 1];
}
/** How much of a file is sent at once. */
export const pieceNow = (cfg: any, usual: number): number => pieceOf(choiceNow(cfg, 'signalPieces', true) && lightSignal(cfg), usual);
export const videosWait = (cfg: any): boolean => choiceNow(cfg, 'signalVideos', true) && lightSignal(cfg);
