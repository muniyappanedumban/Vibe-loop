// Touch first (simple LoopVib): the photo with its text and stickers, worked with the fingers. Drag moves, two fingers resize and turn, a tap picks
// (a second tap on a text edits it), dropping on the bin deletes, two fingers tapped undo. Every one of these also has a button (TouchBar, Undo).
// One gesture is one undo step: while the finger is down only this component draws, and the list changes when it lifts.
import { useFirstTime } from '../lib/firstTime';
import { t as $t } from '../lib/config';
import React, { useEffect, useRef, useState } from 'react';
import { PanResponder, StyleSheet, Text, View } from 'react-native';
import { C, S } from '../theme/tokens';
import { Btn, Field } from './UI';
import { CanvasText, Natural } from './CanvasText';
import { Icon } from './Icon';
import { buzz } from '../lib/comfort';
import { BIN, hit, moved, movable, overBin, sized, spread, turn, twisted, MAX_SCALE, MIN_SCALE, type Box } from '../lib/touchLayers';
import { place } from '../lib/placement';
import { MAX_TEXT, type Layer } from '../lib/layers';
import type { EdLayer } from '../lib/layerDoc';

const K = 'app.components.TouchLayers.';
export const TEXT_BASE = 26;
type G = { i: number; from: EdLayer; pinch: ReturnType<typeof spread> | null; base: EdLayer; x0: number; y0: number; px: number; py: number; moved: boolean; two: boolean; t: number; snapped: string };
export function TouchLayers({ list, onChange, w, h, at, setAt, onUndo, locked, onEdit, onSize }: { onSize: (l: EdLayer) => void; list: Layer[]; onChange: (l: Layer[]) => void; w: number; h: number; at: number; setAt: (i: number) => void; onUndo: () => void; locked: string[]; onEdit: () => void }) {
  const [live, setLive] = useState<EdLayer | null>(null); const [on, setOn] = useState<{ x: number | null; y: number | null } | null>(null); const [bin, setBin] = useState(false); const [busy, setBusy] = useState(false);
  const naturals = useRef<Record<string, Box | undefined>>({}); const g = useRef<G | null>(null);
  const now = useRef({ list, onChange, w, h, at, setAt, onUndo, locked, onEdit }); now.current = { list, onChange, w, h, at, setAt, onUndo, locked, onEdit };
  const liveRef = useRef<EdLayer | null>(null); const binRef = useRef(false);
  const draw = (l: EdLayer | null) => { liveRef.current = l; setLive(l); }; const overIt = (v: boolean) => { if (v !== binRef.current) { binRef.current = v; setBin(v); if (v) buzz(); } };
  const aspect = (l: EdLayer) => { const n = naturals.current[String(l.id)]; return n ? n.h / Math.max(1, n.w) : 1; };
  const [boxes, setBoxes] = useState(0); const known = useRef(new Set<string>()); const drawnFor = useRef<Record<string, string>>({});
  // every layer gets its size as soon as it is measured (no undo step), so what was never touched is saved as it is seen too
  useEffect(() => { for (const x of list as unknown as EdLayer[]) { const id = String(x.id), n = naturals.current[id]; if (!movable(x) || x.size || !n || drawnFor.current[id] !== x.value) continue; onSize(sized(x, n, w, h, !known.current.has(id))); known.current.add(id); } }, [list, boxes, w, h]);
  const done = () => { g.current = null; draw(null); setOn(null); overIt(false); setBusy(false); };
  const pan = useRef(PanResponder.create({
    onStartShouldSetPanResponder: e => e.nativeEvent.touches.length >= 2 || hit(now.current.list as unknown as EdLayer[], { x: e.nativeEvent.locationX, y: e.nativeEvent.locationY }, now.current.w, now.current.h, naturals.current, now.current.locked) >= 0,
    onMoveShouldSetPanResponder: e => e.nativeEvent.touches.length >= 2, onPanResponderTerminationRequest: () => false, onShouldBlockNativeResponder: () => true,
    onPanResponderGrant: e => {
      const n = now.current, ev = e.nativeEvent, ls = n.list as unknown as EdLayer[]; let i = hit(ls, { x: ev.locationX, y: ev.locationY }, n.w, n.h, naturals.current, n.locked);
      if (i < 0 && movable(ls[n.at]) && !n.locked.includes(String(ls[n.at].id))) i = n.at;      // two fingers beside it still turn the one that is picked
      const l = ls[i], nat = l && naturals.current[String(l.id)]; const from = l ? (nat ? sized(l, nat, n.w, n.h) : l) : ({} as EdLayer);
      g.current = { i, from, base: from, pinch: ev.touches.length >= 2 ? spread(ev.touches as any) : null, x0: ev.locationX, y0: ev.locationY, px: ev.pageX, py: ev.pageY, moved: false, two: ev.touches.length >= 2, t: Date.now(), snapped: '' };
    },
    onPanResponderMove: e => {
      const s = g.current, n = now.current, ts = e.nativeEvent.touches; if (!s) return;
      if (ts.length >= 2) {
        const to = spread(ts as any); if (!s.pinch) { s.pinch = to; s.base = liveRef.current ?? s.from; s.two = true; overIt(false); return; }
        if (Math.abs(to.d - s.pinch.d) > 6 || Math.abs(to.a - s.pinch.a) > 3 || Math.hypot(to.x - s.pinch.x, to.y - s.pinch.y) > 8) s.moved = true;
        if (!s.moved || s.i < 0) return; setBusy(true); setOn(null); const t = twisted(s.base, s.pinch, to); draw(moved(t, to.x - s.pinch.x, to.y - s.pinch.y, n.w, n.h, aspect(t)).l); return;
      }
      if (s.two) { if (s.pinch) { s.pinch = null; s.base = liveRef.current ?? s.from; s.px = e.nativeEvent.pageX; s.py = e.nativeEvent.pageY; } if (!s.moved) return; }      // one finger lifted: the other goes on moving it
      const dx = e.nativeEvent.pageX - s.px, dy = e.nativeEvent.pageY - s.py; if (!s.moved && Math.hypot(dx, dy) < 6) return; if (s.i < 0) return;
      if (!s.moved) { s.moved = true; n.setAt(s.i); } setBusy(true);
      const r = moved(s.base, dx, dy, n.w, n.h, aspect(s.base)); const k = `${r.on.x}|${r.on.y}`; if (k !== s.snapped) { s.snapped = k; if (r.on.x != null || r.on.y != null) buzz(); }
      draw(r.l); setOn(r.on); overIt(!s.two && overBin({ x: s.x0 + dx, y: s.y0 + dy }, n.w, n.h));
    },
    onPanResponderRelease: () => {
      const s = g.current, n = now.current, l = liveRef.current; const gone = binRef.current; done(); if (!s) return;
      if (!s.moved) { if (s.two) { if (Date.now() - s.t < 350) n.onUndo(); } else if (s.i >= 0) { if (n.at === s.i && n.list[s.i]?.kind === 'text') n.onEdit(); else n.setAt(s.i); } return; }
      if (s.i < 0 || n.list[s.i] == null || (n.list[s.i] as any).id !== s.from.id) return;      // it went away meanwhile
      if (gone) { n.setAt(-1); n.onChange(n.list.filter((_, k) => k !== s.i)); return; }
      if (l) n.onChange(n.list.map((x, k) => (k === s.i ? (l as unknown as Layer) : x)));
    },
    onPanResponderTerminate: done,      // the phone took the touch (a call, a gesture of the system): nothing changed
  })).current;
  const shown = live ? list.map(x => ((x as any).id === live.id ? (live as unknown as Layer) : x)) : list; const sel = shown[at] as unknown as EdLayer | undefined; const nat = sel && naturals.current[String(sel.id)];
  const p = sel && nat && movable(sel) ? place(sized(sel, nat, w, h), w, h, nat.h / Math.max(1, nat.w)) : null;
  return (
    <View style={StyleSheet.absoluteFill} {...pan.panHandlers} accessibilityLabel={$t(K + 'area', 'Text and stickers on your photo. The buttons below do the same as your fingers.')}>
      <CanvasText stickers={shown.filter(x => !x.hidden)} play={false} base={TEXT_BASE} />
      <View pointerEvents="none" style={[StyleSheet.absoluteFill, { opacity: 0 }]} importantForAccessibility="no-hide-descendants" accessibilityElementsHidden>
        {list.map(x => movable(x as unknown as EdLayer) ? <Natural key={`${(x as any).id}:${x.value}`} l={x} base={TEXT_BASE} onBox={b => { naturals.current[String((x as any).id)] = b; drawnFor.current[String((x as any).id)] = x.value; setBoxes(v => v + 1); }} /> : null)}</View>
      {p ? <View pointerEvents="none" style={{ position: 'absolute', left: p.cx - p.w / 2 - 6, top: p.cy - p.h / 2 - 6, width: p.w + 12, height: p.h + 12, borderWidth: 1.5, borderColor: '#FFFFFF', borderRadius: 8, transform: [{ rotate: `${p.rot}deg` }] }} /> : null}
      {on?.x != null ? <View pointerEvents="none" style={{ position: 'absolute', left: on.x, top: 0, bottom: 0, width: 1, backgroundColor: '#FFFFFF' }} /> : null}
      {on?.y != null ? <View pointerEvents="none" style={{ position: 'absolute', top: on.y, left: 0, right: 0, height: 1, backgroundColor: '#FFFFFF' }} /> : null}
      {busy ? <View pointerEvents="none" style={{ position: 'absolute', bottom: 12, left: w / 2 - BIN / 2, width: BIN, height: BIN, borderRadius: BIN / 2, alignItems: 'center', justifyContent: 'center', backgroundColor: bin ? C.danger : 'rgba(14,24,56,0.7)' }}><Icon name="trash" color="#FFFFFF" size={bin ? 32 : 24} /></View> : null}
    </View>
  );
}

