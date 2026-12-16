// Three small games of our own (owner, 16 Dec; each OFF): a race, a railway yard, a wrestling ring. Pure rules, no imports (test/arcade.test.ts).
// One step takes the time since the last one, so a slow phone plays the same game as a fast one. No money, no prizes; nobody is hurt: a bump only slows the car, a bout ends at the edge of the ring.
export type Rnd = () => number;

// ---------- Highway Dash: three lanes, get to the end with a car that still runs ----------
export const ROAD = { length: 1500, lives: 3, see: 120, slow: 22, fast: 40, other: 9, safeMs: 1300 };
export type Other = { id: number; lane: number; z: number; kind: 'auto' | 'bus' | 'lorry' };
export type Road = { lane: number; dist: number; lives: number; safe: number; others: Other[]; next: number; n: number; bumps: number; over: 'won' | 'lost' | null };
export const roadNew = (): Road => ({ lane: 1, dist: 0, lives: ROAD.lives, safe: 0, others: [], next: 60, n: 0, bumps: 0, over: null });
export const roadSpeed = (s: Road) => (s.safe > 0 ? ROAD.slow * 0.6 : ROAD.slow + (ROAD.fast - ROAD.slow) * Math.min(1, s.dist / ROAD.length));
export const steer = (s: Road, by: -1 | 1): Road => (s.over ? s : { ...s, lane: Math.max(0, Math.min(2, s.lane + by)) });
export function roadStep(s: Road, ms: number, rnd: Rnd): Road {
  if (s.over) return s; const t = ms / 1000, v = roadSpeed(s); let { lives, safe, bumps, next, n } = s; const dist = s.dist + v * t; safe = Math.max(0, safe - ms);
  let others = s.others.map(o => ({ ...o, z: o.z - (v - ROAD.other) * t })).filter(o => o.z > -14);
  const hit = safe ? undefined : others.find(o => o.lane === s.lane && o.z < 5 && o.z > -5);
  if (hit) { lives--; bumps++; safe = ROAD.safeMs; others = others.filter(o => o !== hit); }
  next -= v * t;
  if (next <= 0 && dist < ROAD.length - ROAD.see) {      // one lane is always free
    const free = Math.floor(rnd() * 3), two = rnd() < 0.45; const lanes = [0, 1, 2].filter(l => l !== free); const use = two ? lanes : [lanes[Math.floor(rnd() * 2)]];
    for (const lane of use) others.push({ id: ++n, lane, z: ROAD.see, kind: (['auto', 'bus', 'lorry'] as const)[Math.floor(rnd() * 3)] });
    next = 46 + rnd() * 26;
  }
  return { lane: s.lane, dist: Math.min(dist, ROAD.length), lives, safe, others, next, n, bumps, over: lives <= 0 ? 'lost' : dist >= ROAD.length ? 'won' : null };
}

