// Game maker (features.gameMaker, OFF): the rules of the games a person makes. Numbers only, no phone and no screen here, so all of it is tested (test/engines26.test.ts).
// The field is always 100 wide and 140 high; the page makes it as big as the screen allows. Server: backend/app/made_games.py.
export type Kind = 'catch' | 'jump' | 'tap' | 'quiz';
export type Ask = { q: string; options: string[]; right: number };
export type Game = { id: string; title: string; kind: Kind; hero: string; thing: string; bad: string; look: string; speed: number; secs: number; asks: Ask[] };
export const W = 100, H = 140, GROUND = 118, HERO = 20, THING = 14, LIVES = 3, JUMP_X = 22, MOST = 10;
export type Thing = { slot: number; x: number; y: number; vx: number; vy: number; bad: boolean; /** when it goes away by itself (tap) */ until: number; passed: boolean };
export type Cue = 'good' | 'bad' | 'jump' | 'over';
export type World = { kind: Kind; speed: number; secs: number; t: number; points: number; lives: number; x: number; y: number; vy: number; things: Thing[]; nextAt: number; over: boolean; streak: number };
export const newWorld = (g: Pick<Game, 'kind' | 'speed' | 'secs'>): World => ({ kind: g.kind, speed: g.speed, secs: g.secs, t: 0, points: 0, lives: LIVES, x: g.kind === 'jump' ? JUMP_X : W / 2, y: GROUND - HERO / 2, vy: 0, things: [], nextAt: 0.7, over: false, streak: 0 });

/** Where the finger is: the hero goes there, but not faster than it can run. */
export const runTo = (w: World, x: number, sec: number): void => { const to = Math.max(HERO / 2, Math.min(W - HERO / 2, x)), most = 190 * sec; w.x += Math.max(-most, Math.min(most, to - w.x)); };
/** A jump starts only from the ground. The higher second half of a long press isn't needed: one tap is one jump, always the same height. */
export function jump(w: World): boolean { if (w.kind !== 'jump' || w.over || w.y < GROUND - HERO / 2 - 0.5) return false; w.vy = -148; return true; }
/** A jump takes 0.9 s, so two things on the ground never come closer than this: whoever jumps in time is never caught. */
const FAIR = 1.05;
const free = (w: World): number => { for (let i = 0; i < MOST; i++) if (!w.things.some(t => t.slot === i)) return i; return -1; };
/** How hard it is now: the chosen speed, and a little more towards the end. */
export const pace = (w: World): number => (0.75 + 0.25 * w.speed) * (1 + 0.45 * Math.min(1, w.t / w.secs));

function spawn(w: World, rnd: () => number): void {
  const slot = free(w); if (slot < 0) return; const p = pace(w), bad = rnd() < (w.kind === 'jump' ? 0.68 : 0.24);
  if (w.kind === 'catch') { w.things.push({ slot, x: THING / 2 + rnd() * (W - THING), y: -THING, vx: 0, vy: (34 + rnd() * 14) * p, bad, until: Infinity, passed: false }); w.nextAt = w.t + (0.62 + rnd() * 0.4) / p; }
  else if (w.kind === 'jump') { w.things.push({ slot, x: W + THING, y: bad ? GROUND - THING / 2 : GROUND - 44 - rnd() * 8, vx: -50 * p, vy: 0, bad, until: Infinity, passed: false }); w.nextAt = w.t + Math.max(FAIR, (1.15 + rnd() * 0.9) / p); }
  else { // tap: never on top of another one
    for (let i = 0; i < 8; i++) { const x = THING + rnd() * (W - 2 * THING), y = 24 + rnd() * (H - 48); if (w.things.some(t => Math.hypot(t.x - x, t.y - y) < THING * 1.5)) continue; w.things.push({ slot, x, y, vx: 0, vy: 0, bad, until: w.t + 1.7 / p, passed: false }); break; }
    w.nextAt = w.t + (0.45 + rnd() * 0.3) / p; }
}
const hurt = (w: World): Cue => { w.lives--; w.streak = 0; if (w.lives <= 0) { w.over = true; return 'over'; } return 'bad'; };
const good = (w: World, n = 1): Cue => { w.streak++; w.points += n + (w.streak % 10 === 0 ? 3 : 0); return 'good'; };      // ten in a row: three more

