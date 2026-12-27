// The rules of the new look's three live demos (features.landingRing, OFF). Pure, so they can be tested. The app has its own copy (mobile/src/engines/arcRules.ts, printRules.ts).
/** People made by us in 3D, and lines written as examples; nobody real. */
export const HOURS = [
  { who: 'Ishaan', h: 6.5, w: 'Ran before the sun did.' }, { who: 'Nila', h: 9.2, w: 'Coffee first. Then people.' }, { who: 'Zoya', h: 12, w: 'Found the best wall in Salem.' },
  { who: 'Dev', h: 14.6, w: 'It works. Nobody touch it.' }, { who: 'Riya', h: 17.1, w: 'Tent up. Phone down.' }, { who: 'Tara', h: 19.2, w: 'New steps for Pongal night.' },
  { who: 'Kabir', h: 21.2, w: 'Rooftop is open.' }, { who: 'Ayesha', h: 23.3, w: 'One more edit. I promise.' }];
export const FIRST = 6, LAST = 24;
const angle = (h: number) => Math.PI * (1 - (h - FIRST) / (LAST - FIRST));
/** Where an hour stands on the ring, in per cent of the box. */
export const place = (h: number): [number, number] => [50 + 41 * Math.cos(angle(h)), 69 - 52 * Math.sin(angle(h))];
/** The hour under a finger at x, y (per cent of the box); below the ring it stays at its nearer end. */
export const hourAt = (x: number, y: number): number => Math.max(FIRST, Math.min(LAST, FIRST + (1 - Math.atan2(Math.max(0, 69 - y) / 52, (x - 50) / 41) / Math.PI) * (LAST - FIRST)));
export const nearest = (h: number): number => HOURS.reduce((b, x, k) => (Math.abs(x.h - h) < Math.abs(HOURS[b].h - h) ? k : b), 0);
export function clock(h: number): string { const m = Math.round(h * 60), hr = Math.floor(m / 60) % 24; return `${((hr + 11) % 12) + 1}:${String(m % 60).padStart(2, '0')} ${hr < 12 ? 'am' : 'pm'}`; }
const SKY: [number, string, string, string][] = [[6, '#ff9a5c', '#ffd49a', '#7aa8ff'], [9, '#2f8bff', '#9ad0ff', '#d9f0ff'], [13, '#1f6fff', '#63b4ff', '#bfe4ff'], [17, '#ff7a3c', '#ffb45c', '#8f5bd6'], [19, '#c7407a', '#ff8a5c', '#3a1f7a'], [22, '#0a1140', '#1d2c86', '#3a2a8f']];
export const sky = (h: number) => SKY.reduce((a, b) => (Math.abs(b[0] - h) < Math.abs(a[0] - h) ? b : a));

const SETS = [['#2f6bff', '#ffb21e', '#ffffff', '#0a1a4f'], ['#ff5a4a', '#ffd9c7', '#2a0a3a', '#ffb21e'], ['#c8f04a', '#0f2a1c', '#ffffff', '#2f6bff'], ['#b99cff', '#24104f', '#ffb21e', '#fff3d6'], ['#ff7ac2', '#3a0a3c', '#ffe45c', '#ffffff'], ['#0fb5a6', '#052c33', '#ffcf5c', '#eafff8'], ['#ff8a1f', '#5a0f2e', '#fff0d0', '#2f6bff'], ['#8fd3ff', '#0b2c6b', '#ff5a4a', '#ffffff'], ['#f5efe2', '#1b1b1b', '#ff4d2e', '#2f6bff'], ['#6b2cff', '#d6ff4a', '#ffffff', '#160638'], ['#ff3d5a', '#ffd43d', '#ffffff', '#3b0718'], ['#19d3ff', '#102a43', '#ffb21e', '#ffffff']];
function chance(s: string) { let h = 2166136261; for (const c of s.toLowerCase()) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return () => { h = Math.imul(h ^ (h >>> 15), 2246822507); h = Math.imul(h ^ (h >>> 13), 3266489909); return ((h ^= h >>> 16) >>> 0) / 4294967296; }; }
export type Tile = { x: number; y: number; bg: string } & ({ kind: 'arcs'; line: string; flip: boolean } | { kind: 'logo'; line: string; dot: string; turn: number } | { kind: 'dot'; line: string; r: number });
/** The pattern of a name: rings and dots of the logo as tiles. The same name always gives the same one. The name only seeds numbers and is never drawn from. */
export function tiles(who: string, cols: number, rows: number): Tile[] {
  const pick = chance('set ' + who); pick(); pick(); const C = SETS[Math.floor(pick() * SETS.length)], r = chance(who), kind = Math.floor(r() * 3), out: Tile[] = [];
  for (let y = 0; y < rows; y++) for (let x = 0; x < cols; x++) {
    const k = r(), dark = r() < 0.42, bg = dark ? C[1] : C[0], line = dark ? C[0] : C[2] === '#ffffff' ? C[1] : C[2];
    if (k < 0.56 + kind * 0.08) out.push({ x, y, bg, kind: 'arcs', line, flip: r() < 0.5 });
    else if (k < 0.86) out.push({ x, y, bg, kind: 'logo', line, turn: Math.floor(r() * 4) * 90, dot: C[2] === bg ? C[3] : dark ? '#ffb21e' : C[3] });
    else out.push({ x, y, bg, kind: 'dot', line, r: 8 + r() * 9 });
  }
  return out;
}
export const FEELINGS: [string, string][] = [['Obsessed', '#ff4d6d'], ['Iconic', '#ffb21e'], ['Crying', '#36a2ff'], ['Calm', '#17b890'], ['Unreal', '#a06bff']];

/** The room of the Hangout demo: who stands where, in per cent of the floor. */
export const FLOOR: [string, number, number][] = [['Dev', 18, 26], ['Riya', 80, 24], ['Kabir', 24, 74], ['Tara', 78, 72]];
export const walk = (at: [number, number], dx: number, dy: number): [number, number] => [Math.max(8, Math.min(92, at[0] + dx)), Math.max(12, Math.min(90, at[1] + dy))];
/** How loud each one is from here: 1 beside you, 0 on the other side. */
export const hear = (at: [number, number]) => FLOOR.map(([who, x, y]) => ({ who, loud: Math.max(0, Math.min(1, 1.25 - Math.hypot(x - at[0], y - at[1]) / 45)) }));
/** The drawn map of the VibeMap demo, with the app's own groups. */
export const PINS: [group: string, x: number, y: number][] = [['Food', 22, 30], ['Food', 62, 66], ['Food', 78, 34], ['Shops', 34, 56], ['Shops', 70, 20], ['Fuel', 88, 60], ['Fuel', 14, 78], ['Hospital and pharmacy', 48, 26], ['Hospital and pharmacy', 40, 82], ['Hills and views', 84, 84], ['Hills and views', 10, 14]];
export const GROUPS = [...new Set(PINS.map(p => p[0]))];
export const and = (l: readonly string[]) => (l.length < 2 ? l.join('') : `${l.slice(0, -1).join(', ')} and ${l[l.length - 1]}`);
export const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
