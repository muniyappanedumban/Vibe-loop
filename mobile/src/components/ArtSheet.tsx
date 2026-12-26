// One photo filter, large and live (features.artFilters, OFF): swipe through all of them, set its strength and its own control, then keep it.
// The photo is drawn by the phone's graphics chip (lib/artStage); "Use" makes a new JPEG, so everybody sees the same, also on the web and in an older app.
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ActivityIndicator, PanResponder, PixelRatio, Pressable, Text, TextInput, View, useWindowDimensions } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { ArtStage, How, Pic, makeArt, openPic, secondOf } from '../lib/artStage';
import { artOf } from '../lib/photoArt';
import { t as $t } from '../lib/config';
import { pickMedia } from '../lib/media';
import { MoModal } from '../lib/motion';
import { useEngineRun } from '../lib/engineRun';
import { letGo, swiped } from '../lib/newLooks';
import { S, vfs } from '../theme/tokens';
import { SlideBar } from './SlideBar';

const K = 'app.components.ArtSheet.';
export type ArtItem = { key: string; name: string; locked: boolean; amt?: number; v?: number };
export const howFor = (i: ArtItem): How => ({ id: i.key, amt: i.amt ?? 1, v: i.v ?? artOf(i.key)?.own.v ?? 0, word: '', at: 2.6 });

