// Studio tools (R130/R132 screens 66-69): what is asked of the server for each tool. Pure: no screen, no network.
export type ToolId = 'export' | 'convert_audio' | 'cut_video' | 'cut_audio' | 'photos' | 'colour' | 'shrink' | 'gif' | 'photo_change' | 'photos_pdf' | 'tts';
export type ToolInfo = { formats: string[]; qualities?: { id: string; why: string | null }[]; /** split for Moods: seconds in each part */ every?: number[]; maxSec?: number; /** words to voice */ voices?: { id: string; lang: string; name: string }[]; maxLetters?: number };
export type Tools = { ready: boolean; tools: Partial<Record<ToolId, ToolInfo>>; bitrates: number[]; maxSec: number; watermark: string; withoutWatermark: boolean };
export type Src = { url: string; name: string; dur: number };
export type Picks = { quality: string; format: string; fps: number; bitrate: number; start: number; end: number; cut: 'keep' | 'remove' | 'silence' | 'split'; parts: number; plain: boolean; sound: boolean; ads: boolean; every: number; temp: number; tint: number; strength: number; look: string; size: 'big' | 'medium' | 'small' };
export type Photo = { url: string; name: string };
export type StudioJob = { id: string; type: string; status: string; at?: number; size?: number | null; error?: string | null; reason?: string | null; view?: string | null; set?: string | null; out?: string | null; part?: number | null; parts?: number | null; /** words to voice, on the page of one job: how long, and when each sentence is said */ sec?: number | null; lines?: { at: number; until: number; text: string; turn?: number }[] | null };

