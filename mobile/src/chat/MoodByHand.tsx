// Make a Mood by hand (CALLS_15DEC #21, features.moodByHand, OFF): words, stickers and drawing on a colour, with the same finger tools as a chat photo
// (TouchLayers: drag, two fingers to resize and turn, drop on the bin). The server draws the picture; it comes back as a photo and is shared as one.
import { vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { PAGE_COL } from '../lib/sheetRoom';
import React, { useMemo, useState } from 'react';
import { ActivityIndicator, Pressable, ScrollView, Text, View, useWindowDimensions } from 'react-native';
import { LinearGradient } from 'expo-linear-gradient';
import Svg, { Path } from 'react-native-svg';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { MoModal } from '../lib/motion';
import { BinSpot, TouchBar, TouchLayers } from '../components/TouchLayers';
import { ScrollHostCtx } from '../components/ScrollHost';
import { CanvasArt } from '../components/CanvasArt';
import { DrawPad, type DrawStroke } from '../components/DrawPad';
import { Btn, Chip } from '../components/UI';
import { HINT, frame, toLayers } from '../lib/touchLayers';
import { svgD } from '../lib/drawPath';
import { colourName } from '../lib/colourName';
import { MAX_DROP, type Layer } from '../lib/layers';
import type { EdLayer } from '../lib/layerDoc';
import { call } from '../lib/api';
import { C, S, T } from '../theme/tokens';
import { ARTS, fetchCopy, toMarkup, type PickedPhoto } from './MarkupSheet';

/** Two colours each, top and bottom. No green (owner). White words read on every one. */
export const GROUNDS: readonly (readonly [string, string])[] = [['#1F5CFF', '#7C3AED'], ['#C2410C', '#A3224F'], ['#0B1F4B', '#1F3A8A'], ['#B4235A', '#6D28D9'], ['#334155', '#0F172A'], ['#9A3412', '#78350F']];
const K = 'app.chat.MoodByHand.';
export function MoodByHand({ open, onDone }: { open: boolean; onDone: (p: PickedPhoto | null) => void }) {
  const win = useWindowDimensions(); const ins = useSafeAreaInsets(); const [g, setG] = useState(0); const [list, setList] = useState<Layer[]>([]); const [at, setAt] = useState(-1); const [edit, setEdit] = useState(false);
  const [strokes, setStrokes] = useState<DrawStroke[]>([]); const [tool, setTool] = useState<'colour' | 'sticker' | 'draw'>('colour'); const [bin, setBin] = useState<boolean | null>(null); const [hold, setHold] = useState(false); const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  const host = useMemo(() => ({ reveal: () => {}, hold: setHold }), []); const fit = useState<{ current: (l: EdLayer) => EdLayer }>(() => ({ current: l => l }))[0];
  if (!open) return null;
  const box = frame(3 / 4, Math.min(win.width - 2 * S.lg, 420), 440); const layers = toLayers(list); const empty = !layers.length && !strokes.length;
  const close = (p: PickedPhoto | null) => { setList([]); setStrokes([]); setAt(-1); setEdit(false); setErr(''); setBusy(false); setTool('colour'); onDone(p); };
  const add = (l: Partial<Layer>) => { if (list.length >= MAX_DROP) return; const n = { id: `m${Date.now()}`, x: 0.5, y: 0.5, scale: l.kind === 'art' ? 2 : 1.3, ...l } as unknown as Layer; setList(x => [...x, n]); setAt(list.length); setEdit(l.kind === 'text'); };
  const done = async () => { setBusy(true); setErr('');
    try { const { url } = await call<{ url: string }>('POST', '/media/mood-canvas', { top: GROUNDS[g][0], bottom: GROUNDS[g][1], strokes: toMarkup(strokes), layers }, 60000); close(await fetchCopy(url)); }
    catch (e: any) { setErr(e?.message || $t(K + 'failed', 'Your Mood could not be made. Try again.')); setBusy(false); } };
  return <MoModal typed visible animationType="slide" onRequestClose={() => close(null)}><View style={{ flex: 1, backgroundColor: C.bg }}>
    <ScrollHostCtx.Provider value={host}><ScrollView scrollEnabled={!hold} keyboardShouldPersistTaps="handled" contentContainerStyle={{ ...PAGE_COL, padding: S.lg, paddingTop: S.lg + ins.top }}>
      <Text style={T.h2} accessibilityRole="header">{$t(K + 'title', 'Your Mood')}</Text>
      <View style={{ alignSelf: 'center', marginTop: S.md }}>
        <View style={{ width: box.w, height: box.h, borderRadius: 18, overflow: 'hidden' }}>
          <LinearGradient colors={GROUNDS[g] as any} style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0 }} />
          {strokes.length ? <View pointerEvents="none" style={{ position: 'absolute' }}><Svg width={box.w} height={box.h}>{strokes.map((s, i) => <Path key={i} d={svgD([s.pts], box.w, box.h)} stroke={s.color} strokeWidth={s.width * (box.w / 360)} strokeLinecap="round" strokeLinejoin="round" fill="none" opacity={s.opacity ?? 1} />)}</Svg></View> : null}
          <TouchLayers list={list} onChange={setList} w={box.w} h={box.h} at={at} setAt={i => { setAt(i); setEdit(false); }} onUndo={() => setList(x => x.slice(0, -1))} onBin={setBin} fit={fit} locked={[]} onEdit={() => setEdit(true)} onSize={l => setList(x => x.map(y => ((y as any).id === (l as any).id ? (l as unknown as Layer) : y)))} />
        </View><BinSpot over={bin} w={box.w} h={box.h} />
      </View>
      <TouchBar list={list} onChange={setList} at={at} setAt={setAt} onAddText={() => add({ kind: 'text', value: $t('app.screens.Studio.your_text', 'Your text') + HINT, color: '#FFFFFF', outline: true })} editing={edit} setEditing={setEdit} locked={[]} fit={fit} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: S.md }}>
        <Chip label={$t(K + 'colour', 'Colour')} active={tool === 'colour'} onPress={() => setTool('colour')} /><Chip label={$t(K + 'sticker', 'Sticker')} active={tool === 'sticker'} onPress={() => setTool('sticker')} /><Chip label={$t(K + 'draw', 'Draw')} active={tool === 'draw'} onPress={() => setTool('draw')} /></View>
      {tool === 'colour' ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10 }}>{GROUNDS.map((c, i) => <Pressable key={c[0]} onPress={() => setG(i)} accessibilityRole="button" accessibilityState={{ selected: g === i }} accessibilityLabel={`${$t(K + 'colour', 'Colour')} ${i + 1}: ${colourName(c[0])}`}
        style={{ width: 48, height: 48, borderRadius: 24, borderWidth: 3, borderColor: g === i ? C.ink : 'transparent', padding: vsp(3) }}><LinearGradient colors={c as any} style={{ flex: 1, borderRadius: 20 }} /></Pressable>)}</View>
        : tool === 'sticker' ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{ARTS.map(a => <Pressable key={a} onPress={() => add({ kind: 'art', value: a })} accessibilityRole="button" accessibilityLabel={$t('app.chat.MarkupSheet.add_sticker', 'Add {e}').replace('{e}', a)} style={{ width: 52, height: 52, alignItems: 'center', justifyContent: 'center', borderRadius: 14, backgroundColor: C.surface }}><CanvasArt art={a} size={40} /></Pressable>)}</View>
        : <DrawPad strokes={strokes} onChange={setStrokes} />}
    </ScrollView></ScrollHostCtx.Provider>
    <View style={{ paddingHorizontal: S.lg, paddingTop: S.sm, paddingBottom: S.md + ins.bottom, gap: 8 }}>
      {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{err}</Text> : null}
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>{busy ? <ActivityIndicator /> : <Btn title={$t(K + 'use', 'Use this')} disabled={empty} onPress={done} />}<Btn kind="ghost" title={$t('app.chat.MarkupSheet.cancel', 'Cancel')} disabled={busy} onPress={() => close(null)} /></View></View>
  </View></MoModal>;
}
