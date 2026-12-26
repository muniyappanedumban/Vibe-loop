// Darkroom editor for picked (or already-posted) photos and videos: size presets, drag-to-position crop, zoom,
// rotate, flip, 47 Vibe Lens filters (incl. India festival presets), my saved presets and light. Edit one item, or "Apply to all". Replace or delete from here too.
import { sayWith } from '../lib/sayWith';
import { vfs } from '../theme/tokens';
import { t as $t, useConfig } from '../lib/config';
import { liveSheet } from '../theme/liveSheet';
import { MoModal } from '../lib/motion';
import React, { useMemo, useRef, useState } from 'react';
import { Mo } from '../lib/motionKit';
import { View, Text, Pressable, Modal, ScrollView, StyleSheet, PanResponder, useWindowDimensions } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { S, C } from '../theme/tokens';
import { CC } from '../chat/theme';
import { Icon, IconName } from './Icon';
import { LENSES } from './Lens';
import { LookPicker, SwipeLooks } from './LookPicker';
import { useTrueLooks } from './TrueLook';
import { LOOKS, isNewKey, nowKey } from '../lib/newLooks';
import { offeredFor } from '../lib/lensFx';
import { usePresets, useAdminPresets, MAX_PRESETS } from '../lib/presets';
import { EditedMedia } from './EditedMedia';
import { Chip, Segmented } from './UI';
import { BEAUTY_LOOKS } from '../lib/beautyCore';
import { bakeBeauty } from '../lib/beautyBake';
import { useSkyline } from '../theme/skylineHooks';   // R190 Skyline tokens
import { ASPECTS, MediaEdit, NO_EDIT, TrayItem, toApiEdit, rotatedAr, cropOf } from '../lib/media';
import { useCovered } from './VaultGate';

type Tab = 'size' | 'filter' | 'light';

