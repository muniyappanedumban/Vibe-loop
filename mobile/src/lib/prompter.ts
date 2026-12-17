// Script on screen (owner's yes, 16 Dec; features.cameraScript, OFF; each person may switch it off): the person's own words roll over the camera while they record.
// Pure. The words are drawn by the app above the camera picture; the recording is the camera's own, so they are never in the video. Nothing is sent anywhere.
export const SCRIPT_MAX = 5000;
export const SPEEDS = [80, 110, 140, 170, 200] as const;      // words a minute
export const SIZES = [18, 22, 28, 34, 42] as const;
export type ScriptLook = { speed: number; size: number };
export const LOOK: ScriptLook = { speed: 110, size: 28 };
const near = (list: readonly number[], v: unknown, or: number) => (list.includes(v as number) ? (v as number) : or);
export const lookOf = (x: any): ScriptLook => ({ speed: near(SPEEDS, x?.speed, LOOK.speed), size: near(SIZES, x?.size, LOOK.size) });
/** One step up or down; stays at the end of the list. */
export const step = (list: readonly number[], v: number, by: 1 | -1): number => list[Math.max(0, Math.min(list.length - 1, list.indexOf(v) + by))];
export const wordsIn = (t: string): number => t.trim().split(/\s+/).filter(Boolean).length;
/** How many seconds the whole text takes at this speed. */
export const secondsFor = (t: string, speed: number): number => Math.max(1, Math.round((wordsIn(t) / speed) * 60));
/** Time left for the rest of the roll, in ms: the same pace at every letter size, because the whole text always takes secondsFor(). */
export function msLeft(o: { text: string; speed: number; height: number; at: number }): number {
  if (o.height <= 0) return 0; const left = Math.max(0, Math.min(1, 1 - o.at / o.height)); return Math.round(left * secondsFor(o.text, o.speed) * 1000);
}
/** Reduce Motion: no rolling, the words move up one whole line at a time, at the same pace. */
export const lineStep = (o: { text: string; speed: number; height: number; line: number }): number => Math.max(300, Math.round((secondsFor(o.text, o.speed) * 1000 * o.line) / Math.max(o.line, o.height)));
/** Too long for the video length that is picked (seconds), so the person knows before they start. */
export const overBy = (t: string, speed: number, limit: number): number => Math.max(0, secondsFor(t, speed) - limit);
