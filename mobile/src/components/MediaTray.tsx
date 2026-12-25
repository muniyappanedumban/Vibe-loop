// V7-MEDIA tray: the picked photos/videos before publish. Thumbnails with order numbers, video length, per-item upload
// progress, retry on failure, replace and remove, plus an add tile (Gallery · Photo · Record). Used by Make (Drops,
// Blinks, Flicks), Moods, chat, comments and Edit profile so every surface picks media the same way.
import { vfs, vsp } from '../theme/tokens';
import { t as $t, useFeature } from '../lib/config';
import { slotAfterDrag } from '../lib/touchLayers';
import { liveSheet } from '../theme/liveSheet';
import React, { useRef, useState } from 'react';
import { HOLDS } from '../lib/holds';
import { Mo } from '../lib/motionKit';
import { View, Text, Pressable, ScrollView, StyleSheet, PanResponder } from 'react-native';
import { C } from '../theme/tokens';
import { CC } from '../chat/theme';
import { Icon, IconName } from './Icon';
import { pickMany, PickOpts, useMediaTray, toApiEdit, rotatedAr, isNoEdit } from '../lib/media';
import { EditedMedia } from './EditedMedia';
import { MediaEditor } from './MediaEditor';
import { MagicEdit } from './MagicEdit';
import type { Use } from '../lib/textFonts';

type Tray = ReturnType<typeof useMediaTray>;
const fmtDur = (s?: number) => (s ? `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, '0')}` : '');

