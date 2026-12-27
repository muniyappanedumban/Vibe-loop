// Magic Edit (owner approved the design, 13 Dec; features.magicEdit, OFF): one screen for a photo or video anywhere in the app. Erase by painting, remove
// words, remove a mark from your own media, many sizes at once, magic filters. Each step gives a new file; Undo goes back, and the first file is never changed.
import { vfs, vsp } from '../theme/tokens';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { ActivityIndicator, Image, PanResponder, Pressable, ScrollView, Text, View, useWindowDimensions } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Svg, { Path, Rect } from 'react-native-svg';
import { MoModal } from '../lib/motion';
import { t as $t, useSwitch } from '../lib/config';
import { call, online } from '../lib/api';
import { showUrl } from '../lib/showUrl';
import { uploadMedia } from '../lib/uploads';
import { useSkyline } from '../theme/skylineHooks';
import { C, S, T } from '../theme/tokens';
import { Btn, Chip, LoadState } from './UI';
import { Icon, type IconName } from './Icon';
import { EditedMedia } from './EditedMedia';
import { useCovered } from './VaultGate';
import { boxOf, findText, fitIn, loadTools, priceOf, rupees, thin, toolsFor, waitJob, type Box, type Made, type Stroke, type ToolId, type Tools } from '../lib/magicEdit';
import type { Use } from '../lib/textFonts';

type File = { uri: string; url?: string; kind: 'image' | 'video'; mime?: string; name?: string; width?: number; height?: number };
const NAME: Record<string, [string, string, IconName]> = { erase: ['app.components.MagicEdit.erase', 'Eraser', 'wand'], textRemove: ['app.components.MagicEdit.remove_text', 'Remove text', 'text'], ownMark: ['app.components.MagicEdit.watermark', 'Watermark', 'shield'],
  sizes: ['app.components.MagicEdit.sizes', 'Sizes', 'layers'], filters: ['app.components.MagicEdit.filters', 'Magic filters', 'palette'] };
const BRUSH: [string, number][] = [['S', 0.03], ['M', 0.06], ['L', 0.12]];

/** The button under picked photos and videos, and the screen it opens. Nothing is shown while the switch is off or no tool is open here. */
export function MagicEdit({ tray, use, onError, onSwap }: { tray: any; use: Use; onError: (m: string) => void; onSwap?: (was: string, now: string) => void }) {
  const on = useSwitch('magicEdit'); const [tools, setTools] = useState<Tools | null>(null); const [at, setAt] = useState<any | null>(null);
  useEffect(() => { if (!on || !online()) { setTools(null); return; } let live = true; loadTools(use).then(t => live && setTools(t)).catch(() => live && setTools(null)); return () => { live = false; }; }, [on, use]);
  if (!on || !tools || !toolsFor(tools, false).length) return null;
  const put = (f: File) => { const ok = tray.swapDone(at, { url: f.url!, uri: f.uri, kind: f.kind, width: f.width, height: f.height }); if (!ok) onError($t('app.components.MagicEdit.changed', 'The photo changed meanwhile, so this was not applied')); else onSwap?.(at.file.uri, f.uri); setAt(null); };
  const addAll = (l: File[]) => { if (!tray.appendRemote(l.map(f => ({ url: f.url!, uri: f.uri, kind: f.kind, width: f.width, height: f.height })))) { onError(`Up to ${tray.max} items`); return; } setAt(null); };
  return <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
    {(tray.items as any[]).map((x, i) => toolsFor(tools, x.file.kind === 'video').length ? <Btn key={x.id} small kind="ghost" icon="wand" disabled={tray.locked} title={tray.items.length > 1 ? `${$t('app.components.MagicEdit.magic', 'Magic')} ${i + 1}` : $t('app.components.MagicEdit.magic', 'Magic')} onPress={() => setAt(x)} /> : null)}
    {at ? <MagicScreen file={{ uri: at.file.uri, url: at.url, kind: at.file.kind, mime: at.file.mime, name: at.file.name, width: at.file.width, height: at.file.height }} tools={tools} use={use} onUse={put} onAddAll={addAll} onClose={() => setAt(null)} /> : null}
  </View>;
}