export function MediaEditor({ items, startId, visible, onClose, onSave, onSaveAll, onReplace, onRemove, onBaked, tone = 'glow', allowedFilters }: {
  items: TrayItem[]; startId?: string; visible: boolean; onClose: () => void;
  onSave: (id: string, e: MediaEdit) => void; onSaveAll?: (e: MediaEdit) => void; onReplace?: (id: string) => void; onRemove?: (id: string) => void;
  /** decision 11 (features.beautyFilters, OFF): a beauty look was baked into a new photo on this phone; the tray swaps it in */
  onBaked?: (id: string, f: { uri: string; w: number; h: number }) => void;
  tone?: 'glow' | 'hush'; allowedFilters?: string[] | null;
}) {  const covered = useCovered();
  const beautyOn = useConfig(c => (c.cfg.features as any)?.beautyFilters === true) && !!onBaked; const [baking, setBaking] = useState<string | null>(null); const [bakeErr, setBakeErr] = useState<string | null>(null);

  const ins = useSafeAreaInsets(); const { width } = useWindowDimensions();
  // R190 Skyline (features.skyline, OFF = today's look): the accent and the tools panel take the Skyline tokens; the photo canvas itself
  // stays dark in every mode, so colours are judged against a neutral ground
  const sky = useSkyline(tone === 'hush' ? 'hush' : 'glow');
  const brand = sky ? sky.c.accent : tone === 'hush' ? CC.teal : C.violet;
  const skyPanel = sky ? { backgroundColor: sky.c.surface, borderTopLeftRadius: sky.radius.sheet, borderTopRightRadius: sky.radius.sheet } : null;
  const skyTool = sky ? { backgroundColor: sky.c.surface2, borderRadius: sky.radius.input } : null;
  const [cur, setCur] = useState<string | undefined>(startId); const id = cur ?? startId ?? items[0]?.id; const it = items.find(x => x.id === id);
  const [draft, setDraft] = useState<Record<string, MediaEdit>>({});
  const [peek, setPeek] = useState(false);   // press and hold to see the original (before/after)
  const [tab, setTab] = useState<Tab>('size'); const [all, setAll] = useState(false); const [soundOn, setSoundOn] = useState(true);      // a video plays with its sound while it is edited
  const e: MediaEdit = (id && draft[id]) || it?.edit || NO_EDIT;
  const set = (p: Partial<MediaEdit>) => id && setDraft(d => ({ ...d, [id]: { ...e, ...p } }));
  const srcAr = rotatedAr(it?.file.width, it?.file.height, e.rotate);
  const api = toApiEdit(e, it?.file.width, it?.file.height);
  const crop = cropOf(e, srcAr) ?? { x: 0, y: 0, w: 1, h: 1 };
  // the whole frame fits between the top row and the panel, however tall the panel is: it never covers Done
  const [room, setRoom] = useState(0); const full = Math.min(width - 32, 460); const frameW = room > 0 ? Math.max(120, Math.min(full, room * (crop.w * srcAr) / crop.h)) : full;
  // drag moves the crop window; the frame shows exactly what will be posted (R72: each drag replays the crop-grid fade)
  const start = useRef({ cx: 0.5, cy: 0.5 }); const [dragN, setDragN] = useState(0); const eRef = useRef(e); eRef.current = e; const cropRef = useRef(crop); cropRef.current = crop;
  const pan = useMemo(() => PanResponder.create({
    onStartShouldSetPanResponder: () => true, onMoveShouldSetPanResponder: () => true,
    onPanResponderGrant: () => { setDragN(n => n + 1); start.current = { cx: eRef.current.cx, cy: eRef.current.cy }; },
    onPanResponderMove: (_, g) => {
      const c = cropRef.current; const RW = frameW / c.w; const RH = RW / srcAr;
      const fx = eRef.current.flip ? -1 : 1;
      const cx = Math.min(Math.max(start.current.cx - (fx * g.dx) / RW, c.w / 2), 1 - c.w / 2);
      const cy = Math.min(Math.max(start.current.cy - g.dy / RH, c.h / 2), 1 - c.h / 2);
      set({ cx, cy });
    },
  }), [frameW, srcAr, id]);
  const adminPresets = useAdminPresets();
  const { presets, add: addPreset, remove: removePreset } = usePresets();
  const trueOn = useTrueLooks(); const lookNow = trueOn ? nowKey((e.filter ?? 'none').split('@')[0]) : 'none'; const powerNow = parseFloat((e.filter ?? '').split('@')[1] ?? '1') || 1; const withPower = (k: string, n: number) => (k === 'none' || n >= 1 ? k : `${k}@${n}`);
  const presetName = () => `${trueOn ? LOOKS.find(l => l.id === lookNow)?.name ?? 'Original' : LENSES.find(l => l.key === e.filter)?.name ?? 'Raw'}${e.light ? ` ${e.light > 0 ? '+' : ''}${Math.round(e.light * 100)}` : ''}`;
  const presetOk = (f: string) => offeredFor(f, it?.file.kind) && (f === 'none' || trueOn || !allowedFilters || allowedFilters.includes(f));
  const filters = LENSES.filter(l => (l.key === 'none' || !allowedFilters || allowedFilters.includes(l.key)) && offeredFor(l.key, it?.file.kind));
  const save = () => { if (!id) return; if (all && onSaveAll) onSaveAll(e); else onSave(id, e); onClose(); };
  const tool = (icon: IconName, label: string, onPress: () => void, on?: boolean) => (
    <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={label} accessibilityState={{ selected: !!on }} style={[st.tool, skyTool, on && { backgroundColor: brand }]}>
      <Icon name={icon} size={18} color={on ? '#fff' : C.ink} /><Text style={[st.toolT, on && { color: '#fff' }]}>{label}</Text>
    </Pressable>);
  if (!it) return null;
  return (
    <MoModal visible={visible && !covered} animationType="slide" onRequestClose={onClose} presentationStyle="fullScreen">
      <View style={[st.wrap, { paddingTop: ins.top + 8, paddingBottom: ins.bottom + 12 }]}>
        <View style={st.top}>
          <Pressable onPress={onClose} accessibilityRole="button" accessibilityLabel={$t("app.components.MediaEditor.cancel_editing", "Cancel editing")} hitSlop={10}><Text style={st.topBtn}>{$t("app.components.MediaEditor.cancel", "Cancel")}</Text></Pressable>
          <Text style={st.title}>{items.length > 1 ? `Edit ${items.indexOf(it) + 1} of ${items.length}` : 'Edit'}</Text>
          <Pressable onPress={save} accessibilityRole="button" accessibilityLabel={$t("app.components.MediaEditor.save_edits", "Save edits")} hitSlop={10} style={[st.done, { backgroundColor: brand }]}><Text style={st.doneT}>{$t("app.components.MediaEditor.done", "Done")}</Text></Pressable>
        </View>

        <View style={st.stage} onLayout={l => setRoom(l.nativeEvent.layout.height)}>
          <Pressable onPressIn={() => setPeek(true)} onPressOut={() => setPeek(false)} accessibilityRole="button" accessibilityLabel={$t('app.components.MediaEditor.compare', 'Compare with the original')} hitSlop={10} style={{ position: 'absolute', top: 8, right: 8, zIndex: 2, paddingVertical: S.xs, paddingHorizontal: S.sm, borderRadius: 999, backgroundColor: 'rgba(0,0,0,0.45)' }}><Text style={{ color: '#fff', fontWeight: '700' }}>{'\u25C9'} {$t('app.components.MediaEditor.compare_short', 'Compare')}</Text></Pressable>
          <SwipeLooks off={tab !== 'filter'} kind={it.file.kind === 'video' ? 'video' : 'photo'} value={lookNow} onPick={(k, a) => set({ filter: withPower(k, a ?? 1) })} peek={k => <EditedMedia uri={it.file.uri} kind={it.file.kind} edit={{ ...(api ?? { rotate: 0, flip: false, srcAr }), filter: k === 'none' ? undefined : k }} width={frameW} radius={18} />}>
          <View {...(trueOn && tab === 'filter' ? null : pan.panHandlers)} accessibilityLabel={$t("app.components.MediaEditor.drag_to_position_the_crop", "Drag to position the crop")} style={{ width: frameW }}>
            <EditedMedia uri={it.file.uri} kind={it.file.kind} edit={peek && api ? { ...api, filter: undefined, light: 0 } : (api ?? { rotate: 0, flip: false, srcAr })} width={frameW} radius={18} play sound={soundOn} />
            {it.file.kind === 'video' ? <Pressable hitSlop={{ top: 9, bottom: 9, left: 12, right: 12 }} onPress={() => setSoundOn(v => !v)} accessibilityRole="switch" accessibilityState={{ checked: soundOn }} accessibilityLabel={$t('app.components.MediaEditor.sound', 'Sound')}
              style={{ position: 'absolute', right: 12, bottom: 12, backgroundColor: 'rgba(0,0,0,.55)', borderRadius: 16, paddingHorizontal: S.sm, paddingVertical: S.xs }}>
              <Text style={{ color: '#fff', fontWeight: '700' }}>{soundOn ? $t('app.components.MediaEditor.sound_on', 'Sound on') : $t('app.components.MediaEditor.sound_off', 'Sound off')}</Text></Pressable> : null}
            <Mo motionKey="glow.r72_create_make_crop_grid_fade" trigger={dragN} style={StyleSheet.absoluteFill}><View pointerEvents="none" style={StyleSheet.absoluteFill}>{[1, 2].map(i => <View key={'v' + i} style={[st.grid, { left: `${(i * 100) / 3}%`, top: 0, bottom: 0, width: 1 }]} />)}{[1, 2].map(i => <View key={'h' + i} style={[st.grid, { top: `${(i * 100) / 3}%`, left: 0, right: 0, height: 1 }]} />)}</View></Mo>
          </View>
          </SwipeLooks>
          <Text style={st.hint}>{e.zoom > 1 || e.aspect !== 'orig' ? 'Drag to move the crop' : 'Pick a size, then drag to position'}</Text>
        </View>

        {items.length > 1 ? (
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm, paddingHorizontal: S.lg }} style={{ flexGrow: 0, marginTop: S.sm, marginBottom: S.sm }}>
            {items.map((x, i) => (
              <Pressable key={x.id} onPress={() => setCur(x.id)} accessibilityRole="button" accessibilityLabel={`Edit item ${i + 1}`} accessibilityState={{ selected: x.id === id }} style={[st.mini, x.id === id && { borderColor: brand }]}>
                <EditedMedia uri={x.file.uri} kind={x.file.kind} edit={toApiEdit(draft[x.id] ?? x.edit, x.file.width, x.file.height) ?? { rotate: 0, flip: false, srcAr: rotatedAr(x.file.width, x.file.height) }} width={48} height={48} radius={10} />
              </Pressable>))}
          </ScrollView>) : null}

        <View style={[st.panel, skyPanel]}>
          <Segmented options={[{ key: 'size', label: 'Size & crop' }, { key: 'filter', label: 'Filters' }, { key: 'light', label: 'Light' }]} value={tab} onChange={setTab} />
          {tab === 'size' ? (<>
            <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm }} style={{ marginTop: S.md, flexGrow: 0 }}>
              {ASPECTS.map(a => (
                <Pressable key={a.key} onPress={() => set({ aspect: a.key, cx: 0.5, cy: 0.5 })} accessibilityRole="button" accessibilityLabel={`Size ${a.label}`} accessibilityState={{ selected: e.aspect === a.key }} style={[st.size, e.aspect === a.key && { backgroundColor: brand, borderColor: brand }]}>
                  <View style={[st.sizeBox, { borderColor: e.aspect === a.key ? '#fff' : C.ink, width: a.ar ? (a.ar >= 1 ? 22 : 22 * a.ar) : 18, height: a.ar ? (a.ar >= 1 ? 22 / a.ar : 22) : 14 }]} />
                  <Text style={[st.sizeT, e.aspect === a.key && { color: '#fff' }]}>{a.label}</Text>
                </Pressable>))}
            </ScrollView>
            <View style={st.tools}>
              {tool('undo', 'Rotate', () => set({ rotate: (((e.rotate + 90) % 360) as MediaEdit['rotate']), cx: 0.5, cy: 0.5 }))}
              {tool('layers', 'Flip', () => set({ flip: !e.flip }), e.flip)}
              {tool('search', 'Zoom −', () => set({ zoom: Math.max(1, Math.round((e.zoom - 0.25) * 100) / 100) }))}
              {tool('plus', 'Zoom +', () => set({ zoom: Math.min(3, Math.round((e.zoom + 0.25) * 100) / 100) }))}
            </View>
          </>) : tab === 'filter' ? (<>
            {beautyOn && it?.file.kind === 'image' && it.file.width && it.file.height ? <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}>
              {BEAUTY_LOOKS.map(b => <Chip key={b.key} label={baking === b.key ? 'Applying…' : b.name} active={baking === b.key} onPress={() => { if (baking) return; setBaking(b.key); setBakeErr(null);
                bakeBeauty(it.file.uri, it.file.width!, it.file.height!, b.key).then(f => onBaked!(it.id, f)).catch((x: any) => setBakeErr(x?.message ?? 'That look did not work on this phone')).finally(() => setBaking(null)); }} />)}
              {bakeErr ? <Text style={{ color: '#E5484D', fontSize: vfs(12), width: '100%' }}>{bakeErr}</Text> : null}
            </View> : null}
            {trueOn ? <View style={{ marginTop: S.sm }}><LookPicker uri={it.file.kind === 'video' ? null : it.file.uri} kind={it.file.kind === 'video' ? 'video' : 'photo'} value={lookNow} onPick={(k, a) => set({ filter: withPower(k, a ?? 1) })} art={onBaked && it.file.kind === 'image' ? { uri: it.file.uri, w: it.file.width, h: it.file.height, onMade: f => onBaked(it.id, f) } : null} strength={powerNow} onStrength={n => set({ filter: withPower(lookNow, n) })} /></View> : <>
            <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm }} style={{ marginTop: S.md, flexGrow: 0 }}>
              {filters.map(l => (
                <Pressable key={l.key} onPress={() => set({ filter: l.key })} accessibilityRole="button" accessibilityLabel={`Filter ${l.name}`} accessibilityState={{ selected: (e.filter ?? '').split('@')[0] === l.key }} style={{ alignItems: 'center', width: 66 }}>
                  <View style={[st.fThumb, e.filter === l.key && { borderColor: brand }]}>
                    <EditedMedia uri={it.file.uri} kind="image" edit={{ rotate: e.rotate, flip: e.flip, srcAr: rotatedAr(it.file.width, it.file.height, e.rotate), filter: l.key === 'none' ? undefined : l.key }} width={60} height={74} radius={12} />
                  </View>
                  <Text style={[st.fName, e.filter === l.key && { color: brand }]} numberOfLines={1}>{l.name}</Text>
                </Pressable>))}
            </ScrollView>
            {/* intensity only for the simple lenses (a tint or a wash): the saved photo applies the strength to those only (layer_export.lens_overlay) */}
            {e.filter && e.filter !== 'none' && LENSES.some(x => x.key === e.filter.split('@')[0] && (x.t || x.g)) ? <View style={{ flexDirection: 'row', gap: S.sm, marginTop: S.sm, alignItems: 'center' }}>
              <Text style={st.fName}>{$t("app.components.MediaEditor.intensity", "Intensity")}</Text>
              {[25, 50, 75, 100].map(pct => { const base = e.filter.split('@')[0]; const cur = Math.round(parseFloat(e.filter.split('@')[1] ?? '1') * 100) || 100; return <Chip key={pct} label={`${pct}%`} active={cur === pct} onPress={() => set({ filter: pct === 100 ? base : `${base}@${pct / 100}` })} />; })}
            </View> : null}
            </>}
            <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm, alignItems: 'center' }} style={{ marginTop: S.sm, flexGrow: 0 }}>
              <Pressable hitSlop={{ top: 6, bottom: 6, left: 4, right: 4 }} onPress={() => (e.filter !== 'none' || e.light) && addPreset({ name: presetName(), filter: e.filter, light: e.light })} disabled={e.filter === 'none' && !e.light} accessibilityRole="button" accessibilityLabel={$t("app.components.MediaEditor.save_the_current_filter_and_light_as_my_", "Save the current filter and light as my preset")} style={[st.preset, { borderColor: brand, opacity: e.filter === 'none' && !e.light ? 0.4 : 1 }]}><Text style={[st.presetT, { color: brand }]}>+ Save preset</Text></Pressable>
              {adminPresets.filter(p => (LENSES.some(l => l.key === p.filter) || isNewKey(p.filter)) && presetOk(p.filter)).map(p => (
                <Pressable hitSlop={{ top: 6, bottom: 6, left: 4, right: 4 }} key={p.id} onPress={() => set({ filter: p.filter, light: p.light })} accessibilityRole="button" accessibilityLabel={`LoopVib preset ${p.name}`} style={[st.preset, e.filter === p.filter && e.light === p.light && { borderColor: brand }]}><Text style={st.presetT}>✦ {p.name}</Text></Pressable>))}
              {presets.filter(p => presetOk(p.filter)).map(p => (
                <Pressable hitSlop={{ top: 6, bottom: 6, left: 4, right: 4 }} key={p.id} onPress={() => set({ filter: p.filter, light: p.light })} onLongPress={() => removePreset(p.id)} accessibilityRole="button" accessibilityLabel={`My preset ${p.name}`} accessibilityHint={$t("app.components.MediaEditor.long_press_to_delete", "Long press to delete")} style={[st.preset, e.filter === p.filter && e.light === p.light && { borderColor: brand }]}><Text style={st.presetT}>{p.name}</Text></Pressable>))}
              {presets.length ? <Text style={st.presetHint}>{sayWith($t('app.components.MediaEditor.long_press_to_delete_up_to', "Long-press to delete · up to {x}"), MAX_PRESETS)}</Text> : null}
            </ScrollView>
          </>) : (
            <View style={st.lightRow}>
              {tool('eye', 'Darker', () => set({ light: Math.max(-0.5, Math.round((e.light - 0.1) * 10) / 10) }))}
              <Text style={st.lightV} accessibilityLiveRegion="polite">{e.light > 0 ? `+${Math.round(e.light * 100)}` : Math.round(e.light * 100)}</Text>
              {tool('spark', 'Brighter', () => set({ light: Math.min(0.5, Math.round((e.light + 0.1) * 10) / 10) }))}
            </View>)}
          <View style={st.foot}>
            {items.length > 1 && onSaveAll ? (
              <Pressable onPress={() => setAll(a => !a)} accessibilityRole="switch" accessibilityState={{ checked: all }} aria-checked={all} style={st.allRow}>
                <View style={[st.check, all && { backgroundColor: brand, borderColor: brand }]}>{all ? <Icon name="check" size={13} color="#fff" stroke={2.6} /> : null}</View>
                <Text style={st.allT}>{$t("app.components.MediaEditor.apply_to_all", "Apply to all")} {items.length}</Text>
              </Pressable>) : <View style={{ flex: 1 }} />}
            <Pressable onPress={() => set(NO_EDIT)} accessibilityRole="button" accessibilityLabel={$t("app.components.MediaEditor.reset_edits", "Reset edits")} hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }}><Text style={st.link}>{$t("app.components.MediaEditor.reset", "Reset")}</Text></Pressable>
            {onReplace ? <Pressable onPress={() => { onReplace(it.id); onClose(); }} accessibilityRole="button" accessibilityLabel={$t("app.components.MediaEditor.replace_this_item", "Replace this item")} hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }}><Text style={st.link}>{$t("app.components.MediaEditor.replace", "Replace")}</Text></Pressable> : null}
            {onRemove ? <Pressable onPress={() => { onRemove(it.id); const rest = items.filter(x => x.id !== it.id); if (rest.length) setCur(rest[0].id); else onClose(); }} accessibilityRole="button" accessibilityLabel={$t("app.components.MediaEditor.delete_this_item", "Delete this item")} hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }}><Text style={[st.link, { color: C.danger }]}>{$t("app.components.MediaEditor.delete", "Delete")}</Text></Pressable> : null}
          </View>
        </View>
      </View>
    </MoModal>
  );
}

