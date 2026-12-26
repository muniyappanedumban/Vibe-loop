// The pose coach (features.poseCoach): what a body in front of the camera does. The camera page sends 33 points of the body 12 times a second, in millimetres from the middle of the hips (down is plus) with how surely each is
// seen; the rules here count a move and say whether a pose is held. Only angles are used, so tall and short people count the same. Pure, tested in test/pose.test.ts.
export type Points = number[];      // x, y, z, seen in % for each of the 33 points
export type MoveId = 'squat' | 'lunge' | 'pushup' | 'arms' | 'jack' | 'tree' | 'warrior' | 'chair' | 'mountain' | 'plank';
export const MOVES: { id: MoveId; hold: boolean }[] = [{ id: 'squat', hold: false }, { id: 'lunge', hold: false }, { id: 'pushup', hold: false }, { id: 'arms', hold: false }, { id: 'jack', hold: false },
  { id: 'mountain', hold: true }, { id: 'tree', hold: true }, { id: 'warrior', hold: true }, { id: 'chair', hold: true }, { id: 'plank', hold: true }];
export const holds = (id: MoveId): boolean => MOVES.find(m => m.id === id)!.hold;
export type Tip = 'all' | 'lower' | 'straight' | 'arms' | 'knee' | 'leg' | 'apart' | 'side' | null;      // what the coach says next
const SEEN = 45, L = { sh: 11, el: 13, wr: 15, hip: 23, kn: 25, an: 27 }, R = { sh: 12, el: 14, wr: 16, hip: 24, kn: 26, an: 28 };
type Side = typeof L;

const at = (p: Points, i: number) => [p[i * 4]!, p[i * 4 + 1]!, p[i * 4 + 2]!] as const;
const sees = (p: Points, ...l: number[]) => l.every(i => p[i * 4 + 3]! >= SEEN);
const far = (p: Points, a: number, b: number) => { const x = at(p, a), y = at(p, b); return Math.hypot(x[0] - y[0], x[1] - y[1], x[2] - y[2]); };
/** The angle at b between a and c, in degrees. */
export function angle(p: Points, a: number, b: number, c: number): number {
  const A = at(p, a), B = at(p, b), D = at(p, c), u = A.map((v, i) => v - B[i]!), w = D.map((v, i) => v - B[i]!), n = Math.hypot(...u) * Math.hypot(...w); if (!n) return 180;
  return (Math.acos(Math.max(-1, Math.min(1, u.reduce((s, v, i) => s + v * w[i]!, 0) / n))) * 180) / Math.PI;
}
const knee = (p: Points, s: Side) => angle(p, s.hip, s.kn, s.an), elbow = (p: Points, s: Side) => angle(p, s.sh, s.el, s.wr), arm = (p: Points, s: Side) => angle(p, s.hip, s.sh, s.wr), body = (p: Points, s: Side) => angle(p, s.sh, s.hip, s.an);
const legs = (p: Points, s: Side) => sees(p, s.hip, s.kn, s.an), hands = (p: Points, s: Side) => sees(p, s.sh, s.wr, s.hip), both = (p: Points, f: (p: Points, s: Side) => boolean) => f(p, L) && f(p, R);
/** Of two sides the one the camera sees better. */
const near = (p: Points): Side => (L.sh && p[L.sh * 4 + 3]! + p[L.hip * 4 + 3]! + p[L.an * 4 + 3]! >= p[R.sh * 4 + 3]! + p[R.hip * 4 + 3]! + p[R.an * 4 + 3]! ? L : R);
const lying = (p: Points, s: Side) => Math.abs(at(p, s.sh)[1] - at(p, s.an)[1]) < far(p, s.sh, s.an) * 0.55;
const mean = (a: number, b: number) => (a + b) / 2;

