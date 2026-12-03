// Studio tools (R130/R132 screens 66-69): what is asked of the server for each tool. Pure: no screen, no network.
export type ToolId = 'export' | 'convert_audio' | 'cut_video' | 'cut_audio';
export type ToolInfo = { formats: string[]; qualities?: { id: string; why: string | null }[] };
export type Tools = { ready: boolean; tools: Partial<Record<ToolId, ToolInfo>>; bitrates: number[]; maxSec: number; watermark: string; withoutWatermark: boolean };
export type Src = { url: string; name: string; dur: number };
export type Picks = { quality: string; format: string; fps: number; bitrate: number; start: number; end: number; cut: 'keep' | 'remove'; plain: boolean };
export type StudioJob = { id: string; type: string; status: string; at?: number; size?: number | null; error?: string | null; reason?: string | null; view?: string | null };

export const TOOL_IDS: ToolId[] = ['export', 'convert_audio', 'cut_video', 'cut_audio'];
export const isCut = (t: ToolId) => t === 'cut_video' || t === 'cut_audio';
export const isVideo = (t: ToolId) => t === 'export' || t === 'cut_video';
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
export const firstPicks = (i: ToolInfo, t: Tools, dur: number): Picks => ({ quality: firstQuality(i), format: i.formats[0], fps: 0, bitrate: t.bitrates.includes(192) ? 192 : t.bitrates[0], start: 0, end: dur, cut: 'keep', plain: false });
export type Problem = 'file' | 'long' | 'time' | 'all' | 'quality' | null;
export function problem(tool: ToolId, src: Src | null, p: Picks, maxSec: number): Problem {
  if (!src) return 'file';
  if (src.dur > maxSec) return 'long';
  if (tool === 'export' && !p.quality) return 'quality';
  if (isCut(tool)) {
    if (!(p.end > p.start) || (src.dur > 0 && p.end > src.dur + 0.5)) return 'time';
    if (p.cut === 'remove' && p.start <= 0 && src.dur > 0 && p.end >= src.dur) return 'all';
  }
  return null;
}
export const jobBody = (tool: ToolId, src: Src, p: Picks) => ({
  type: tool, src: src.url, format: p.format,
  ...(tool === 'export' ? { quality: p.quality, ...(p.fps ? { fps: p.fps } : {}) } : {}),
  ...(isCut(tool) ? { start: p.start, end: p.end, cut: p.cut } : {}),
  ...(!isVideo(tool) && p.format !== 'wav' ? { bitrate: p.bitrate } : {}),
  ...(isVideo(tool) && p.plain ? { watermark: 'none' } : {}),
});
export const waits = (j: StudioJob) => j.status === 'queued' || j.status === 'running';
/** Seconds until the list is asked for again: often at first, then rarely (a 2-hour video takes long). */
export const nextAsk = (n: number) => Math.min(60, 4 + n * 2);