export function MediaTray({ tray, allow = 'all', maxVideoSec, tone = 'glow', onError, size = 84, camera = true, editable = true, allowedFilters, magic, onSwap }: {
  tray: Tray; allow?: PickOpts['allow']; maxVideoSec?: number; tone?: 'glow' | 'hush'; onError?: (msg: string) => void; size?: number; camera?: boolean; editable?: boolean; allowedFilters?: string[] | null;
  /** Magic Edit (features.magicEdit, OFF) under the photos: where the result goes */ magic?: Use; onSwap?: (was: string, now: string) => void;
}) {
  const [editId, setEditId] = useState<string | null>(null);
  const k = tone === 'hush' ? { brand: CC.teal, soft: CC.tealSoft, ink: CC.ink, muted: CC.inkSoft, line: CC.line, surface: CC.surface, bad: '#D93B4C' }
    : { brand: C.violet, soft: C.violetSoft, ink: C.ink, muted: C.inkSoft, line: C.line, surface: C.surface, bad: C.danger };
  const [menu, setMenu] = useState(false);
  // CALLS_15DEC #24 (features.trayDrag, OFF): hold a photo, then drag it to a new place; the first one is the cover. The arrows stay.
  const dragOn = useFeature('trayDrag') && !tray.locked; const [drag, setDrag] = useState<{ id: string; dx: number } | null>(null); const held = useRef<string | null>(null);
  const pans = (id: string, i: number) => PanResponder.create({
    onStartShouldSetPanResponder: () => false,
    onMoveShouldSetPanResponder: () => held.current === id,
    onPanResponderTerminationRequest: () => false,
    onPanResponderMove: (_e, g) => setDrag({ id, dx: g.dx }),
    onPanResponderRelease: (_e, g) => { const to = slotAfterDrag(i, g.dx, size + 10, tray.items.length); for (let n = i; n !== to; n += to > i ? 1 : -1) tray.move(id, to > i ? 1 : -1); held.current = null; setDrag(null); },
    onPanResponderTerminate: () => { held.current = null; setDrag(null); },
  });
  const run = async (src: 'gallery' | 'camera', only?: 'images' | 'videos', replaceId?: string) => {
    setMenu(false);
    if (tray.isLocked()) return;
    try {
      const left = replaceId ? 1 : tray.max - tray.items.length; if (left <= 0) return onError?.(`Up to ${tray.max} items`);
      const got = await pickMany(src, { allow: only ?? allow, max: left, maxVideoSec });
      if (!got.length) return;
      if (!(replaceId ? tray.replace(replaceId, got[0]) : tray.add(got))) onError?.('Your media is being posted, so it was not changed');
    } catch (e: any) { onError?.(e?.message ?? 'Could not open the picker'); }
  };
  const opt = (icon: IconName, label: string, onPress: () => void) => (
    <Pressable key={label} onPress={onPress} accessibilityRole="button" accessibilityLabel={label} style={[st.opt, { borderColor: k.line, backgroundColor: k.surface }]}>
      <Icon name={icon} size={18} color={k.brand} /><Text style={[st.optT, { flexShrink: 1, color: k.ink }]}>{label}</Text>
    </Pressable>);
  return (
    <View>
      <ScrollView horizontal scrollEnabled={!drag} showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 10, paddingVertical: vsp(4) }}>
        {tray.items.map((it, i) => (
          <View key={it.id} style={[{ width: size }, dragOn && drag?.id === it.id ? { transform: [{ translateX: drag.dx }], zIndex: 2, opacity: 0.9 } : null]} {...(dragOn ? pans(it.id, i).panHandlers : null)}>
            {dragOn && i === 0 && tray.items.length > 1 ? <Text style={[st.mini, { color: k.brand, fontWeight: '800', marginBottom: 2 }]}>{$t('app.components.MediaTray.cover', 'Cover')}</Text> : null}
            <Pressable {...(it.status === 'failed' ? HOLDS : null)} {...(dragOn ? { onLongPress: () => { held.current = it.id; setDrag({ id: it.id, dx: 0 }); }, delayLongPress: 250, onPressOut: () => { if (held.current === it.id && !drag?.dx) { held.current = null; setDrag(null); } } } : null)} disabled={tray.locked} onPress={() => (editable ? setEditId(it.id) : run('gallery', undefined, it.id))} accessibilityRole="button" accessibilityLabel={editable ? `Edit item ${i + 1}: size, crop, filter` : `Replace item ${i + 1}`} style={[st.thumb, { width: size, height: size, borderColor: it.status === 'failed' ? k.bad : k.line }]}>
              {it.file.kind === 'image' ? <EditedMedia uri={it.file.uri} edit={toApiEdit(it.edit, it.file.width, it.file.height) ?? { rotate: 0, flip: false, srcAr: rotatedAr(it.file.width, it.file.height) }} width={size - 3} height={size - 3} />
                : <View style={[StyleSheet.absoluteFill, { backgroundColor: '#101828', alignItems: 'center', justifyContent: 'center' }]}><Icon name="play" size={22} color="#fff" /></View>}
              {!isNoEdit(it.edit) ? <View style={[st.edited, { backgroundColor: k.brand }]}><Icon name="wand" size={11} color="#fff" /></View> : null}
              <Mo motionKey="glow.r72_create_make_multi_select_number_pop" trigger={tray.items.length} style={[st.badge, { backgroundColor: k.brand }]}><Text style={st.badgeT}>{i + 1}</Text></Mo>
              {it.file.kind === 'video' && it.file.durationSec ? <Text style={st.dur}>{fmtDur(it.file.durationSec)}</Text> : null}
              {it.status === 'uploading' ? <View style={st.progWrap}><View style={[st.prog, { width: `${Math.round(it.progress * 100)}%`, backgroundColor: k.brand }]} /></View> : null}
              {it.status === 'done' ? <View style={[st.ok, { backgroundColor: C.money }]}><Icon name="check" size={12} color="#fff" stroke={2.6} /></View> : null}
              {it.status === 'failed' ? <Pressable disabled={tray.locked} onPress={() => tray.retry(it.id).catch(() => {})} accessibilityRole="button" accessibilityLabel={`Retry upload ${i + 1}`} style={st.failed}>
                <Icon name="undo" size={18} color="#fff" /><Text style={st.failedT}>{$t("app.components.MediaTray.retry", "Retry")}</Text></Pressable> : null}
            </Pressable>
            <View style={st.row}>
              <Pressable onPress={() => tray.move(it.id, -1)} disabled={tray.locked || i === 0} accessibilityRole="button" accessibilityLabel={`Move item ${i + 1} earlier`} hitSlop={6} style={st.arrow}><Text style={[st.mini, { color: i === 0 ? k.line : k.muted }]}>‹</Text></Pressable>
              <Pressable onPress={() => tray.remove(it.id)} disabled={tray.locked || it.status === 'uploading'} accessibilityRole="button" accessibilityLabel={`Remove item ${i + 1}`} hitSlop={6} style={st.arrow}><Icon name="close" size={14} color={k.muted} /></Pressable>
              <Pressable onPress={() => tray.move(it.id, 1)} disabled={tray.locked || i === tray.items.length - 1} accessibilityRole="button" accessibilityLabel={`Move item ${i + 1} later`} hitSlop={6} style={st.arrow}><Text style={[st.mini, { color: i === tray.items.length - 1 ? k.line : k.muted }]}>›</Text></Pressable>
            </View>
          </View>))}
        {!tray.full ? (
          <Pressable disabled={tray.locked} onPress={() => (camera ? setMenu(m => !m) : run('gallery'))} accessibilityRole="button" accessibilityLabel={$t("app.components.MediaTray.add_photos_or_videos", "Add photos or videos")} style={[st.add, { width: size, height: size, borderColor: k.brand, backgroundColor: k.soft }]}>
            <Icon name="plus" size={24} color={k.brand} stroke={2.4} />
            <Text style={[st.addT, { color: k.brand }]}>{tray.items.length ? `${tray.items.length}/${tray.max}` : 'Add'}</Text>
          </Pressable>) : null}
      </ScrollView>
      {menu && !tray.locked ? (
        <View style={st.menu}>
          {opt('image', 'Gallery', () => run('gallery'))}
          {allow !== 'videos' ? opt('camera', 'Photo', () => run('camera', 'images')) : null}
          {allow !== 'images' ? opt('film', 'Record', () => run('camera', 'videos')) : null}
        </View>) : null}
      {editable ? <MediaEditor visible={!!editId && !tray.locked} items={tray.items} startId={editId ?? undefined} onClose={() => setEditId(null)} tone={tone} allowedFilters={allowedFilters}
        onSave={tray.setEdit} onSaveAll={tray.editAll} onReplace={id => run('gallery', undefined, id)} onBaked={async (id, f) => { let size = 0; try { const F: any = await import('expo-file-system/legacy'); size = (await F.getInfoAsync(f.uri))?.size ?? 0; } catch {} if (!tray.replace(id, { uri: f.uri, name: `look-${Date.now()}.jpg`, mime: 'image/jpeg', size, kind: 'image', width: f.w, height: f.h })) onError?.('Your media is being posted, so it was not changed'); }} onRemove={tray.remove} key={editId ?? 'none'} /> : null}
      {magic && tray.items.length ? <MagicEdit tray={tray} use={magic} onError={m => onError?.(m)} onSwap={onSwap} /> : null}
      {tray.items.some(x => x.status === 'failed') ? <Text style={[st.hint, { color: k.bad }]}>{$t("app.components.MediaTray.some_uploads_failed_tap_retry_on_the_ite", "Some uploads failed — tap Retry on the item, or remove it.")}</Text>
        : tray.items.length ? <Text style={[st.hint, { color: k.muted }]}>{editable ? 'Tap to edit size, crop & filter' : 'Tap to replace'}{tray.items.length > 1 ? ' · ‹ › to reorder' : ''}</Text> : null}
    </View>
  );
}

