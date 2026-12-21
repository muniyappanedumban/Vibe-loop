// Safe-zone check (owner 21 Dec, idea 6; features.studioSafeZone, OFF): on tall films the app's buttons cover the bottom, the top strip and the right edge.
// Pure: what sits there, and the change that moves it out. Wide films (16:9, 1:1) have no buttons over the picture.
import * as E from './studioEdit';

export type Unsafe = { key: string; kind: 'captions' | 'overlay' | 'broll'; label: string; at: number; fix: (q: E.Project) => E.Project };
export const BOTTOM = 0.8, TOP = 0.07, RIGHT = 0.86;

export function unsafeParts(p: E.Project): Unsafe[] {
  if (p.shape !== '9:16' && p.shape !== '4:5') return [];
  const out: Unsafe[] = [];
  if (p.captions.place === 'bottom' && E.items(p, 'captions').length) out.push({ key: 'captions', kind: 'captions', label: '', at: 0, fix: q => ({ ...q, captions: { ...q.captions, place: 'middle' } }) });
  for (const x of E.items(p, 'overlay')) {
    const y = Number(x.layer?.y ?? 0.5), xx = Number(x.layer?.x ?? 0.5);
    if (y > BOTTOM || y < TOP || xx > RIGHT) out.push({ key: x.id, kind: 'overlay', label: String(x.layer?.value ?? '').slice(0, 20), at: x.at,
      fix: q => E.setItem(q, 'overlay', x.id, { layer: { ...x.layer, y: Math.min(BOTTOM - 0.05, Math.max(TOP + 0.05, y)), ...(xx > RIGHT ? { x: RIGHT - 0.06 } : {}) } }) });
  }
  for (const x of E.items(p, 'broll')) {
    const wd = Number(x.w ?? 1), y = Number(x.y ?? 0.5), h = wd / 2;
    if (wd < 1 && (y + h / 2 > BOTTOM || y - h / 2 < TOP)) out.push({ key: x.id, kind: 'broll', label: String(x.name ?? '').slice(0, 20), at: x.at,
      fix: q => E.setItem(q, 'broll', x.id, { y: Math.min(BOTTOM - h / 2 - 0.02, Math.max(TOP + h / 2 + 0.02, y)) }) });
  }
  return out;
}