/** One look forward of `ms`. Says what happened, for the sound and the little shake. */
export function step(w: World, ms: number, rnd: () => number = Math.random): Cue[] {
  const out: Cue[] = []; if (w.over || w.kind === 'quiz') return out; const sec = Math.min(50, ms) / 1000; w.t += sec;
  if (w.kind === 'jump') { w.vy += 330 * sec; w.y += w.vy * sec; if (w.y > GROUND - HERO / 2) { w.y = GROUND - HERO / 2; w.vy = 0; } }
  if (w.t >= w.nextAt && w.t < w.secs) spawn(w, rnd);
  const reach = (HERO + THING) / 2 - 3.5, side = w.kind === 'jump' ? 9.5 : reach; const keep: Thing[] = [];      // a runner is judged kindly: only a real touch counts
  for (const o of w.things) {
    o.x += o.vx * sec; o.y += o.vy * sec; const hit = w.kind !== 'tap' && Math.abs(o.x - w.x) < (o.bad ? side : reach) && Math.abs(o.y - w.y) < reach;
    if (hit && !w.over) { out.push(o.bad ? hurt(w) : good(w, w.kind === 'jump' ? 2 : 1)); continue; }
    if (w.kind === 'jump' && o.bad && !o.passed && o.x < w.x - reach) { o.passed = true; out.push(good(w)); }
    if (o.y > H + THING || o.x < -THING || w.t > o.until) { if (w.kind === 'catch' && !o.bad && o.y > H) w.streak = 0; continue; }
    keep.push(o);
  }
  w.things = keep; if (w.t >= w.secs && !w.over) { w.over = true; out.push('over'); } return out;
}
/** A finger on the field in a tap game. Fingers are wide: what is nearest within reach counts. */
export function tapAt(w: World, x: number, y: number): Cue | null {
  if (w.kind !== 'tap' || w.over) return null; const o = w.things.map(t => ({ t, d: Math.hypot(t.x - x, t.y - y) })).filter(a => a.d < THING * 0.9).sort((a, b) => a.d - b.d)[0]?.t; if (!o) return null;
  w.things = w.things.filter(t => t !== o); return o.bad ? hurt(w) : good(w);
}
/** A right answer is worth more the sooner it comes: 10 at once, 4 after ten seconds. A wrong one is worth nothing. */
export const quizPoints = (right: boolean, ms: number): number => (right ? 4 + Math.round(6 * Math.max(0, 1 - ms / 10_000)) : 0);
/** How far the other runner is while a person thinks: it needs eleven seconds for each question. 0 to 1. */
export const EACH_ASK = 11_000;
export const rivalAt = (ms: number, asks: number): number => Math.min(1, ms / (EACH_ASK * Math.max(1, asks)));
/** What is still missing before a game can be kept. '' = nothing. */
export function lacks(g: Pick<Game, 'title' | 'kind' | 'asks'>): '' | 'title' | 'asks' | 'answers' {
  if (g.kind === 'quiz') { const full = g.asks.filter(a => a.q.trim().length > 2); if (full.length < 3) return 'asks'; if (full.some(a => { const o = a.options.map(x => x.trim().toLowerCase()).filter(Boolean); return o.length < 2 || new Set(o).size < o.length || !a.options[a.right]?.trim(); })) return 'answers'; }
  return g.title.trim().length < 2 ? 'title' : '';
}
/** Only whole questions go to the server, without empty answers, and the right one still points to the right words. */
export const cleanAsks = (asks: Ask[]): Ask[] => asks.filter(a => a.q.trim().length > 2).map(a => { const kept = a.options.map((o, i) => ({ o: o.trim(), i })).filter(x => x.o); return { q: a.q.trim(), options: kept.map(x => x.o), right: Math.max(0, kept.findIndex(x => x.i === a.right)) }; });
