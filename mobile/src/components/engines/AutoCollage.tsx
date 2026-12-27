// Collage (features.autoCollage, OFF): two to eight photos laid out by themselves. Tap the sheet for another layout; the photos glide to their new places.
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Animated, Image, Pressable, Text, View, useWindowDimensions } from 'react-native';
import { type Box, coverPart, plan } from '../../lib/collagePlan';
import { t as $t } from '../../lib/config';
import { pickMany } from '../../lib/media';
import { useEngineRun } from '../../lib/engineRun';
import { makeSheet } from '../../lib/sheet';
import { useEngineValues } from '../../lib/socialEngines';
import { toCreate } from '../../lib/toCreate';
import { S, T } from '../../theme/tokens';
import { SlideBar } from '../SlideBar';
import { Btn, Chip } from '../UI';
const K = 'app.components.engines.AutoCollage.'; const SHAPES: [string, number][] = [['1:1', 1], ['4:5', 0.8], ['9:16', 0.5625]]; const BACKS = ['#FFFFFF', '#0F8F7D', '#17131C', '#FFE27A', '#FFB3CF', '#7A5CFF'];
type P = { uri: string; w: number; h: number };
function Place({ p, to, gap, round, still }: { p: P; to: Box; gap: number; round: number; still: boolean }) {
  const a = useRef({ x: new Animated.Value(to.x), y: new Animated.Value(to.y), w: new Animated.Value(to.w), h: new Animated.Value(to.h) }).current; const g = gap / 2;
  useEffect(() => { for (const k of ['x', 'y', 'w', 'h'] as const) still ? a[k].setValue(to[k]) : Animated.spring(a[k], { toValue: to[k], speed: 14, bounciness: 5, useNativeDriver: false }).start(); }, [to.x, to.y, to.w, to.h, still]);   // eslint-disable-line react-hooks/exhaustive-deps
  const w = Math.max(1, to.w - gap), h = Math.max(1, to.h - gap), [l, t, r] = coverPart(p.w, p.h, w, h), full = w / (r - l);
  return <Animated.View pointerEvents="none" style={{ position: 'absolute', left: Animated.add(a.x, g), top: Animated.add(a.y, g), width: Animated.subtract(a.w, gap), height: Animated.subtract(a.h, gap), borderRadius: Math.min(round, w / 2, h / 2), overflow: 'hidden' }}><Image source={{ uri: p.uri }} accessible={false} style={{ position: 'absolute', width: full, height: (full * p.h) / p.w, left: -l * full, top: (-t * full * p.h) / p.w }} /></Animated.View>;
}
export function AutoCollage({ navigation }: any) {
  const own = useEngineValues('autoCollage'); const { still } = useEngineRun('autoCollage'); const win = useWindowDimensions(); const [pics, setPics] = useState<P[]>([]); const [seed, setSeed] = useState(5); const [gap, setGap] = useState(own.collageGap); const [round, setRound] = useState(own.collageRound); const [shape, setShape] = useState(1); const [back, setBack] = useState(BACKS[0]); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  const W = Math.min(win.width - S.lg * 2, win.height * 0.46 * shape), H = W / shape; const pad = Math.max(gap / 2, 4); const at = useMemo(() => plan(seed, pics.length, W - pad * 2, H - pad * 2), [seed, pics.length, W, H, pad]);
  const choose = async () => { try { const got = await pickMany('gallery', { allow: 'images', max: own.collageMost }); const l = got.filter(f => f.width && f.height).map(f => ({ uri: f.uri, w: f.width!, h: f.height! })); if (l.length === 1) setErr($t(K + 'two', 'Choose at least two photos')); else if (l.length) { setErr(null); setPics(l); setSeed(s => s + 1); } } catch (e: any) { setErr(e?.message ?? null); } };
  const use = async () => { if (busy) return; setBusy(true); try { const r = await makeSheet(W, H, back, pics.map((p, i) => ({ uri: p.uri, pw: p.w, ph: p.h, x: at[i].x + pad + gap / 2, y: at[i].y + pad + gap / 2, w: at[i].w - gap, h: at[i].h - gap, round }))); if (!r) throw new Error('sheet'); await toCreate(navigation, r, 'collage'); } catch { setErr($t(K + 'cant', 'This collage could not be made on this phone')); setBusy(false); } };
  return <View style={{ gap: S.md }}>
    {pics.length ? <Pressable onPress={() => setSeed(s => s + 1)} accessibilityRole="button" accessibilityLabel={$t(K + 'sheet', 'Your collage')} accessibilityHint={$t(K + 'tap', 'Tap for a new layout')} style={{ alignSelf: 'center', width: W, height: H, backgroundColor: back, borderRadius: 6, overflow: 'hidden' }}><View style={{ position: 'absolute', left: pad, top: pad }}>{pics.map((p, i) => at[i] ? <Place key={p.uri + i} p={p} to={at[i]} gap={gap} round={round} still={still} /> : null)}</View></Pressable> : <Text style={T.body}>{$t(K + 'why', 'Choose your photos. They are laid out by themselves, another way each time you tap.')}</Text>}
    {pics.length ? <View style={{ gap: S.sm }}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{SHAPES.map(([l, r]) => <Chip key={l} label={l} active={shape === r} onPress={() => setShape(r)} />)}</View><View style={{ flexDirection: 'row', gap: S.sm }}>{BACKS.map((c, i) => <Pressable key={c} onPress={() => setBack(c)} hitSlop={4} accessibilityRole="radio" accessibilityState={{ checked: back === c }} accessibilityLabel={$t(K + 'colour', 'Colour {n}').replace('{n}', String(i + 1))} style={{ width: 40, height: 40, borderRadius: 20, backgroundColor: c, borderWidth: back === c ? 3 : 1, borderColor: back === c ? '#7A5CFF' : '#8888' }} />)}</View>
      <SlideBar label={$t(K + 'gap', 'Gap')} min={0} max={14} step={1} unit="" value={gap} onChange={setGap} /><SlideBar label={$t(K + 'corners', 'Corners')} min={0} max={30} step={2} unit="" value={round} onChange={setRound} /></View> : null}
    {err ? <Text style={T.small} accessibilityLiveRegion="polite">{err}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn style={{ flexGrow: 1 }} kind={pics.length ? 'ghost' : undefined} icon="image" title={pics.length ? $t(K + 'other', 'Other photos') : $t(K + 'choose', 'Choose photos')} onPress={choose} />{pics.length ? <><Btn style={{ flexGrow: 1 }} kind="ghost" title={$t(K + 'mix', 'Mix again')} onPress={() => setSeed(s => s + 1)} /><Btn style={{ flexGrow: 1 }} title={$t(K + 'use', 'Use')} disabled={busy} onPress={use} /></> : null}</View>
  </View>;
}