/** The same actions as buttons. */
export function TouchBar({ list, onChange, at, setAt, onAddText, editing, setEditing, locked }: { list: Layer[]; onChange: (l: Layer[]) => void; at: number; setAt: (i: number) => void; onAddText: () => void; editing: boolean; setEditing: (v: boolean) => void; locked: string[] }) {
  const tip = useFirstTime('touchLayers', list.some(x => movable(x as unknown as EdLayer)));
  const l = list[at]; const held = !!l && locked.includes(String((l as any).id)); const set = (p: Partial<Layer>) => onChange(list.map((x, i) => (i === at ? { ...x, ...p } : x)));
  const ok = movable(l as unknown as EdLayer) && !held; const size = (by: number) => set({ scale: Math.round(Math.min(MAX_SCALE, Math.max(MIN_SCALE, (l.scale ?? 1) * by)) * 100) / 100 });
  const [words, setWords] = useState(''); const was = useRef(''); const id = editing && l ? String((l as any).id) : ''; if (id !== was.current) { was.current = id; if (id) setWords(l.value); }
  const keep = () => { const v = words.trim(); if (v && v !== l?.value) set({ value: v, size: undefined }); setEditing(false); };
  return <View style={{ marginTop: S.sm, gap: S.sm }}>
    {ok && editing && l.kind === 'text' ? <View><Field label={$t(K + 'words', 'Words on the photo')} value={words} onChangeText={setWords} maxLength={MAX_TEXT} autoFocus onSubmitEditing={keep} /><Btn small title={$t(K + 'done', 'Done')} icon="check" onPress={keep} style={{ alignSelf: 'flex-start' }} /></View> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>
      <Btn small kind="ghost" icon="text" title={$t(K + 'add', 'Add text')} onPress={onAddText} />
      {ok ? <>
        {l.kind === 'text' && !editing ? <Btn small kind="ghost" title={$t(K + 'edit', 'Change the words')} onPress={() => setEditing(true)} /> : null}
        <Btn small kind="ghost" title={$t(K + 'bigger', 'Bigger')} onPress={() => size(1.2)} /><Btn small kind="ghost" title={$t(K + 'smaller', 'Smaller')} onPress={() => size(1 / 1.2)} />
        <Btn small kind="ghost" title={$t(K + 'turn', 'Turn')} onPress={() => set({ rot: turn((l.rot ?? 0) + 15) })} />
        <Btn small kind="ghost" icon="trash" title={$t(K + 'delete', 'Delete')} onPress={() => { setEditing(false); setAt(-1); onChange(list.filter((_, i) => i !== at)); }} />
      </> : null}
    </View>
    {tip ? <Text style={{ fontSize: 12, color: C.inkSoft }}>{$t(K + 'tip', 'Drag to move. Two fingers make it bigger or turn it.')}</Text> : null}
  </View>;
}
