// R114 port: pure helpers for the "drawings that move once" (components/MomentArt.tsx). Source: old branch 3b2a4ddac lib/motionMoment.ts.
import SCENES from './momentScenes';

export type Frames = Record<string, [number, number][]>;
export type Scene = { layers: [string, string, string]; moves: [string, string, string]; colours: [string, string, string] };

/** The drawing for a both.moment_* key, or null for a key that has none. */
export function sceneOf(key: string): Scene | null {
  if (!Object.hasOwn(SCENES.rows, key)) return null;
  const [s, m, c] = SCENES.rows[key];
  return Object.hasOwn(SCENES.scenes, s) ? { layers: SCENES.scenes[s], moves: m, colours: c } : null;
}
/** A move's key frames ([progress 0..1, value]) per property; '0' or an unknown move = the layer stands still. */
export const framesOf = (move: string): Frames => (move !== '0' && Object.hasOwn(SCENES.moves, move) ? SCENES.moves[move] : {});
/** The value at the end of the move: what Reduce Motion shows, with nothing played. */
export function finalFrame(f: Frames): Record<string, number> {
  const out: Record<string, number> = {};
  for (const k of Object.keys(f)) out[k] = f[k][f[k].length - 1][1];
  return out;
}
/** One layer as an SVG: the two colours and the light one, gradient ids of its own so two drawings on a page don't share them. */
export function layerXml(x: Scene, i: 0 | 1 | 2, uid: string): string {
  const [a, b, c] = x.colours; const from = [a, b, '#fff'][i], to = [b, '#fff', c][i], line = [a, '#fff', a][i];
  return `<svg viewBox="-6 -2 122 104" xmlns="http://www.w3.org/2000/svg"><defs><linearGradient id="${uid}${i}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${from}"/><stop offset="1" stop-color="${to}"/></linearGradient></defs><g fill="url(#${uid}${i})" stroke="${line}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"${i === 1 ? ' fill-opacity="0.85"' : i === 2 ? ' stroke-opacity="0.5"' : ''}>${x.layers[i]}</g></svg>`;
}
