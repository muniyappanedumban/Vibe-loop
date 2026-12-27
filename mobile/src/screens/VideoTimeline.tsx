import { vfs } from '../theme/tokens';
import { Ev } from '../lib/motionEvent';
import { DuckPicker } from '../components/PostR72';
// R49 multi-layer timeline (owner pictures): 10 tracks on one time axis; tap an element to move, resize, hide, lock, duplicate,
// delete or restore it; undo/redo; typed commands (rules, no AI); SRT/VTT export. OFF unless features.videoTimeline is exactly true.
// Hush: private — only your own media, nothing is published from here. Rendering uses the existing server worker (not here).
import { EmptyArt } from '../components/EmptyArt';
import { t as $t } from '../lib/config';
import React, { useState } from 'react';
import { View, Text, Pressable, ScrollView, Share } from 'react-native';
import { Screen, Header, Btn, Field, Chip } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { C, T, S } from '../theme/tokens';
import { useSkyline } from '../theme/skylineHooks';   // R190 Skyline tokens
import { Fx, useMotion } from '../lib/motion';
import { useConfig } from '../lib/config';
import { rowsFor, withSound, TRACK_NAMES, hNew, add, move, resize, setHidden, setLocked, duplicate, remove, restore, undo, redo, onTrack, setCut, type Hist, type Track, type El } from '../lib/timeline';
import { parse, apply } from '../lib/editCommands';
import { uploadMedia } from '../lib/uploads';
import { toSrt, toVtt } from '../lib/subtitles';
import { TimelineSync, type Ask } from '../components/TimelineSync';

