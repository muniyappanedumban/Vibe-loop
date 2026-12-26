// A face lens drawn live: over the camera (see-through) or over a finished photo (features.faceLens30, OFF). The graphics chip draws it; about 30 pictures a
// second, fewer when the phone is slow. `found` is read each time, so a new face position doesn't draw the screen again. Nothing about a face is kept or sent.
import React, { useCallback, useEffect, useMemo, useRef } from 'react';
import { PixelRatio, View } from 'react-native';
import { openPic } from '../lib/artStage';
import { t as $t } from '../lib/config';
import { type Follow, type Head, follow, headOf, newFollow, pair } from '../lib/faceTrack';
import { type LensIn, drawLens, lens30 } from '../lib/lens30';
import type { Found } from '../lib/lensPhoto';
import { Pen } from '../lib/pen';
import { type Layer, PenStage } from '../lib/penStage';
import { useEngineRun } from '../lib/engineRun';

type Who = { f: Follow; S: any; pen: Pen; gone: number }; type At = { x: number; y: number };
/** layers(): what is drawn now, for the finished photo. */
export type LensHandle = { layers: () => Layer[] };
export function LensStage({ id, found, W, H, size, grip, word, photo, shift, shot, onError, handle }: { id: string; found: React.MutableRefObject<Found[]>; W: number; H: number; size: number; grip: number; word?: string;
  /** a finished photo, drawn under the lens */ photo?: string | null; /** how far it was dragged */ shift?: React.MutableRefObject<At>; /** a picture of the moment, for the few lenses that use one */ shot?: () => Promise<{ uri: string; done: () => void } | null>;
  onError: (m: string) => void; handle?: React.MutableRefObject<LensHandle | null> }) {
  const GLView = useMemo(() => { try { return require('expo-gl').GLView; } catch { return null; } }, []); const { still, gap: pace } = useEngineRun('faceLens30');
  const less = Math.min(1, 1280 / (Math.max(W, H) * PixelRatio.get())); const px = 1 / (less * PixelRatio.get()); const cant = $t('app.components.LensStage.cant', 'This lens could not be drawn on this phone');
  const st = useRef<{ gl: any; stage: PenStage | null; t: number; last: number; cost: number; who: Who[]; snapAt: { h: (Head | null)[]; ok: boolean }; busy: boolean; lens: string; dead: boolean }>({ gl: null, stage: null, t: 0.4, last: 0, cost: 0, who: [], snapAt: { h: [], ok: false }, busy: false, lens: id, dead: false }).current;
  const p = useRef({ id, W, H, size, grip, word, photo, still }); p.current = { id, W, H, size, grip, word, photo, still }; if (st.lens !== id) { st.lens = id; st.t = 0.4; for (const w of st.who) { w.S = {}; w.pen.kept.clear(); } }
  /** All heads with the lens on them. dt 0: exactly what is on the screen, once more. */
  const paint = useCallback((dt: number): Layer[] => {
    const o = p.current, l = lens30(o.id); if (!l) return []; const list = found.current; const k = pair(st.who.map(w => w.f.head), list.map(f => f.face)); const seen = new Set<Who>();
    if (dt || !st.who.length) { list.forEach((f, i) => { let w = k[i] >= 0 ? st.who[k[i]] : null; if (!w) { if (st.who.length > 2) return; w = { f: newFollow(), S: {}, pen: new Pen(px), gone: 0 }; st.who.push(w); } seen.add(w); w.gone = 0; if (o.photo) { const { drop: _d, ...head } = headOf(f.face, f.eyes); w.f = { head, base: 0 }; } else w.f = follow(w.f, f.face, f.eyes, o.grip, dt); });
      for (const w of st.who) if (!seen.has(w)) { w.gone += dt; w.f = follow(w.f, null, undefined, o.grip, dt); } st.who = st.who.filter(w => seen.has(w) || (!o.photo && w.gone < 0.6)); }
    const d = shift?.current; return st.who.flatMap((w, i): Layer[] => { if (!w.f.head) return []; const head = d ? { ...w.f.head, x: w.f.head.x + d.x, y: w.f.head.y + d.y } : w.f.head; const from = o.photo ? w.f.head : st.snapAt.h[i] ?? null;
      let snap: LensIn['snap'] = null; if (st.snapAt.ok && from) { const C = Math.cos(from.rot) * from.z, Z = Math.sin(from.rot) * from.z; snap = (x, y) => [(from.x + x * C - y * Z) / o.W, (from.y + x * Z + y * C) / o.H]; }
      w.pen.reset(); drawLens(w.pen, l, { t: st.t, f: dt * 60, S: w.S, rnd: Math.random, snap, word: o.word, head, W: o.W, H: o.H }, o.size / 100); return [{ pen: w.pen, head, size: o.size / 100 }]; });
  }, [found, px, shift, st]);
  const frame = useCallback((dt: number) => { const { gl, stage } = st, o = p.current; if (!gl || !stage || st.dead) return; const a = Date.now(); if (!o.still) st.t += dt;
    try { stage.draw(paint(o.still && o.photo ? 0.0001 : dt), o.W, o.H, gl.drawingBufferWidth, gl.drawingBufferHeight, !!o.photo && stage.ready); gl.endFrameEXP?.(); } catch (e: any) { st.dead = true; onError(e?.message ?? cant); } st.cost = st.cost * 0.9 + (Date.now() - a) * 0.1; }, [cant, onError, paint, st]);
  useEffect(() => { if (handle) handle.current = { layers: () => paint(0) }; return () => { if (handle) handle.current = null; }; }, [handle, paint]);
  useEffect(() => { let raf = 0; const go = (at: number) => { raf = requestAnimationFrame(go); const gap = pace(st.cost > 22 ? 64 : st.cost > 12 ? 47 : 30); if (at - st.last < gap) return; const dt = st.last ? Math.min(0.1, (at - st.last) / 1000) : 0.033; st.last = at; frame(dt); }; raf = requestAnimationFrame(go); return () => cancelAnimationFrame(raf); }, [frame, pace, st]);
  // the picture of the moment: taken again as soon as the last one is in place, with a pause, and only for a lens that needs it
  useEffect(() => { if (photo || !shot || !lens30(id)?.snap) return; let on = true, wait: any; const again = async () => { if (!on) return; if (st.stage && !st.busy && st.who.some(w => w.f.head)) { st.busy = true; const h = st.who.map(w => w.f.head); try { const s = await shot(); if (s) { if (on) { st.stage.picture(await openPic(s.uri)); st.snapAt = { h, ok: true }; } s.done(); } } catch { /* the lens is drawn without it */ } st.busy = false; } if (on) wait = setTimeout(again, 450); };
    wait = setTimeout(again, 200); return () => { on = false; clearTimeout(wait); st.snapAt = { h: [], ok: false }; }; }, [id, photo, shot, st]);
  useEffect(() => { let on = true; if (photo && st.stage) openPic(photo).then(s => { if (on) { st.stage!.picture(s); st.snapAt.ok = true; } }).catch(e => onError(e?.message ?? cant)); return () => { on = false; }; }, [photo]);   // eslint-disable-line react-hooks/exhaustive-deps
  const begin = async (gl: any) => { try { const stage = new PenStage(gl); if (photo) { stage.picture(await openPic(photo)); st.snapAt.ok = true; } st.gl = gl; st.stage = stage; } catch (e: any) { st.dead = true; onError(e?.message ?? cant); } };
  if (!GLView) return null;
  return <View pointerEvents="none" style={{ position: 'absolute', left: 0, top: 0, width: W, height: H }}><GLView onContextCreate={begin} style={{ width: W * less, height: H * less, transform: [{ translateX: (W - W * less) / 2 }, { translateY: (H - H * less) / 2 }, { scale: 1 / less }] }} /></View>;
}
