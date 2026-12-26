// Town wall (features.townWall, OFF): the sums of the picture a town makes together. No phone and no network here (test/engines26.test.ts). Server: backend/app/town_mural.py.
/** A wall is size × size letters: '.' is empty, 'a' the first colour of the wall, 'b' the second. */
export type Tile = [x: number, y: number, c: string];
/** One line for each colour, made of whole runs: a wall of fourteen thousand tiles is drawn as sixteen shapes. */
export function pathsOf(tiles: string, n: number): [string, string][] {
  const out = new Map<string, string[]>();
  for (let y = 0; y < n; y++) for (let x = 0; x < n;) { const c = tiles[y * n + x]; let to = x + 1; while (to < n && tiles[y * n + to] === c) to++; if (c !== '.' && c !== undefined) { let l = out.get(c); if (!l) out.set(c, l = []); l.push(`M${x} ${y}h${to - x}v1h${x - to}z`); } x = to; }
  return [...out].sort(([a], [b]) => (a < b ? -1 : 1)).map(([c, l]) => [c, l.join('')]);
}
/** The wall with some tiles changed. Tiles that are not on it are left out. */
export function change(tiles: string, n: number, list: Tile[]): string {
  if (!list.length) return tiles; const a = [...tiles]; for (const [x, y, c] of list) if (x >= 0 && y >= 0 && x < n && y < n && c.length === 1) a[y * n + x] = c; return a.join('');
}
/** The corner of the part that the magnifier shows: `r` tiles around the chosen one, but never past the edge. */
export const corner = (at: number, n: number, r: number): number => Math.max(0, Math.min(n - Math.min(n, 2 * r + 1), at - r));
/** Which tile a finger points at. */
export const tileAt = (px: number, size: number, n: number): number => Math.max(0, Math.min(n - 1, Math.floor(px / size * n)));
export const filled = (tiles: string): number => { let k = 0; for (const c of tiles) if (c !== '.') k++; return k; };
export const colourOf = (colours: string[], c: string): string | null => (c === '.' ? null : colours[c.charCodeAt(0) - 97] ?? null);
/** Dark or white, whichever can be read on this colour. */
export function inkOn(hex: string): string { const v = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255).map(x => (x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4)); return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2] > 0.32 ? '#0E1838' : '#FFFFFF'; }