// ---------- Signal Express: two points, three platforms, each train to its own ----------
export const RAIL = { trains: 15, lives: 3, a: 0.36, b: 0.62 };
export type Train = { id: number; want: 0 | 1 | 2; x: number; a?: 0 | 1; b?: 0 | 1 };
export type Rail = { a: 0 | 1; b: 0 | 1; trains: Train[]; sent: number; right: number; lives: number; next: number; last: 'right' | 'wrong' | null; over: 'won' | 'lost' | null };
export const railNew = (): Rail => ({ a: 0, b: 0, trains: [], sent: 0, right: 0, lives: RAIL.lives, next: 600, last: null, over: null });
/** Where a train goes: the first points up = platform 1; down, then the second points up = 2, down = 3. */
export const railWay = (a: 0 | 1, b: 0 | 1): 0 | 1 | 2 => (a === 0 ? 0 : b === 0 ? 1 : 2);
export const points = (s: Rail, k: 'a' | 'b'): Rail => (s.over ? s : { ...s, [k]: s[k] ? 0 : 1 } as Rail);
export function railStep(s: Rail, ms: number, rnd: Rnd): Rail {
  if (s.over) return s; const go = Math.min(1, s.sent / RAIL.trains); const v = (0.12 + 0.08 * go) * ms / 1000; let { right, lives, sent, next, last } = s; const trains: Train[] = [];
  for (const t of s.trains) {
    const x = t.x + v; const n: Train = { ...t, x }; if (t.x < RAIL.a && x >= RAIL.a) n.a = s.a; if (n.a === 1 && t.x < RAIL.b && x >= RAIL.b) n.b = s.b;
    if (x < 1) { trains.push(n); continue; }
    if (railWay(n.a ?? 0, n.b ?? 0) === t.want) { right++; last = 'right'; } else { lives--; last = 'wrong'; }
  }
  next -= ms; if (next <= 0 && sent < RAIL.trains) { trains.push({ id: ++sent, want: Math.floor(rnd() * 3) as 0 | 1 | 2, x: 0 }); next = 3000 - 1100 * go; }
  return { a: s.a, b: s.b, trains, sent, right, lives, next, last, over: lives <= 0 ? 'lost' : sent >= RAIL.trains && !trains.length ? 'won' : null };
}

// ---------- Akhada Bout: read the other wrestler and answer in time ----------
export type Cue = 'rush' | 'lean' | 'low'; export type Answer = 'side' | 'push' | 'hold';
/** A rush is met by a side step, a lean back by a push, a low grab by holding down. */
export const BEATS: Record<Cue, Answer> = { rush: 'side', lean: 'push', low: 'hold' };
export const RING = { edge: 4, rounds: 2, slowMs: 1700, fastMs: 900, restMs: 700 };
export type Bout = { pos: number; mine: number; theirs: number; cue: Cue | null; left: number; full: number; turns: number; last: 'good' | 'great' | 'late' | 'wrong' | null; over: 'won' | 'lost' | null };
export const boutNew = (): Bout => ({ pos: 0, mine: 0, theirs: 0, cue: null, left: RING.restMs, full: RING.restMs, turns: 0, last: null, over: null });
const moved = (s: Bout, by: number, last: Bout['last']): Bout => {
  const pos = s.pos + by; const out = pos >= RING.edge ? 1 : pos <= -RING.edge ? -1 : 0; const mine = s.mine + (out > 0 ? 1 : 0), theirs = s.theirs + (out < 0 ? 1 : 0);
  return { ...s, pos: out ? 0 : pos, mine, theirs, cue: null, left: RING.restMs, full: RING.restMs, turns: s.turns + 1, last, over: mine >= RING.rounds ? 'won' : theirs >= RING.rounds ? 'lost' : null };
};
export function boutStep(s: Bout, ms: number, rnd: Rnd): Bout {
  if (s.over) return s; const left = s.left - ms; if (left > 0) return { ...s, left };
  if (s.cue) return moved(s, -1, 'late');
  const full = Math.max(RING.fastMs, RING.slowMs - s.turns * 50); return { ...s, cue: (['rush', 'lean', 'low'] as const)[Math.min(2, Math.floor(rnd() * 3))], left: full, full };
}
/** A tap before the other one moves counts for nothing. A right answer in the first half of the time is worth two steps. */
export function answer(s: Bout, a: Answer): Bout {
  if (s.over || !s.cue) return s; if (BEATS[s.cue] !== a) return moved(s, -1, 'wrong');
  return s.left > s.full / 2 ? moved(s, 2, 'great') : moved(s, 1, 'good');
}

// ---------- the time and age the admin chose ----------
export type ArcadeRules = { open: boolean; why: 'off' | 'age' | null; minutesADay: number | null };
/** Seconds left today, or null when the admin set no limit. */
export const secondsLeft = (r: ArcadeRules | null, played: number): number | null => (r?.minutesADay ? Math.max(0, r.minutesADay * 60 - played) : null);