export const TOOL_IDS: ToolId[] = ['export', 'convert_audio', 'cut_video', 'cut_audio', 'photos', 'colour', 'shrink', 'gif', 'photo_change', 'photos_pdf', 'tts'];
export const ofPhotos = (t: ToolId) => t === 'photo_change' || t === 'photos_pdf';      // these start from photos, up to 20 at once
export const PHOTOS_MOST = 20;
export const isCut = (t: ToolId) => t === 'cut_video' || t === 'cut_audio';
export const isVideo = (t: ToolId) => t === 'export' || t === 'cut_video' || t === 'colour' || t === 'shrink';
export const asksQuality = (t: ToolId) => t === 'export' || t === 'colour' || t === 'shrink';
export const needsVideo = (t: ToolId) => t !== 'cut_audio';      // "Sound from a video" starts from a video too
const pad = (n: number) => String(n).padStart(2, '0');
/** 65.5 → "1:05.5", 3725 → "1:02:05" */
export function clock(sec: number): string {
  const x = Math.max(0, Math.round(sec * 10) / 10); const h = Math.floor(x / 3600), m = Math.floor((x % 3600) / 60), s = Math.round((x % 60) * 10) / 10;
  const ss = (s < 10 ? '0' : '') + String(s); return h ? `${h}:${pad(m)}:${ss}` : `${m}:${ss}`;
}
/** "1:02:05", "2:05.5" or "125" → seconds; null when it isn't a time */
export function seconds(text: string): number | null {
  const p = text.trim().split(':'); if (p.length > 3 || !p.every((x, i) => (i === p.length - 1 ? /^\d{1,5}(\.\d)?$/ : /^\d{1,3}$/).test(x))) return null;
  const n = p.map(Number); if (n.slice(1).some(x => x >= 60)) return null;
  return n.reduce((a, b) => a * 60 + b, 0);
}
/** The best quality this person may use, never above 1080p by itself. */
export const firstQuality = (i?: ToolInfo) => { const ok = (i?.qualities ?? []).filter(q => !q.why).map(q => q.id); return ['1080p', '720p', '480p'].find(q => ok.includes(q)) ?? ok[0] ?? ''; };
export const firstPicks = (i: ToolInfo, t: Tools, dur: number): Picks => ({ quality: firstQuality(i), format: i.formats[0], fps: 0, bitrate: t.bitrates.includes(192) ? 192 : t.bitrates[0], every: 0, temp: 0, tint: 0, strength: 100, look: '', size: 'medium', start: 0, end: i.maxSec ? Math.min(dur, i.maxSec) : dur, cut: 'keep', parts: 1, plain: false, sound: false, ads: false });
export type Problem = 'file' | 'long' | 'time' | 'all' | 'quality' | 'short' | 'length' | 'gif' | 'plain' | 'every' | null;
export function problem(tool: ToolId, src: Src | null, p: Picks, maxSec: number): Problem {
  if (!src) return 'file';
  if (src.dur > maxSec) return 'long';
  if (asksQuality(tool) && !p.quality) return 'quality';
  if (tool === 'colour') return p.temp || p.tint || (p.look && p.strength) ? null : 'plain';
  if (tool === 'gif') return p.end - p.start >= 0.5 && p.end - p.start <= 15 && (!src.dur || p.end <= src.dur + 0.5) ? null : 'gif';
  if (tool === 'cut_video' && p.cut === 'split' && p.every) return !src.dur ? 'length' : src.dur > p.every + 1 && src.dur <= p.every * 20 ? null : 'every';
  if (tool === 'photos') return src.dur > 0 && p.start >= src.dur || (p.parts > 1 && !(p.end > p.start)) || (src.dur > 0 && p.end > src.dur + 0.5) ? 'time' : null;
  if (isCut(tool) && p.cut === 'split') return !src.dur ? 'length' : src.dur >= p.parts ? null : 'short';
  if (isCut(tool) && p.cut !== 'silence') {
    if (!(p.end > p.start) || (src.dur > 0 && p.end > src.dur + 0.5)) return 'time';
    if (p.cut === 'remove' && src.dur > 0 && src.dur - (Math.min(p.end, src.dur) - p.start) < 1) return 'all';      // under a second left
  }
  return null;
}
export const jobBody = (tool: ToolId, src: Src, p: Picks) => ({
  type: tool, src: src.url, format: p.format,
  ...(tool === 'colour' ? { temp: p.temp, tint: p.tint, ...(p.look ? { look: p.look, strength: p.strength } : {}) } : {}), ...(tool === 'gif' ? { start: p.start, end: p.end } : {}),
  ...(asksQuality(tool) ? { quality: p.quality, ...(p.fps ? { fps: p.fps } : {}) } : {}),
  ...(isCut(tool) ? { cut: p.cut, ...(p.cut === 'split' ? (p.every ? { every: p.every } : { parts: p.parts }) : p.cut === 'silence' ? {} : { start: p.start, end: p.end }) } : {}),
  ...(tool === 'photos' ? { start: p.start, parts: p.parts, ...(p.parts > 1 ? { end: p.end } : {}) } : {}),
  ...(tool !== 'photos' && tool !== 'gif' && !isVideo(tool) && p.format !== 'wav' ? { bitrate: p.bitrate } : {}),
  ...((isVideo(tool) || tool === 'gif') && p.plain ? { watermark: 'none' } : {}),
  ...(p.ads ? { forAds: true, title: src.name.slice(0, 120) } : {}),
});
/** "Also save the sound": a second request for the same video, when that tool is open too. */
export const soundBody = (src: Src, t: Tools) => { const i = t.tools.convert_audio; return i ? jobBody('convert_audio', src, firstPicks(i, t, src.dur)) : null; };
export const waits = (j: StudioJob) => j.status === 'queued' || j.status === 'running';
/** Seconds until the list is asked for again: often at first, then rarely (a 2-hour video takes long). */
export const nextAsk = (n: number) => Math.min(60, 4 + n * 2);
/** Photos: one request for each when they are changed, one for all when they become a PDF. */
export const photoBodies = (tool: ToolId, list: Photo[], p: Picks) => tool === 'photos_pdf' ? [{ type: tool, srcs: list.map(x => x.url) }] : list.map(x => ({ type: tool, src: x.url, format: p.format, size: p.size }));
/** Parts of one split that are all ready, in order: they can go up as Moods. */
export function moodSets(jobs: StudioJob[]): StudioJob[][] {
  const by = new Map<string, StudioJob[]>(); for (const j of jobs) if (j.type === 'cut_video' && j.set) by.set(j.set, [...(by.get(j.set) ?? []), j]);
  return [...by.values()].map(v => [...v].sort((a, b) => (a.part ?? 0) - (b.part ?? 0))).filter(v => v.length === v[0].parts && v.every((j, i) => j.part === i + 1 && j.status === 'done' && j.out));
}
