// Rules of the chain film ring (ChainRing.tsx). Pure (tested).
/** More parts than this are too thin to tell apart: one ring that fills up instead. */
export const PIECES = 24;
/** Where one part starts on the ring and how long it is drawn, with a gap between two parts. One part = the whole ring. */
export function ringPiece(i: number, n: number, long: number): { from: number; on: number } {
  if (n <= 1) return { from: 0, on: long };
  const one = long / n, gap = Math.min(one * 0.45, long * 0.035); return { from: i * one + gap / 2, on: one - gap };
}
/** The first part of each person, in the order they joined. */
export function firsts(frames: { by: string; user?: { id?: string } | null }[]): number[] {
  const seen = new Set<string>(), out: number[] = []; frames.forEach((f, i) => { const w = f.by === 'me' ? 'me' : f.user?.id ?? f.by; if (!seen.has(w)) { seen.add(w); out.push(i); } }); return out;
}