const SEC = 24;   // pixels per second on the axis
const COL: Record<Track, string> = { video: '#5B6B82', voice: '#2A9D8F', captions: '#E07A2F', translation: '#9D7CD8', motion: '#4A78D0', broll: '#7E5BC2', music: '#3E9A6E', sfx: '#C2577A', animation: '#9A7D62', overlay: '#6F7F95' };
export function VideoTimeline({ route, navigation }: any) {
  const moEnter = useMotion('both.r132_screen_video_editor_enter');   // R132 (OFF until the admin)
  const sky = useSkyline(route?.params?.mode === 'hush' ? 'hush' : 'glow');   // R190 Skyline (OFF = today's look): the track lanes and the selection
  const on = useConfig(x => x.cfg.features.videoTimeline === true); const mode: 'hush' | 'glow' = route?.params?.mode === 'hush' ? 'hush' : 'glow';
  const [h, setH] = useState<Hist>(() => hNew(Number(route?.params?.duration) || 20, route?.params?.els ?? []));
  const [sel, setSel] = useState<string | null>(null); const [cmd, setCmd] = useState(''); const [said, setSaid] = useState(''); const [out, setOut] = useState<string | null>(null);
  const id = mode === 'glow' && route?.params?.id ? String(route.params.id) : null; const [ask, setAsk] = useState<Ask | null>(null); const [opened, setOpened] = useState(!id); const onOpen = React.useCallback(() => setOpened(true), []);   // a posted Glow Drop of your own; a Hush clip never has one
  const now = React.useRef(h); now.current = h; const [adding, setAdding] = useState<string | null>(null); const [bad, setBad] = useState('');
  if (!on) return <Screen><Header title={$t("app.screens.VideoTimeline.timeline", "Timeline")} /><OffNote text={$t("app.screens.VideoTimeline.the_timeline_editor_is_turned_off_by_vib", "The timeline editor is turned off by LoopVib.")} of={['videoTimeline']} /></Screen>;
  const e = h.now.els.find(x => x.id === sel) ?? null; const W = h.now.duration * SEC;
  const addOn = (t: Track) => { const n = add(h, { track: t, start: 0, end: Math.min(3, h.now.duration), label: t === 'video' ? $t("app.screens.VideoTimeline.part", "Part") : TRACK_NAMES[t] }); setH(n); setSel(n.now.els[n.now.els.length - 1].id); };
  const pickSound = async (el: string) => {
    if (adding) return; setBad('');
    try {
      const DocumentPicker = require('expo-document-picker'); const r = await DocumentPicker.getDocumentAsync({ type: 'audio/*', copyToCacheDirectory: true, multiple: false }); const a = r.canceled ? null : r.assets[0]; if (!a) return;
      setAdding(el); const f = await uploadMedia(a.uri, a.mimeType ?? 'audio/mp4', a.name);
      if (f.kind !== 'audio') throw new Error($t("app.screens.VideoTimeline.not_a_sound", "That file isn't a sound"));
      setH(withSound(now.current, el, { url: f.url, name: String(a.name ?? '').replace(/\.\w+$/, '').slice(0, 60), durationSec: f.durationSec }));
    } catch (x: any) { setBad(x?.message ?? $t("app.screens.VideoTimeline.sound_failed", "The sound couldn't be added. Try again.")); } finally { setAdding(null); }
  };
  const cues = () => onTrack(h.now, 'captions').filter(x => !x.hidden).map(x => ({ start: x.start, end: x.end, text: String(x.data?.text ?? x.label) }));
  return <Screen><View testID="video-timeline">
    <Fx on={moEnter} kind="rise"><Header title={$t("app.screens.VideoTimeline.timeline", "Timeline")} sub={`${Math.round(h.now.duration)} s · ${mode === 'hush' ? 'Hush: private, your own media only' : 'Glow'} · tap an item to edit`} /></Fx>
    {opened ? <>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.sm }}><Btn small kind="ghost" title={$t("app.screens.VideoTimeline.undo", "Undo")} disabled={!h.past.length} onPress={() => setH(undo(h))} /><Btn small kind="ghost" title={$t("app.screens.VideoTimeline.redo", "Redo")} disabled={!h.future.length} onPress={() => setH(redo(h))} /></View>
    <ScrollView horizontal testID="video-timeline-board" style={{ marginBottom: S.md }}><View>
      <View style={{ flexDirection: 'row', marginLeft: 92 }}>{Array.from({ length: Math.ceil(h.now.duration / 5) + 1 }, (_, i) => <Text key={i} style={{ width: 5 * SEC, fontSize: vfs(10), color: C.inkSoft }}>{i * 5}s</Text>)}</View>
      {rowsFor(h.now).map(t => <View key={t} style={{ flexDirection: 'row', alignItems: 'center', height: 36 }}>
        <Pressable hitSlop={{ top: 2, bottom: 2 }} onPress={() => addOn(t)} accessibilityRole="button" accessibilityLabel={`Add to ${TRACK_NAMES[t]}`} style={{ width: 88, height: 36, justifyContent: 'center', marginRight: S.xs }}><Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={{ fontSize: vfs(12), fontWeight: '700', color: C.ink }}>{TRACK_NAMES[t]} ＋</Text></Pressable>
        <View style={{ width: W, height: 30, backgroundColor: sky ? sky.c.surface2 : C.surface, borderRadius: sky ? sky.radius.chip : 6 }}>
          {onTrack(h.now, t).map(x => <Pressable hitSlop={{ top: 4, bottom: 4, left: 12, right: 12 }} key={x.id} accessibilityRole="button" accessibilityLabel={`${TRACK_NAMES[t]} ${x.label}, ${x.start} to ${x.end} seconds${x.locked ? ', locked' : ''}${x.hidden ? ', hidden' : ''}${x.data?.cut ? ', cut out' : ''}`} onPress={() => setSel(x.id)}
            style={{ position: 'absolute', left: x.start * SEC, width: Math.max(8, (x.end - x.start) * SEC), top: 2, bottom: 2, borderRadius: 6, backgroundColor: x.data?.cut ? C.inkSoft : COL[t], opacity: x.hidden ? 0.35 : 1, borderWidth: sel === x.id ? 2 : 0, borderColor: sky ? sky.c.accent : C.ink, justifyContent: 'center', paddingHorizontal: S.xs }}>
            <Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={{ color: '#fff', fontSize: vfs(11), fontWeight: '700' }}>{x.locked ? 'Locked · ' : ''}{x.data?.cut ? $t("app.screens.VideoTimeline.cut_out", "Cut out") : x.label}</Text></Pressable>)}
        </View></View>)}
    </View></ScrollView>
    {e ? <View style={{ gap: S.sm, marginBottom: S.md }}>
      <Ev key={e.id} motionKey="glow.r132_studio_editor_trim" kind="pop" trigger={e.end - e.start}><Text style={T.h3}>{TRACK_NAMES[e.track]} · {e.label} · {e.start}s–{e.end}s</Text></Ev>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs }}>
        <Chip label="1s earlier" onPress={() => setH(move(h, e.id, -1))} /><Chip label="1s later" onPress={() => setH(move(h, e.id, 1))} />
        <Chip label={$t("app.screens.VideoTimeline.shorter", "Shorter")} onPress={() => setH(resize(h, e.id, 'end', e.end - 1))} /><Chip label={$t("app.screens.VideoTimeline.longer", "Longer")} onPress={() => setH(resize(h, e.id, 'end', e.end + 1))} />
        <Chip label={e.hidden ? 'Show' : 'Hide'} active={!!e.hidden} onPress={() => setH(setHidden(h, e.id, !e.hidden))} />
        <Chip label={e.locked ? 'Unlock' : 'Lock'} active={!!e.locked} onPress={() => setH(setLocked(h, e.id, !e.locked))} />
        {e.track === 'video' ? <Chip label={e.data?.cut ? $t("app.screens.VideoTimeline.keep_this_part", "Keep this part") : $t("app.screens.VideoTimeline.cut_this_part", "Cut this part")} active={!!e.data?.cut} onPress={() => setH(setCut(h, e.id, !e.data?.cut))} /> : null}
        <Chip label={$t("app.screens.VideoTimeline.duplicate", "Duplicate")} onPress={() => setH(duplicate(h, e.id))} />
        {e.deleted ? <Chip label={$t("app.screens.VideoTimeline.restore", "Restore")} onPress={() => setH(restore(h, e.id))} /> : <Chip label={$t("app.screens.VideoTimeline.delete", "Delete")} onPress={() => { setH(remove(h, e.id)); }} />}
      </View>
      {id && (e.track === 'music' || e.track === 'sfx') && !e.locked ? <View style={{ gap: S.xs }}>
        <Btn small title={adding ? $t("app.screens.VideoTimeline.adding_sound", "Adding the sound…") : e.data?.src ? $t("app.screens.VideoTimeline.other_sound", "Choose another sound") : $t("app.screens.VideoTimeline.choose_sound", "Choose a sound")} icon="music" disabled={!!adding} onPress={() => pickSound(e.id)} style={{ alignSelf: 'flex-start' }} />
        <Text style={T.small}>{bad || (e.data?.src ? $t("app.screens.VideoTimeline.sound_rights", "Use only sound you made or are allowed to use.") : $t("app.screens.VideoTimeline.no_sound_yet", "Nothing is heard until you choose a sound from this phone."))}</Text></View> : null}
      {e.track === 'captions' ? <Ev key={e.id} motionKey="glow.r132_studio_caption_add" kind="rise"><Field value={String(e.data?.text ?? '')} onChangeText={v => setH({ ...h, now: { ...h.now, els: h.now.els.map(x => (x.id === e.id && !x.locked ? { ...x, data: { ...x.data, text: v }, label: v || x.label } : x)) } })} placeholder={$t("app.screens.VideoTimeline.caption_text_any_language", "Caption text (any language)")} maxLength={120} /></Ev> : null}
    </View> : null}
    {id ? <DuckPicker postId={id} /> : null}
    <Field value={cmd} onChangeText={setCmd} placeholder={$t("app.screens.VideoTimeline.type_an_edit_bigger_captions_make_a_30_s", "Type an edit: bigger captions · make a 30 second version · remove music · add title: …")} maxLength={120} />
    <Btn title={$t("app.screens.VideoTimeline.apply", "Apply")} disabled={!cmd.trim()} onPress={() => { const c = parse(cmd); if (id && c.kind === 'pauses') { setAsk({ kind: 'silence', n: Date.now() }); setSaid(''); setCmd(''); return; } const r = apply(h, c); setH(r.h); setSaid(r.said); setCmd(''); }} />
    {said ? <Text style={[T.small, { marginTop: S.xs }]}>{said}</Text> : null}
    </> : null}
    {id ? <TimelineSync id={id} h={h} setH={setH} ask={ask} onOpen={onOpen} onTeaser={url => navigation?.navigate('NewPost', { fromTeaser: { url } })} /> : mode === 'glow' ? <Text style={[T.small, { marginTop: S.md }]}>{$t("app.screens.VideoTimeline.try_out", "This page is for trying out and isn't kept. To put cuts, captions and music on your video, post it, then open Edit post, Timeline.")}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}><Btn small kind="ghost" title={$t("app.screens.VideoTimeline.subtitles_srt", "Subtitles (SRT)")} onPress={() => setOut(toSrt(cues()))} /><Btn small kind="ghost" title={$t("app.screens.VideoTimeline.subtitles_vtt", "Subtitles (VTT)")} onPress={() => setOut(toVtt(cues()))} /></View>
    {out != null ? <Ev motionKey="both.r132_screen_filters_captions_enter" kind="rise" style={{ marginTop: S.sm }}>{!out ? <EmptyArt k="both.r132_screen_filters_captions_empty_art" icon="film" /> : null}<Text selectable style={[T.small, { fontFamily: 'monospace' }]}>{out || 'No captions yet.'}</Text>{out ? <Btn small kind="ghost" title={$t("app.screens.VideoTimeline.share_subtitle_file_text", "Share subtitle file text")} onPress={() => Share.share({ message: out }).catch(() => {})} /> : null}</Ev> : null}
  </View></Screen>;
}
export type { El };