/** How far into a move the body is, 0 (begin) to 1 (as deep as it should go); null: the camera does not see enough. */
export function depth(id: MoveId, p: Points): { d: number; tip: Tip } | null {
  const s = near(p), part = (v: number, from: number, to: number) => Math.max(0, Math.min(1, (v - from) / (to - from)));
  switch (id) {
    case 'squat': { if (!legs(p, s)) return null; const k = both(p, legs) ? mean(knee(p, L), knee(p, R)) : knee(p, s); return { d: part(k, 165, 110), tip: 'lower' }; }
    case 'lunge': { if (!both(p, legs)) return null; return { d: part(Math.max(Math.min(knee(p, L), knee(p, R)), Math.max(knee(p, L), knee(p, R)) - 45), 165, 112), tip: 'lower' }; }
    case 'pushup': { if (!sees(p, s.sh, s.el, s.wr, s.hip)) return null; if (!sees(p, s.an) || !lying(p, s)) return { d: -1, tip: 'side' }; return { d: part(elbow(p, s), 155, 100), tip: 'lower' }; }
    case 'arms': { if (!both(p, hands)) return null; return { d: part(Math.min(arm(p, L), arm(p, R)), 40, 150), tip: 'arms' }; }
    case 'jack': { if (!both(p, hands) || !both(p, legs)) return null; const wide = far(p, L.an, R.an) / Math.max(1, far(p, L.sh, R.sh)); return { d: Math.min(part(Math.min(arm(p, L), arm(p, R)), 40, 140), part(wide, 0.9, 1.6)), tip: 'apart' }; }
    default: return null;
  }
}
/** Is the pose right? What is wrong first, and the points to colour. */
export function posed(id: MoveId, p: Points): { ok: boolean; tip: Tip; bad: number[] } | null {
  const s = near(p), no = (tip: Tip, ...bad: number[]) => ({ ok: false, tip, bad }), yes = { ok: true, tip: null as Tip, bad: [] as number[] }, leg = (x: Side) => [x.hip, x.kn, x.an], up = (x: Side) => [x.sh, x.el, x.wr];
  if (id === 'plank') { if (!sees(p, s.sh, s.hip, s.an)) return null; if (!lying(p, s)) return no('side'); return body(p, s) < 158 ? no('straight', s.sh, s.hip, s.kn, s.an) : yes; }
  if (!both(p, legs) || !both(p, hands)) return null; const kl = knee(p, L), kr = knee(p, R), al = arm(p, L), ar = arm(p, R);
  switch (id) {
    case 'mountain': return Math.min(kl, kr) < 158 ? no('leg', ...leg(kl < kr ? L : R)) : Math.min(al, ar) < 148 ? no('arms', ...up(al < ar ? L : R)) : yes;
    case 'tree': { const [bent, stand] = kl < kr ? [L, R] : [R, L]; return knee(p, bent) > 115 ? no('knee', ...leg(bent)) : knee(p, stand) < 156 ? no('leg', ...leg(stand)) : yes; }
    case 'warrior': { const [bent, back] = kl < kr ? [L, R] : [R, L]; const k = knee(p, bent); return far(p, L.an, R.an) < far(p, L.sh, R.sh) * 1.8 ? no('apart', ...leg(L), ...leg(R)) : k > 138 ? no('knee', ...leg(bent)) : knee(p, back) < 148 ? no('leg', ...leg(back)) : [al, ar].some(a => a < 65 || a > 118) ? no('arms', ...up(al < 65 || al > 118 ? L : R)) : yes; }
    case 'chair': { const k = mean(kl, kr); return k > 145 ? no('lower', ...leg(L), ...leg(R)) : Math.min(al, ar) < 118 ? no('arms', ...up(al < ar ? L : R)) : yes; }
    default: return null;
  }
}

export type Run = { d: number; low: boolean; best: number; at: number; n: number; held: number; last: number; off: number; top: number };
export const begin = (): Run => ({ d: 0, low: false, best: 0, at: 0, n: 0, held: 0, last: 0, off: 0, top: 0 });
export type Look = { run: Run; part: number; tip: Tip; bad: number[]; rep: boolean };
const DEEP = 0.85, BACK = 0.25, QUICK = 450, REST = 600;
/** One look of the camera. `part`: how deep a counted move is, or 1 while a pose is right. A half move is not counted, and the coach says what was missing. */
export function poseStep(id: MoveId, run: Run, p: Points, now: number): Look {
  const gone = (tip: Tip): Look => ({ run: { ...run, last: 0, off: run.off || now }, part: 0, tip, bad: [], rep: false }); if (!p.length) return gone('all');
  if (holds(id)) {
    const r = posed(id, p); if (!r) return gone('all'); if (!r.ok) { const off = run.off || now; return { run: { ...run, last: 0, off, held: now - off > REST ? 0 : run.held }, part: 0, tip: r.tip, bad: r.bad, rep: false }; }
    const held = run.held + (run.last ? Math.min(500, now - run.last) : 0); return { run: { ...run, held, top: Math.max(run.top, held), last: now, off: 0 }, part: 1, tip: null, bad: [], rep: false };      // a short wobble does not begin the time again
  }
  const m = depth(id, p); if (!m) return gone('all'); if (m.d < 0) return gone(m.tip);
  const d = run.last ? run.d * 0.45 + m.d * 0.55 : m.d; let { low, best, at, n } = run, tip: Tip = null, rep = false;      // smoothed: one wrong look counts nothing
  if (!low && d >= DEEP) { low = true; at = now; }
  if (d > BACK) best = Math.max(best, d); else { if (low && now - at >= QUICK / 2 && now - run.top >= QUICK) { n++; rep = true; } else if (!low && best > 0.45) tip = m.tip; low = false; best = 0; }
  return { run: { d, low, best, at, n, held: 0, last: now, off: 0, top: rep ? now : run.top }, part: Math.min(1, Math.max(0, d / DEEP)), tip, bad: [], rep };
}
