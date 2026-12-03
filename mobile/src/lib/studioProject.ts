// R135 §3: a Join clips project as it is kept on the server (a draft of kind "studio", routes_drafts.py), and back. Pure (tested).
import { LEVELS, readLevels, type Levels } from './mixLevels';
export type Clip = { uri: string; mime: string; name: string; dur: number; start: string; end: string; url?: string };
export type Music = { id: string; title: string };
export type Edit = { clips: Clip[]; speed: number; keepOrig: boolean; voice: string | null; music: Music | null; levels?: Levels };
export type Project = { id: string; title: string; version: number; updatedAt: number; body: Record<string, any> };

const num = (v: unknown, d = 0) => { const n = Number(v); return Number.isFinite(n) && n >= 0 ? n : d; };
const SPEEDS = [0.5, 1, 1.5, 2];
const file = (u: unknown): u is string => typeof u === 'string' && /^\/media\/[\w.-]+$/.test(u);

/** What is saved. Every clip must be uploaded first: the server refuses a project with a file that is only on this phone. */
export function toBody(title: string, e: Edit) {
  return { title: title.trim().slice(0, 120), speed: e.speed, keepOrig: e.keepOrig, voice: e.voice, music: e.music, ...(e.levels && !same(e.levels, LEVELS) ? { levels: e.levels } : {}),
    clips: e.clips.map(c => ({ url: c.url, name: c.name.slice(0, 120), mime: c.mime, dur: c.dur, start: num(c.start), ...(num(c.end) > 0 ? { end: num(c.end) } : {}) })) };
}
/** A saved project opened again, here or on another phone. What can't be read is left out or gets its ordinary value. */
export function fromBody(b: Record<string, any> | null | undefined): Edit {
  const clips = (Array.isArray(b?.clips) ? b!.clips : []).filter((c: any) => file(c?.url)).slice(0, 10)
    .map((c: any): Clip => ({ uri: '', url: c.url, mime: String(c.mime ?? 'video/mp4'), name: String(c.name ?? ''), dur: num(c.dur), start: String(num(c.start)), end: num(c.end) > 0 ? String(num(c.end)) : '' }));
  return { clips, speed: SPEEDS.includes(b?.speed) ? b!.speed : 1, keepOrig: b?.keepOrig !== false, voice: file(b?.voice) ? b!.voice : null,
    music: b?.music && typeof b.music.id === 'string' ? { id: b.music.id, title: String(b.music.title ?? '') } : null, ...(b?.levels ? { levels: readLevels(b.levels) } : {}) };
}
/** Is there something to save since `saved`? Where a clip lies on the phone doesn't count. */
export const same = (a: object, b: object | null) => !!b && JSON.stringify(a) === JSON.stringify(b);
