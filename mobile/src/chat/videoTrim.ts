// CALLS_15DEC #13: pure helper for VideoTrimSheet, tested in node.
/** What the server is asked for; null when nothing changed (the video is sent as it is). */
export function clipBody(url: string, dur: number, start: number, end: number, mute: boolean, cover: boolean, layers: Record<string, unknown>[] = []): Record<string, unknown> | null {
  const s = Math.max(0, Math.round(start * 10) / 10), e = Math.min(dur, Math.round(end * 10) / 10);
  if (s <= 0 && e >= dur - 0.05 && !mute && !cover && !layers.length) return null;
  return { url, start: s, end: e, mute, ...(cover ? { coverAt: Math.round(((s + e) / 2) * 10) / 10 } : {}), ...(layers.length ? { layers } : {}) };
}