export function MagicScreen({ file, tools, use, onUse, onAddAll, onClose }: { file: File; tools: Tools; use: Use; onUse: (f: File) => void; onAddAll?: (l: File[]) => void; onClose: () => void }) {
  const covered = useCovered(); const ins = useSafeAreaInsets(); const win = useWindowDimensions(); const sky = useSkyline(use === 'chat' ? 'hush' : 'glow'); const brand = sky ? sky.c.accent : C.violet;
  const [steps, setSteps] = useState<File[]>([file]); const now = steps[steps.length - 1]; const video = file.kind === 'video';
  const list = toolsFor(tools, video); const [tool, setTool] = useState<ToolId>(list[0]);
  const [strokes, setStrokes] = useState<Stroke[]>([]); const [boxes, setBoxes] = useState<(Box & { off?: boolean })[]>([]); const [brush, setBrush] = useState(0.06);
  const [own, setOwn] = useState(false); const [busy, setBusy] = useState(''); const [msg, setMsg] = useState(''); const [ask, setAsk] = useState<{ text: string; go: () => void } | null>(null);
  const [sizes, setSizes] = useState<string[]>(['1:1', '9:16']); const [fill, setFill] = useState<'blur' | 'crop' | 'colour'>('blur'); const [made, setMade] = useState<File[]>([]);
  const [looks, setLooks] = useState<{ id: string; label: string }[] | null>(null); const [looksErr, setLooksErr] = useState<string | null>(null); const [looked, setLooked] = useState(false);      // null: still coming
  const [ar, setAr] = useState(file.width && file.height ? file.width / file.height : 1); const live = useRef(true); useEffect(() => { live.current = true; return () => { live.current = false; }; }, []);
  useEffect(() => { if (now.width && now.height) setAr(now.width / now.height); else if (!video) Image.getSize(now.uri, (w, h) => { if (live.current && w && h) setAr(w / h); }, () => {}); }, [now.uri]);
  const loadLooks = () => { setLooksErr(null); call<any[]>('GET', '/media/magic/filters').then(l => live.current && setLooks(l)).catch(e => live.current && setLooksErr(e?.message ?? $t('app.components.MagicEdit.looks_failed', "The looks didn't load"))); };
  useEffect(() => { if (tool === 'filters' && !looks?.length) loadLooks(); }, [tool]);
  const pick = (t: ToolId) => { setTool(t); setStrokes([]); setBoxes([]); setMsg(''); setAsk(null); setMade([]); setLooked(false); };

  // painting (a photo's eraser) or drawing a box (words, marks, videos)
  const { w, h } = fitIn(Math.min(win.width - 24, 520), win.height * 0.46, ar); const paint = tool === 'erase' && !video; const marks = tool === 'erase' || tool === 'textRemove' || tool === 'ownMark';
  const cur = useRef<number[] | null>(null); const [, tick] = useState(0); const pt = (e: any): [number, number] => [Math.max(0, Math.min(1, e.nativeEvent.locationX / w)), Math.max(0, Math.min(1, e.nativeEvent.locationY / h))];
  const pan = useMemo(() => PanResponder.create({
    onStartShouldSetPanResponder: () => marks && !busy, onMoveShouldSetPanResponder: () => marks && !busy, onPanResponderTerminationRequest: () => false,
    onPanResponderGrant: e => { cur.current = pt(e); tick(n => n + 1); }, onPanResponderMove: e => { if (cur.current) { cur.current.push(...pt(e)); tick(n => n + 1); } },
    onPanResponderRelease: () => { const p = cur.current; cur.current = null; tick(n => n + 1); if (!p) return;
      if (paint) { if (strokes.length < 40) setStrokes(s => [...s, { points: thin(p), size: brush }]); return; }
      const b = boxOf([p[0], p[1]], [p[p.length - 2], p[p.length - 1]]);
      if (b) setBoxes(x => (x.length < 20 ? [...x, b] : x)); else setBoxes(x => x.map(y => (p[0] >= y.x && p[0] <= y.x + y.w && p[1] >= y.y && p[1] <= y.y + y.h ? { ...y, off: !y.off } : y))); },
    onPanResponderTerminate: () => { cur.current = null; },
  }), [w, h, marks, paint, busy, strokes.length, brush]);
  const path = (p: number[]) => p.reduce((d, v, i) => d + (i % 2 ? `${(v * h).toFixed(1)} ` : `${i ? 'L' : 'M'}${(v * w).toFixed(1)} `), '') + (p.length === 2 ? `L${(p[0] * w + 0.1).toFixed(1)} ${(p[1] * h).toFixed(1)}` : '');

  const run = async (label: string, f: () => Promise<void>) => { if (busy) return; setBusy(label); setMsg(''); setAsk(null); try { await f(); } catch (e: any) { if (live.current) setMsg(e?.message ?? $t('app.components.MagicEdit.failed', 'That did not work. Try again.')); } finally { if (live.current) setBusy(''); } };
  const working = $t('app.components.MagicEdit.working', 'Working…');
  const urlOf = async () => { if (now.url) return now.url; const u = (await uploadMedia(now.uri, now.mime || (video ? 'video/mp4' : 'image/jpeg'), now.name || (video ? 'video.mp4' : 'photo.jpg'))).url; setSteps(s => s.map(x => (x.uri === now.uri ? { ...x, url: u } : x))); return u; };
  const done = (f: File) => { if (!live.current) return; setSteps(s => [...s, f]); setStrokes([]); setBoxes([]); setLooked(false); };
  /** Asks first when today's count is used up and more can be bought; the price is never a surprise. */
  const paid = (n: number, go: (pay: number) => void) => run(working, async () => { const p = await priceOf(tool, n, use);
    if (!p.over || !p.price) { if (p.over && !p.canBuy) { setMsg($t('app.components.MagicEdit.used_up', "You've used today's edits. You get more tomorrow.")); return; } setTimeout(() => go(0), 0); return; }
    setAsk({ text: `${$t('app.components.MagicEdit.costs', "You've used today's edits. This one costs")} ${rupees(p.price)} ${$t('app.components.MagicEdit.from_credits', 'from your service credits. A failed edit is not charged.')}`, go: () => go(p.price!) }); });
  const goClean = (pay: number) => run(working, async () => {
    const r = await call<{ url?: string; jobs?: string[] }>('POST', '/media/magic-edit/clean', { url: await urlOf(), tool, use, own, pay, boxes: boxes.filter(b => !b.off).map(({ off: _o, ...b }) => b), strokes }, 120000);
    if (r.url) return done({ uri: showUrl(r.url)!, url: r.url, kind: 'image', width: now.width, height: now.height });
    setBusy($t('app.components.MagicEdit.video_wait', 'Working on every frame. Keep this open.')); const j = await waitJob(r.jobs![0], () => live.current); if (j) done({ ...j, kind: 'video', width: now.width, height: now.height }); });
  const goSizes = (pay: number) => run(working, async () => {
    const r = await call<{ items?: Made[]; jobs?: string[] }>('POST', '/media/magic-edit/sizes', { url: await urlOf(), sizes, fill, use, pay }, 120000);
    if (r.items) return setMade(r.items.map(m => ({ uri: showUrl(m.url)!, url: m.url, kind: 'image', width: m.width, height: m.height, name: m.size ?? '' })));
    setBusy($t('app.components.MagicEdit.video_wait', 'Working on every frame. Keep this open.')); const out: File[] = [];
    for (const [i, id] of r.jobs!.entries()) { const j = await waitJob(id, () => live.current); if (!j) return; const [a, b] = sizes[i].split(':').map(Number); out.push({ ...j, kind: 'video', width: a * 120, height: b * 120, name: sizes[i] }); setMade([...out]); } });
  const goFilter = (f: string) => paid(1, pay => run(working, async () => { const r = await call<{ url: string }>('POST', '/media/magic', { url: await urlOf(), filter: f, use, pay }, 60000); done({ uri: showUrl(r.url)!, url: r.url, kind: 'image', width: now.width, height: now.height }); }));
  const look = () => run(working, async () => { const r = await findText(await urlOf(), use); setBoxes(r.boxes); setLooked(true); if (!r.boxes.length) setMsg($t('app.components.MagicEdit.no_text', 'No words were found. Draw a box around them.')); });

  const marked = paint ? strokes.length : boxes.filter(b => !b.off).length; const needsOwn = tool === 'textRemove' || tool === 'ownMark'; const info = tools.tools[tool];
  const tip = video ? $t('app.components.MagicEdit.tip_video', 'Draw a box around something that stays in one place. It is removed from the whole video.') : paint ? $t('app.components.MagicEdit.tip_paint', 'Paint over what should go. Plain areas such as sky and walls work best.')
    : tool === 'textRemove' ? $t('app.components.MagicEdit.tip_text', 'Tap a box to keep those words. Draw a box around words that were missed.') : $t('app.components.MagicEdit.tip_mark', 'Draw a box around the mark. A creator’s name on somebody else’s post stays.');
  return <MoModal visible={!covered} animationType="slide" onRequestClose={onClose} presentationStyle="fullScreen">
    <View style={{ flex: 1, backgroundColor: sky?.c.bg ?? C.bg, paddingTop: ins.top + 8, paddingBottom: ins.bottom }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, paddingHorizontal: S.lg }}>
        <Btn small kind="ghost" title={$t('app.components.MagicEdit.cancel', 'Cancel')} onPress={onClose} /><Text style={[T.h3, { flex: 1, textAlign: 'center' }]}>{$t('app.components.MagicEdit.magic', 'Magic')}</Text>
        <Btn small title={$t('app.components.MagicEdit.use_it', 'Use it')} disabled={!!busy || steps.length < 2} onPress={() => onUse(now)} /></View>
      <ScrollView contentContainerStyle={{ padding: vsp(12), paddingBottom: S.xl }} scrollEnabled={!cur.current}>
        <View style={{ width: w, height: h, alignSelf: 'center', borderRadius: sky?.radius.card ?? 22, overflow: 'hidden', backgroundColor: C.night }}>
          {video ? <EditedMedia uri={now.uri} kind="video" edit={{ rotate: 0, flip: false, srcAr: ar }} width={w} height={h} play /> : <Image source={{ uri: now.uri }} style={{ width: w, height: h }} resizeMode="cover" accessibilityLabel={$t('app.components.MagicEdit.picture', 'Your picture')} />}
          <View {...pan.panHandlers} style={{ position: 'absolute', left: 0, top: 0, right: 0, bottom: 0 }} accessible accessibilityLabel={marks ? tip : $t('app.components.MagicEdit.picture', 'Your picture')}>
            <Svg width={w} height={h} pointerEvents="none">{strokes.map((s, i) => <Path key={i} d={path(s.points)} stroke={brand} strokeOpacity={0.6} strokeWidth={s.size * w} strokeLinecap="round" strokeLinejoin="round" fill="none" />)}
              {cur.current ? paint ? <Path d={path(cur.current)} stroke={brand} strokeOpacity={0.6} strokeWidth={brush * w} strokeLinecap="round" strokeLinejoin="round" fill="none" />
                : (() => { const p = cur.current!, b = boxOf([p[0], p[1]], [p[p.length - 2], p[p.length - 1]]); return b ? <Rect x={b.x * w} y={b.y * h} width={b.w * w} height={b.h * h} stroke="#fff" strokeWidth={2} strokeDasharray="6 4" fill="none" /> : null; })() : null}
              {boxes.map((b, i) => <Rect key={'b' + i} x={b.x * w} y={b.y * h} width={b.w * w} height={b.h * h} rx={6} stroke={b.off ? '#FFFFFF88' : '#fff'} strokeWidth={2} strokeDasharray={b.off ? '2 6' : undefined} fill={brand} fillOpacity={b.off ? 0 : 0.35} />)}</Svg></View>
        </View>
        <View style={{ flexDirection: 'row', justifyContent: 'center', gap: S.sm, marginTop: S.sm }}>
          <Btn small kind="ghost" icon="undo" title={$t('app.components.MagicEdit.undo', 'Undo')} disabled={!!busy || (!strokes.length && !boxes.length && steps.length < 2)} onPress={() => { setMade([]); if (strokes.length) setStrokes(s => s.slice(0, -1)); else if (boxes.length) setBoxes(b => b.slice(0, -1)); else setSteps(s => s.slice(0, -1)); }} /></View>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'center', gap: S.sm, marginTop: S.md }}>{list.map(k => <Pressable key={k} disabled={!!busy} onPress={() => pick(k)} accessibilityRole="button" accessibilityState={{ selected: k === tool }} accessibilityLabel={$t(NAME[k][0], NAME[k][1])}
          style={{ width: 88, minHeight: 64, borderRadius: sky?.radius.input ?? 16, alignItems: 'center', justifyContent: 'center', gap: 4, backgroundColor: k === tool ? brand : sky?.c.surface2 ?? C.violetSoft }}><Icon name={NAME[k][2]} size={20} color={k === tool ? '#fff' : C.ink} duo={false} /><Text style={{ fontSize: vfs(12), fontWeight: '700', textAlign: 'center', color: k === tool ? '#fff' : C.ink }}>{$t(NAME[k][0], NAME[k][1])}</Text></Pressable>)}</View>
        {info && info.left != null ? <Text style={[T.small, { textAlign: 'center', marginTop: S.sm }]}>{`${info.left} ${$t('app.components.MagicEdit.left_today', 'left today')}`}</Text> : null}
        {marks ? <><Text style={[T.small, { marginTop: S.md }]}>{tip}</Text>
          {paint ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>{BRUSH.map(([n, v]) => <Chip key={n} label={`${$t('app.components.MagicEdit.brush', 'Brush')} ${n}`} active={brush === v} onPress={() => setBrush(v)} />)}</View> : null}
          {tool === 'textRemove' && !video && !looked ? <View style={{ marginTop: S.sm }}><Btn small kind="ghost" icon="search" title={$t('app.components.MagicEdit.find_text', 'Find the words')} disabled={!!busy} onPress={look} /></View> : null}
          {needsOwn ? <Pressable onPress={() => setOwn(v => !v)} accessibilityRole="checkbox" accessibilityState={{ checked: own }} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, minHeight: 48, marginTop: S.sm }}>
            <View style={{ width: 24, height: 24, borderRadius: 8, borderWidth: 2, borderColor: own ? brand : C.line, backgroundColor: own ? brand : 'transparent', alignItems: 'center', justifyContent: 'center' }}>{own ? <Icon name="check" size={14} color="#fff" stroke={2.6} /> : null}</View>
            <Text style={[T.body, { flex: 1 }]}>{$t('app.components.MagicEdit.mine', 'This photo or video is mine')}</Text></Pressable> : null}
          <View style={{ marginTop: S.md }}><Btn title={busy || $t('app.components.MagicEdit.remove', 'Remove')} disabled={!!busy || !marked || (needsOwn && !own)} onPress={() => paid(1, goClean)} /></View></> : null}
        {tool === 'sizes' ? <><Text style={[T.small, { marginTop: S.md }]}>{$t('app.components.MagicEdit.tip_sizes', 'Choose one or more. Each becomes its own copy.')}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>{tools.sizes.map(x => <Chip key={x} label={x} active={sizes.includes(x)} onPress={() => setSizes(s => (s.includes(x) ? s.filter(y => y !== x) : [...s, x]))} />)}</View>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>{([['blur', $t('app.components.MagicEdit.fit_blur', 'Fit with blur')], ['crop', $t('app.components.MagicEdit.fit_crop', 'Crop')], ['colour', $t('app.components.MagicEdit.fit_black', 'Black bars')]] as const).map(([k, n]) => <Chip key={k} label={n} active={fill === k} onPress={() => setFill(k)} />)}</View>
          <View style={{ marginTop: S.md }}><Btn title={busy || `${$t('app.components.MagicEdit.make', 'Make')} ${sizes.length}`} disabled={!!busy || !sizes.length} onPress={() => paid(sizes.length, goSizes)} /></View>
          {made.length ? <><ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm, paddingVertical: S.md }}>{made.map(m => <Pressable key={m.url} onPress={() => onUse(m)} accessibilityRole="button" accessibilityLabel={`${$t('app.components.MagicEdit.use_it', 'Use it')} ${m.name}`} style={{ alignItems: 'center', gap: 4 }}>
            {m.kind === 'image' ? <Image source={{ uri: m.uri }} style={{ height: 120, width: 120 * ((m.width ?? 1) / (m.height ?? 1)), borderRadius: 12 }} /> : <View style={{ height: 120, width: 120 * ((m.width ?? 1) / (m.height ?? 1)), borderRadius: 12, backgroundColor: C.night, alignItems: 'center', justifyContent: 'center' }}><Icon name="play" size={24} color="#fff" /></View>}<Text style={T.small}>{m.name}</Text></Pressable>)}</ScrollView>
            <Text style={T.small}>{$t('app.components.MagicEdit.tap_one', 'Tap one to use it in place of yours.')}</Text>{onAddAll ? <View style={{ marginTop: S.sm }}><Btn kind="ghost" title={$t('app.components.MagicEdit.add_all', 'Add all')} disabled={!!busy} onPress={() => onAddAll(made)} /></View> : null}</> : null}</> : null}
        {tool === 'filters' && looks === null ? <LoadState loading={!looksErr} err={looksErr} onRetry={loadLooks} /> : null}
        {tool === 'filters' && looks !== null && !looks.length ? <Text style={[T.small, { marginTop: S.md }]}>{$t('app.components.MagicEdit.no_looks', 'No looks are offered right now')}</Text> : null}
        {tool === 'filters' && looks?.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}>{looks.map(l => <Chip key={l.id} label={l.label} onPress={() => { if (!busy) goFilter(l.id); }} />)}</View> : null}
        {busy ? <View style={{ flexDirection: 'row', justifyContent: 'center', alignItems: 'center', gap: S.sm, marginTop: S.md }}><ActivityIndicator color={brand} /><Text style={T.small}>{busy}</Text></View> : null}
        {msg ? <Text accessibilityLiveRegion="polite" style={[T.body, { color: C.danger, marginTop: S.md }]}>{msg}</Text> : null}
        {ask ? <View style={{ marginTop: S.md, gap: S.sm }}><Text style={T.body}>{ask.text}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small title={$t('app.components.MagicEdit.pay', 'Pay and continue')} onPress={ask.go} /><Btn small kind="ghost" title={$t('app.components.MagicEdit.not_now', 'Not now')} onPress={() => setAsk(null)} /></View></View> : null}
        <Text style={[T.small, { marginTop: S.lg, textAlign: 'center' }]}>{$t('app.components.MagicEdit.private', 'Your photo is worked on by our own server and isn’t sent to another company. The original is kept.')}</Text>
      </ScrollView>
    </View>
  </MoModal>;
}
