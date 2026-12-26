// The loop print (features.loopPrint, OFF): the ring and the dot of our logo laid like tiles, so that the lines run on and on. The @name makes the pattern:
// the same name always gives the same print, on every phone. Nothing is sent or stored. No phone and no network here (test/look27.test.ts).
export const PRINT_SETS: readonly { id: string; c: readonly [string, string, string, string] }[] = [
  { id: 'loopvib', c: ['#2f6bff', '#ffb21e', '#ffffff', '#0a1a4f'] }, { id: 'coral', c: ['#ff5a4a', '#ffd9c7', '#2a0a3a', '#ffb21e'] }, { id: 'lime', c: ['#c8f04a', '#0f2a1c', '#ffffff', '#2f6bff'] },
  { id: 'lilac', c: ['#b99cff', '#24104f', '#ffb21e', '#fff3d6'] }, { id: 'bubble', c: ['#ff7ac2', '#3a0a3c', '#ffe45c', '#ffffff'] }, { id: 'lagoon', c: ['#0fb5a6', '#052c33', '#ffcf5c', '#eafff8'] },
  { id: 'marigold', c: ['#ff8a1f', '#5a0f2e', '#fff0d0', '#2f6bff'] }, { id: 'sky', c: ['#8fd3ff', '#0b2c6b', '#ff5a4a', '#ffffff'] }, { id: 'paper', c: ['#f5efe2', '#1b1b1b', '#ff4d2e', '#2f6bff'] },
  { id: 'ultra', c: ['#6b2cff', '#d6ff4a', '#ffffff', '#160638'] }, { id: 'cherry', c: ['#ff3d5a', '#ffd43d', '#ffffff', '#3b0718'] }, { id: 'ice', c: ['#19d3ff', '#102a43', '#ffb21e', '#ffffff'] }];
export const PRINT_IDS: string[] = PRINT_SETS.map(s => s.id);
/** "@Meera.Loops" and "meera.loops" are one person. */
const bare = (who: string) => who.normalize('NFC').trim().replace(/^@+/, '').toLowerCase();
const roll = (s: string) => {
  let h = 2166136261; for (const c of s) h = Math.imul(h ^ c.codePointAt(0)!, 16777619);
  return () => { h = Math.imul(h ^ (h >>> 15), 2246822507); h = Math.imul(h ^ (h >>> 13), 3266489909); return ((h ^= h >>> 16) >>> 0) / 4294967296; };
};
/** The sets staff left open; none left counts as all. */
export const openSets = (ids: readonly string[]) => { const l = PRINT_SETS.filter(s => ids.includes(s.id)); return l.length ? l : [...PRINT_SETS]; };
/** The colours that belong to a name. */
export const ownSet = (who: string, ids: readonly string[] = PRINT_IDS): string => { const l = openSets(ids), r = roll('set ' + bare(who)); r(); r(); return l[Math.floor(r() * l.length)]!.id; };
export type PrintArt = { w: number; h: number; fills: { c: string; d: string }[]; lines: { c: string; w: number; d: string }[]; dots: { c: string; d: string }[] };
const TILE = 40, n1 = (x: number) => String(Math.round(x * 10) / 10);
const round = (x: number, y: number, r: number) => `M${n1(x - r)} ${n1(y)}a${n1(r)} ${n1(r)} 0 1 0 ${n1(2 * r)} 0a${n1(r)} ${n1(r)} 0 1 0 ${n1(-2 * r)} 0Z`;
/** The whole print as a few long lines, one per colour, so that a phone draws about ten shapes and not two hundred. */
export function printOf(who: string, setId: string, cols = 6, rows = 8): PrintArt {
  const r = roll(bare(who)), C = (PRINT_SETS.find(s => s.id === setId) ?? PRINT_SETS[0]!).c, often = 0.56 + Math.floor(r() * 3) * 0.08;
  const fills = new Map<string, string>(), lines = new Map<string, string>(), dots = new Map<string, string>(); const add = (m: Map<string, string>, k: string, d: string) => m.set(k, (m.get(k) ?? '') + d);
  for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) {
    const X = x * TILE, Y = y * TILE, k = r(), dark = r() < 0.42, ground = dark ? C[1] : C[0], ink = dark ? C[0] : C[2] === '#ffffff' ? C[1] : C[2], turn = r();
    add(fills, ground, `M${X} ${Y}h${TILE + 0.5}v${TILE + 0.5}h${-TILE - 0.5}Z`);
    if (k < often) add(lines, ink + '|9', turn < 0.5 ? `M${X + 20} ${Y}A20 20 0 0 1 ${X} ${Y + 20}M${X + 20} ${Y + 40}A20 20 0 0 1 ${X + 40} ${Y + 20}` : `M${X + 20} ${Y}A20 20 0 0 0 ${X + 40} ${Y + 20}M${X} ${Y + 20}A20 20 0 0 1 ${X + 20} ${Y + 40}`);
    else if (k < 0.86) {      // our sign: the open ring round the dot, turned one of four ways
      const a = Math.floor(turn * 4) * Math.PI / 2, at = (px: number, py: number) => `${n1(X + 20 + (px - 20) * Math.cos(a) - (py - 20) * Math.sin(a))} ${n1(Y + 20 + (px - 20) * Math.sin(a) + (py - 20) * Math.cos(a))}`;
      add(lines, ink + '|4.2', `M${at(16.8, 9.2)}A11.3 11.3 0 1 0 ${at(30.6, 16.1)}`); add(dots, C[2] === ground ? C[3] : dark ? C[2] : C[3], round(X + 20, Y + 20, 4.7));
    } else add(dots, ink, round(X + 20, Y + 20, 8 + turn * 9));
  }
  return { w: cols * TILE, h: rows * TILE, fills: [...fills].map(([c, d]) => ({ c, d })), lines: [...lines].map(([k, d]) => ({ c: k.split('|')[0]!, w: Number(k.split('|')[1]), d })), dots: [...dots].map(([c, d]) => ({ c, d })) };
}
