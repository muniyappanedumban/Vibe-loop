// Clean shapes (features.doodleSnap, OFF; owner yes 26 Dec 2026): a rough circle becomes a circle while one watches, on the shared board, on posts and on photos; "Keep my line" takes it back.
// The rules are in shapes.ts and run on the phone. The admin sets how strongly shapes are cleaned.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t, useSwitch } from '../lib/config';
import type { Pt } from '../lib/drawPath';
import { useReduceMotion } from '../lib/motion';
import { Chip } from '../components/UI';
import { DUR, EASE } from '../theme/motionTokens';
import { C, S, T } from '../theme/tokens';
import { useChoice } from './choice';
import { useKept } from './keep';
import { onTheWay, SNAPS, tidy, type ShapeKind, type Snap } from './shapes';

const K = 'app.engines.Snap.', yes = (v: unknown) => v !== false;
const nameOf = (k: ShapeKind): string => ({ line: $t(K + 'line', 'Straight line'), arrow: $t(K + 'arrow', 'Arrow'), circle: $t(K + 'circle', 'Circle'), box: $t(K + 'box', 'Box'), triangle: $t(K + 'triangle', 'Triangle'), smooth: $t(K + 'smooth', 'Smooth line'), same: '' })[k];

export type SnapTool = { on: boolean; mine: boolean; put: (v: boolean) => void; last: { raw: Pt[]; kind: ShapeKind } | null; clear: () => void; go: (raw: Pt[], ratio: number, step: (p: Pt[]) => void, done: (p: Pt[]) => void) => void; now: () => void };
/** For a place where people draw: give it the finished line; `step` draws the movement, `done` gets what stays. A new line during the movement ends it at once (`now`). */
export function useSnap(): SnapTool {
  const on = useSwitch('doodleSnap'), asked = useChoice<string>('snapStrength', 'middle'), how = (SNAPS as readonly string[]).includes(asked) ? asked as Snap : 'middle', [mine, put] = useKept<boolean>('snap', true, yes), calm = useReduceMotion();
  const [last, setLast] = useState<SnapTool['last']>(null), raf = useRef(0), end = useRef<(() => void) | null>(null), set = useRef({ on, mine, how, calm }); set.current = { on, mine, how, calm };
  useEffect(() => () => { cancelAnimationFrame(raf.current); end.current?.(); }, []); useEffect(() => { if (!last || last.kind === 'smooth') return; const t = setTimeout(() => setLast(null), 6000); return () => clearTimeout(t); }, [last]);
  const now = useCallback(() => { cancelAnimationFrame(raf.current); const f = end.current; end.current = null; f?.(); }, []);
  const go = useCallback<SnapTool['go']>((raw, ratio, step, done) => {
    now(); const c = set.current, r = c.on && c.mine ? tidy(raw, ratio, c.how) : null; if (!r || r.kind === 'same') { setLast(null); return done(raw); }
    end.current = () => { setLast(r.kind === 'smooth' ? null : { raw, kind: r.kind }); done(r.pts); }; if (c.calm) return now(); const at = onTheWay(raw, r.pts, ratio), t0 = Date.now(), run = () => { const t = Math.min(1, (Date.now() - t0) / DUR.quick); if (t >= 1) return now(); step(at(EASE.out(t))); raf.current = requestAnimationFrame(run); }; run();
  }, [now]);
  return { on, mine, put, last, clear: () => setLast(null), go, now };
}
/** The switch under the drawing, and for a few seconds what the line became, with the way back. */
export function SnapBar({ snap, onKeep, as: Say = Chip }: { snap: SnapTool; onKeep: (raw: Pt[]) => void; /** the chip of Hush on a page of Hush */ as?: React.ComponentType<any> }) {
  if (!snap.on) return null; const l = snap.last;
  return <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm, alignItems: 'center' }}><Say icon="wand" label={$t(K + 'clean', 'Clean shapes')} active={snap.mine} onPress={() => { snap.put(!snap.mine); snap.clear(); }} />
    {l ? <><Text accessibilityLiveRegion="polite" style={[T.small, { color: C.ink, fontWeight: '700' }]}>{nameOf(l.kind)}</Text><Say icon="undo" label={$t(K + 'keep', 'Keep my line')} onPress={() => { onKeep(l.raw); snap.clear(); }} /></> : null}</View>;
}