const st = liveSheet(() => StyleSheet.create({
  thumb: { borderRadius: 16, overflow: 'hidden', borderWidth: 1.5, backgroundColor: '#E8EAF1' },
  badge: { position: 'absolute', top: 6, left: 6, minWidth: 20, height: 20, borderRadius: 10, alignItems: 'center', justifyContent: 'center', paddingHorizontal: vsp(5) },
  badgeT: { color: '#fff', fontSize: vfs(11), fontWeight: '700' },
  dur: { position: 'absolute', right: 6, bottom: 6, color: '#fff', fontSize: vfs(11), fontWeight: '700', backgroundColor: 'rgba(0,0,0,.55)', paddingHorizontal: vsp(5), borderRadius: 6, overflow: 'hidden' },
  progWrap: { position: 'absolute', left: 6, right: 6, bottom: 6, height: 5, borderRadius: 3, backgroundColor: 'rgba(255,255,255,.6)', overflow: 'hidden' },
  prog: { height: 5, borderRadius: 3 },
  edited: { position: 'absolute', bottom: 6, left: 6, width: 18, height: 18, borderRadius: 9, alignItems: 'center', justifyContent: 'center' },
  ok: { position: 'absolute', top: 6, right: 6, width: 20, height: 20, borderRadius: 10, alignItems: 'center', justifyContent: 'center' },
  failed: { position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, backgroundColor: 'rgba(217,59,76,.72)', alignItems: 'center', justifyContent: 'center', gap: 2 },
  failedT: { color: '#fff', fontWeight: '700', fontSize: vfs(12) },
  row: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginTop: 4, paddingHorizontal: vsp(6) },
  arrow: { minWidth: 32, minHeight: 32, alignItems: 'center', justifyContent: 'center' },
  mini: { fontSize: vfs(18), fontWeight: '700', lineHeight: 18 },
  add: { borderRadius: 16, borderWidth: 1.5, borderStyle: 'dashed', alignItems: 'center', justifyContent: 'center', gap: 2 },
  addT: { fontSize: vfs(12), fontWeight: '700' },
  menu: { flexDirection: 'row', gap: 8, marginTop: 10 },
  opt: { flex: 1, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 6, minHeight: 44, borderRadius: 14, borderWidth: 1 },
  optT: { fontWeight: '700', fontSize: vfs(14) },
  hint: { fontSize: vfs(12), marginTop: 6, fontWeight: '500' },
}));
