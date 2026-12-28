// One camera in every place (owner, 27 Dec 2026; features.snapFirst, OFF): wherever the app asked the phone for its own camera (a chat message, a proof photo,
// a paper, a product picture), our camera opens over the whole screen with one tap to take it. Plain: no looks, the picture goes on exactly as taken.
// lib/media.ts pickMany('camera') asks here; components/SnapShotHost.tsx shows it. The pure parts are covered by test/snapShot.test.ts.
import { create } from 'zustand';
import type { SnapMode } from './snapFirst';
export type ShotAsk = { allow: 'all' | 'images' | 'videos'; front?: boolean; maxSec: number };
export type Shot = { uri: string; kind: 'image' | 'video'; width?: number; height?: number; durationSec?: number };
type Open = ShotAsk & { n: number; done: (s: Shot | null) => void };
export const useShot = create<{ open: Open | null; host: boolean }>(() => ({ open: null, host: false }));
let n = 0;
/** Where our camera is used in place of the phone's: the switch on, the host on the screen, and no cut-out asked for (only the phone's own camera crops). */
export const ownShot = (o: { on: boolean; host: boolean; crop: boolean }) => o.on && o.host && !o.crop;
/** A photo and a video where both may be taken, else nothing to choose. */
export const shotModes = (allow: ShotAsk['allow'], film: boolean): SnapMode[] => (allow === 'images' || !film ? ['photo'] : allow === 'videos' ? ['clip'] : ['photo', 'clip']);
/** Opens the camera; the answer is what was taken, or null when it was closed. A second ask while one is open closes the first with null. */
export function askShot(o: ShotAsk): Promise<Shot | null> {
  return new Promise(done => { const was = useShot.getState().open; useShot.setState({ open: { ...o, n: ++n, done } }); was?.done(null); });
}
/** The host answers once; a late answer for a camera that is no longer the open one changes nothing. */
export function answerShot(k: number, s: Shot | null) { const o = useShot.getState().open; if (!o || o.n !== k) return; useShot.setState({ open: null }); o.done(s); }