export function ArtSheet({ pic, list, start, onClose, onUse }: { pic: Pic; list: ArtItem[]; start: How; onClose: () => void; onUse: (p: Pic) => void }) {
  const GLView = useMemo(() => { try { return require('expo-gl').GLView; } catch { return null; } }, []);
  const { still, gap } = useEngineRun('artFilters'); const ins = useSafeAreaInsets(); const win = useWindowDimensions(); const free = useMemo(() => list.filter(i => !i.locked), [list]); const keys = useMemo(() => free.map(i => i.key), [free]);
  const [how, setHow] = useState<How>(start); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null); const x = artOf(how.id); const item = free.find(i => i.key === how.id);
  // the picture: as large as fits above the controls; drawn with at most about 900 points across, so the moving ones stay smooth on a small phone
  const room = { w: win.width - S.lg * 2, h: Math.max(220, win.height - ins.top - ins.bottom - 350) }; const k = Math.min(room.w / pic.w, room.h / pic.h); const W = Math.round(pic.w * k), H = Math.round(pic.h * k); const less = Math.min(1, 900 / (Math.max(W, H) * PixelRatio.get()));
  const st = useRef<{ gl: any; stage: ArtStage | null; x: number; next: string | null; raf: number; t: number; how: How; kept: Record<string, How>; w: number; busy: boolean }>({ gl: null, stage: null, x: 0, next: null, raf: 0, t: 2.6, how: start, kept: {}, w: W, busy: false }).current;
  st.how = how; st.w = W; st.busy = busy;
  const forId = useCallback((id: string): How => st.kept[id] ?? howFor(free.find(i => i.key === id) ?? { key: id, name: '', locked: false }), [free, st]);
  const draw = useCallback(() => { const { gl, stage } = st; if (!gl || !stage) return; const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight, a = artOf(st.how.id); if (!a) return; const box = { x: 0, y: 0, w, h };
    try { const n = st.next ? artOf(st.next) : null; if (!n || !st.x) stage.paint(a, { ...st.how, at: st.t }, box);
      else { const c = (Math.abs(st.x) / st.w) * w; const b = { ...forId(n.id), at: st.t }; if (st.x < 0) { stage.paint(a, { ...st.how, at: st.t }, box, { x: 0, w: w - c }); stage.paint(n, b, box, { x: w - c, w: c }); } else { stage.paint(n, b, box, { x: 0, w: c }); stage.paint(a, { ...st.how, at: st.t }, box, { x: c, w: w - c }); } }
      gl.endFrameEXP?.(); } catch (e: any) { setErr(e?.message ?? $t(K + 'cant', 'This filter could not be drawn on this phone')); } }, [st, forId]);
  const pickId = (id: string) => { st.kept[st.how.id] = st.how; const h = forId(id); st.how = h; setHow(h); setErr(null); };
  // the moving ones: about 30 times a second, and only while nothing else moves
  useEffect(() => { let last = 0; let on = true; const loop = (at: number) => { if (!on) return; if (!st.busy && !st.next && artOf(st.how.id)?.moves && at - last > gap(32)) { st.t += Math.min(0.1, last ? (at - last) / 1000 : 0); last = at; draw(); } st.raf = requestAnimationFrame(loop); };
    if (!still) st.raf = requestAnimationFrame(loop); return () => { on = false; cancelAnimationFrame(st.raf); }; }, [still, gap, draw, st]);
  useEffect(() => { draw(); const n = setTimeout(() => { try { for (const d of [1, -1] as const) st.stage?.ready(swiped(keys, st.how.id, d), ''); } catch { /* said when it is drawn */ } }, 250); return () => clearTimeout(n); }, [how, draw, keys, st]);
  useEffect(() => { let on = true; if (!st.stage) return; if (!how.second) { st.stage.two(null); draw(); return; } secondOf(how.second).then(m => { if (on) { st.stage?.two(m); draw(); } }).catch(e => setErr(e?.message ?? null)); return () => { on = false; }; }, [how.second, draw, st]);
  const begin = async (gl: any) => { try { const src = await openPic(pic.uri); st.gl = gl; st.stage = new ArtStage(gl, src); if (st.how.second) st.stage.two(await secondOf(st.how.second)); draw(); } catch (e: any) { setErr(e?.message ?? $t(K + 'cant', 'This filter could not be drawn on this phone')); } };
  const settle = (to: number, then: () => void) => { if (still) return then(); let last = 0; const go = (at: number) => { const dt = last ? Math.min(0.05, (at - last) / 1000) : 0.016; last = at; st.x += (to - st.x) * (1 - Math.exp(-14 * dt)); if (Math.abs(to - st.x) < 2) return then(); draw(); requestAnimationFrame(go); }; requestAnimationFrame(go); };
  const now = useRef({ keys, pickId, settle }); now.current = { keys, pickId, settle };
  const pan = useRef(PanResponder.create({
    onMoveShouldSetPanResponder: (_e, g) => !st.next && !st.busy && Math.abs(g.dx) > 10 && Math.abs(g.dx) > Math.abs(g.dy) * 1.4, onPanResponderTerminationRequest: () => false,
    onPanResponderMove: (_e, g) => { const d = g.dx < 0 ? 1 : -1; st.next = swiped(now.current.keys, st.how.id, d); st.x = Math.max(-st.w, Math.min(st.w, g.dx)); draw(); },
    onPanResponderRelease: (_e, g) => { const go = letGo(g.dx, g.vx, st.w); const id = go && st.next ? swiped(now.current.keys, st.how.id, go) : null; now.current.settle(id ? (go === 1 ? -st.w : st.w) : 0, () => { st.x = 0; st.next = null; if (id) now.current.pickId(id); else draw(); }); },
    onPanResponderTerminate: () => { st.x = 0; st.next = null; draw(); },
  })).current;
  const use = async () => { if (busy) return; setBusy(true); setErr(null); try { onUse(await makeArt(pic, { ...how, at: st.t })); } catch (e: any) { setErr(e?.message ?? $t(K + 'cant', 'This filter could not be drawn on this phone')); setBusy(false); } };
  const other = async () => { try { const f = await pickMedia('gallery', 'images'); if (f?.width && f.height) setHow(h => ({ ...h, second: { uri: f.uri, w: f.width!, h: f.height! } })); } catch (e: any) { setErr(e?.message ?? null); } };
  const word = (s: string) => ({ color: '#fff', fontSize: vfs(s === 'big' ? 20 : 13), fontWeight: (s === 'big' ? '800' : '500') as '800' | '500' });
  if (!x || !item) return null;
  return <MoModal visible typed animationType="slide" onRequestClose={onClose} presentationStyle="fullScreen"><View style={{ flex: 1, backgroundColor: '#0E0B14', paddingTop: ins.top + S.xs, paddingBottom: ins.bottom + S.sm }}>
    <View style={{ flexDirection: 'row', justifyContent: 'space-between', paddingHorizontal: S.lg }}>
      <Pressable onPress={onClose} accessibilityRole="button" style={{ minHeight: 44, justifyContent: 'center' }}><Text style={word('small')}>{$t(K + 'cancel', 'Cancel')}</Text></Pressable>
      <Pressable onPress={use} disabled={busy} accessibilityRole="button" accessibilityState={{ busy }} style={{ minHeight: 44, minWidth: 84, borderRadius: 22, backgroundColor: '#fff', alignItems: 'center', justifyContent: 'center', paddingHorizontal: S.lg }}>{busy ? <ActivityIndicator color="#0E0B14" /> : <Text style={{ fontWeight: '800', color: '#0E0B14', fontSize: vfs(14) }}>{$t(K + 'use', 'Use')}</Text>}</Pressable>
    </View>
    <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', overflow: 'hidden' }}>
      <View {...pan.panHandlers} style={{ width: W, height: H, borderRadius: 18, overflow: 'hidden', backgroundColor: '#1D1826' }} accessible accessibilityRole="adjustable" accessibilityLabel={`${item.name}. ${x.does}`} accessibilityActions={[{ name: 'increment' }, { name: 'decrement' }]} onAccessibilityAction={e => pickId(swiped(keys, how.id, e.nativeEvent.actionName === 'increment' ? 1 : -1))}>
        {GLView ? <GLView pointerEvents="none" onContextCreate={begin} style={{ width: W * less, height: H * less, transform: [{ translateX: (W - W * less) / 2 }, { translateY: (H - H * less) / 2 }, { scale: 1 / less }] }} /> : null}</View>
    </View>
    <View style={{ paddingHorizontal: S.lg, gap: S.xs }}>
      <Text style={word('big')} accessibilityLiveRegion="polite">{item.name}</Text><Text style={[word('small'), { opacity: 0.75 }]}>{x.does}</Text>
      <SlideBar dark label={$t(K + 'strength', 'Strength')} min={0} max={100} step={5} value={Math.round(how.amt * 100)} onChange={n => setHow(h => ({ ...h, amt: n / 100 }))} />
      <SlideBar dark label={x.own.label} min={x.own.min} max={x.own.max} step={x.own.step} unit={x.own.unit} value={how.v} onChange={n => setHow(h => ({ ...h, v: n }))} />
      {x.word ? <TextInput value={how.word} onChangeText={w => setHow(h => ({ ...h, word: w }))} maxLength={12} autoCapitalize="characters" autoCorrect={false} placeholder={$t(K + 'word', 'Your word, A to Z and 0 to 9')} placeholderTextColor="rgba(255,255,255,.6)" accessibilityLabel={$t(K + 'word', 'Your word, A to Z and 0 to 9')} style={{ color: '#fff', fontSize: vfs(15), minHeight: 44, borderRadius: 12, borderWidth: 1, borderColor: 'rgba(255,255,255,.35)', paddingHorizontal: S.md }} /> : null}
      {x.second ? <Pressable onPress={other} accessibilityRole="button" style={{ minHeight: 44, borderRadius: 12, borderWidth: 1, borderColor: 'rgba(255,255,255,.35)', alignItems: 'center', justifyContent: 'center' }}><Text style={word('small')}>{how.second ? $t(K + 'second_change', 'Change the second photo') : $t(K + 'second', 'Choose a second photo')}</Text></Pressable> : null}
      <Text style={[word('small'), { opacity: 0.6 }]}>{err ?? $t(K + 'hint', 'Swipe left or right on the photo for the next one')}</Text>
    </View>
  </View></MoModal>;
}