const st = liveSheet(() => StyleSheet.create({
  preset: { paddingHorizontal: S.md, paddingVertical: S.sm, borderRadius: 999, borderWidth: 1.5, borderColor: C.line },
  presetT: { fontSize: vfs(12), fontWeight: '700', color: C.ink }, presetHint: { fontSize: vfs(11), color: C.inkSoft },
  wrap: { flex: 1, backgroundColor: '#0B1022' },
  top: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: S.lg, marginBottom: S.sm },
  topBtn: { color: 'rgba(255,255,255,.85)', fontWeight: '600', fontSize: vfs(16) }, title: { color: '#fff', fontWeight: '700', fontSize: vfs(17) },
  done: { paddingHorizontal: S.lg, height: 38, borderRadius: 19, alignItems: 'center', justifyContent: 'center' }, doneT: { color: '#fff', fontWeight: '700', fontSize: vfs(15) },
  stage: { flex: 1, alignItems: 'center', justifyContent: 'center', paddingHorizontal: S.lg },
  grid: { position: 'absolute', backgroundColor: 'rgba(255,255,255,.35)' },
  hint: { color: 'rgba(255,255,255,.6)', fontSize: vfs(12), marginTop: S.sm },
  mini: { width: 52, height: 52, borderRadius: 12, borderWidth: 2, borderColor: 'transparent', padding: 0, overflow: 'hidden' },
  panel: { backgroundColor: C.surface, borderTopLeftRadius: 24, borderTopRightRadius: 24, padding: S.lg, marginHorizontal: 0 },
  size: { alignItems: 'center', justifyContent: 'center', gap: S.xs, minWidth: 74, height: 64, borderRadius: 16, borderWidth: 1, borderColor: C.line, backgroundColor: C.surface, paddingHorizontal: S.sm },
  sizeBox: { borderWidth: 2, borderRadius: 3 }, sizeT: { fontSize: vfs(12), fontWeight: '700', color: C.ink },
  tools: { flexDirection: 'row', gap: S.sm, marginTop: S.md },
  tool: { flex: 1, minHeight: 48, borderRadius: 14, backgroundColor: C.track, alignItems: 'center', justifyContent: 'center', gap: 2 },
  toolT: { fontSize: vfs(11), fontWeight: '700', color: C.ink },
  fThumb: { borderRadius: 14, borderWidth: 2.5, borderColor: 'transparent', overflow: 'hidden' },
  fName: { fontSize: vfs(11), fontWeight: '600', color: C.inkSoft, marginTop: S.xs },
  lightRow: { flexDirection: 'row', alignItems: 'center', gap: S.md, marginTop: S.md },
  lightV: { fontSize: vfs(22), fontWeight: '700', color: C.ink, minWidth: 56, textAlign: 'center' },
  foot: { flexDirection: 'row', alignItems: 'center', gap: S.lg, marginTop: S.md },
  allRow: { flex: 1, flexDirection: 'row', alignItems: 'center', gap: S.sm, minHeight: 44 },
  check: { width: 22, height: 22, borderRadius: 7, borderWidth: 2, borderColor: C.line, alignItems: 'center', justifyContent: 'center' },
  allT: { fontWeight: '700', color: C.ink }, link: { fontWeight: '700', color: C.violet },
}));
