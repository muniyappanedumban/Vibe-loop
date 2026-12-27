// Creator Studio: name bars, arrows and the progress bar, how captions come, following a face or thing, and the film's cover, pictures a second, sound and
// file kind (features.studioProjects and its parts, OFF). All of it is saved in the project; the server makes it (backend/app/studio_render.py).
import { vsp } from '../theme/tokens';
import React, { useState } from 'react';
import { Image, Pressable, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Choices, Field, ToggleRow } from './UI';
import { LevelBar } from './LevelBar';
import { mediaUri } from './AudioPlayer';
import { StudioPlayer } from './StudioPlayer';
import { t as $t, useConfig, LANG_NAMES } from '../lib/config';
import { pickMany } from '../lib/media';
import { uploadMedia } from '../lib/uploads';
import * as E from '../lib/studioEdit';
import { useParts } from './StudioSmart';
import { unsafeParts } from '../lib/studioSafe';
import { switchAngle, type Pair } from '../lib/studioAngles';
import { call } from '../lib/api';

const K = 'app.components.StudioExtras.'; const w = (k: string, en: string) => $t(K + k, en);
const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: 8 } as const, gap = { marginBottom: S.md } as const;
export const COLOURS = ['#FFFFFF', '#FFD500', '#FF8A3D', '#7FD4FF', '#FF9AC1'];
const BARS = ['#1F3FBF', '#101828', '#B0307A', '#FFD500', '#FFFFFF'];
type Edit = (f: (x: E.Project) => E.Project, tag?: string) => void;
export const isBar = (i: E.Item) => i.layer?.kind === 'name' || i.layer?.kind === 'point';

export function Colours({ value, all = COLOURS, label, onChange }: { value: string; all?: string[]; label: string; onChange: (v: string) => void }) {
  return <View accessibilityRole="radiogroup" accessibilityLabel={label} style={[wrap, { marginTop: 6 }]}>{all.map(x => <Pressable key={x} accessibilityRole="radio" accessibilityState={{ checked: value === x }} accessibilityLabel={`${label} ${x}`} onPress={() => onChange(x)} style={{ width: 44, height: 44, borderRadius: 22, backgroundColor: x, borderWidth: value === x ? 4 : 1, borderColor: value === x ? C.violet : C.line }} />)}</View>;
}

export function StudioBars({ p, t, all, edit, open }: { p: E.Project; t: number; all: number; edit: Edit; /** switched off: what is on the film can still be changed or taken out */ open: boolean }) {
  const [name, setName] = useState(''); const [line, setLine] = useState(''); const xs = E.items(p, 'overlay').filter(isBar); const end = t >= all - 0.2; if (!open && !xs.length && !p.progress) return null;
  const put = (layer: any) => edit(q => E.addItem(q, 'overlay', { at: t, until: Math.min(all, t + 4), layer })), set = (x: E.Item, v: any, tag?: string) => edit(q => E.setItem(q, 'overlay', x.id, { layer: { ...x.layer, ...v } }), tag && tag + x.id);
  return <Card style={gap}><Text style={[T.h3, { marginBottom: 6 }]}>{w('bars', 'Name bar, arrow and progress')}</Text>
    {open ? <><Field label={w('name', 'Name')} value={name} onChangeText={setName} maxLength={60} /><Field label={w('line', 'Small line under it (optional)')} value={line} onChangeText={setLine} maxLength={80} />
      <View style={wrap}><Btn small icon="user" title={w('put_name', 'Put the name on')} disabled={!name.trim() || end} onPress={() => { put({ kind: 'name', value: name.trim(), line: line.trim(), x: 0.5, y: 0.72, side: 'left', color: BARS[0], scale: 1 }); setName(''); setLine(''); }} />
        <Btn small kind="ghost" icon="plus" title={w('put_arrow', 'Put an arrow on')} disabled={end} onPress={() => put({ kind: 'point', value: '', x: 0.5, y: 0.45, from: 'bottom', color: '#FFD500', scale: 1 })} /></View></> : null}
    {xs.map(x => <View key={x.id} style={{ borderTopWidth: 1, borderTopColor: C.line, marginTop: 12, paddingTop: vsp(8) }}><Text style={T.body}>{x.layer.kind === 'name' ? x.layer.value : w('arrow', 'Arrow')}  <Text style={T.small}>{E.clock(x.at)}</Text></Text>
      {x.layer.kind === 'point' ? <><Field label={w('word', 'Word at the arrow (optional)')} value={x.layer.value ?? ''} maxLength={60} onChangeText={v => set(x, { value: v }, 'v')} />
        <Choices options={[{ key: 'bottom', label: w('up', 'Points up') }, { key: 'top', label: w('down', 'Points down') }, { key: 'left', label: w('right', 'Points right') }, { key: 'right', label: w('left', 'Points left') }]} value={x.layer.from ?? 'bottom'} onChange={v => set(x, { from: v })} />
        <LevelBar label={w('across', 'Left to right')} value={Math.round((x.layer.x ?? 0.5) * 100)} onChange={v => set(x, { x: v / 100 }, 'x')} /></>
        : <View style={{ marginTop: 8 }}><Choices options={[{ key: 'left', label: w('from_left', 'On the left') }, { key: 'right', label: w('from_right', 'On the right') }]} value={x.layer.side ?? 'left'} onChange={v => set(x, { side: v })} /></View>}
      <LevelBar label={w('height', 'Top to bottom')} value={Math.round((x.layer.y ?? 0.5) * 100)} onChange={v => set(x, { y: v / 100 }, 'y')} /><LevelBar label={w('size', 'Size')} min={20} value={Math.round((x.layer.scale ?? 1) * 50)} onChange={v => set(x, { scale: v / 50 }, 's')} />
      <Colours label={w('colour', 'Colour')} all={BARS} value={x.layer.color} onChange={v => set(x, { color: v })} />
      <View style={[wrap, { marginTop: 8 }]}><Btn small kind="ghost" title={w('start', 'Start here')} onPress={() => edit(q => E.setItem(q, 'overlay', x.id, { at: t }))} /><Btn small kind="ghost" title={w('end', 'End here')} onPress={() => edit(q => E.setItem(q, 'overlay', x.id, { until: t }))} /><Btn small kind="ghost" icon="trash" title={w('out', 'Take out')} onPress={() => edit(q => E.dropItem(q, 'overlay', x.id))} /></View></View>)}
    {open || p.progress ? <View style={{ borderTopWidth: 1, borderTopColor: C.line, marginTop: 12, paddingTop: vsp(4) }}><ToggleRow label={w('progress', 'A bar that shows how far the film is')} value={!!p.progress} onChange={v => edit(q => ({ ...q, progress: v ? { colour: '#FFD500', place: 'bottom' } : null }))} />
      {p.progress ? <><Choices options={[{ key: 'top', label: w('top', 'Top') }, { key: 'bottom', label: w('bottom', 'Bottom') }]} value={p.progress.place} onChange={v => edit(q => ({ ...q, progress: { ...q.progress!, place: v as any } }))} /><Colours label={w('colour', 'Colour')} value={p.progress.colour} onChange={v => edit(q => ({ ...q, progress: { ...q.progress!, colour: v } }))} /></> : null}</View> : null}</Card>;
}

export function StudioMoves({ p, edit, open }: { p: E.Project; edit: Edit; open: boolean }) {
  const now = p.captions.move ?? 'none'; if (!open && now === 'none') return null;
  return <><Text style={[T.h3, { marginTop: 14, marginBottom: 6 }]}>{w('moves', 'How the words come')}</Text><Choices<E.Move> options={[{ key: 'none', label: w('m_none', 'At once') }, { key: 'pop', label: w('m_pop', 'Jump in') }, { key: 'rise', label: w('m_rise', 'Rise') }, { key: 'type', label: w('m_type', 'Word after word') }, { key: 'word', label: w('m_word', 'One word at a time') }]} value={now} onChange={v => edit(q => ({ ...q, captions: { ...q.captions, move: v } }))} /></>;
}

export function StudioFollow({ c, open, tapping, onTapping, set }: { c: E.Clip; open: boolean; tapping: boolean; onTapping: (v: boolean) => void; set: (v: Partial<E.Clip>) => void }) {
  if (c.kind !== 'video' || (!open && !c.follow)) return null; const can = E.canFollow(c);
  return <View style={{ borderTopWidth: 1, borderTopColor: C.line, marginTop: 14, paddingTop: vsp(10) }}><Text style={[T.h3, { marginBottom: 6 }]}>{w('follow', 'Follow a face or thing')}</Text>
    <Text style={T.small}>{!can ? w('follow_not', 'This works on clips of up to 5 minutes that are not turned on their side.') : tapping ? w('follow_tap', 'Now tap the face or thing on the picture above.') : c.follow ? w('follow_on', 'The film stays with what you tapped. You see it in “See it whole” on the next page.') : w('follow_sub', 'Tap it once, and the picture stays with it when it moves. Nobody is recognised.')}</Text>
    {can ? <View style={[wrap, { marginTop: 8 }]}>{open ? <Btn small kind="ghost" icon="eye" title={tapping ? w('no', 'Not now') : c.follow ? w('follow_again', 'Tap another one') : w('follow_go', 'Choose what to follow')} onPress={() => onTapping(!tapping)} /> : null}{c.follow ? <Btn small kind="ghost" icon="trash" title={w('follow_off', 'Don’t follow')} onPress={() => { onTapping(false); set({ follow: null }); }} /> : null}</View> : null}</View>;
}

export type CutSound = 'pop' | 'whoosh' | 'ding';
export type Finish = { fps: number; sound: number; format: string; cutSound?: CutSound | null; endCard?: { name: string; line: string } | null; shapes?: E.Shape[]; langs?: string[] };
/** The finishing parts of the render body (studio_finish, each its own switch); sent only when chosen. */
export const finishParts = (v: Finish) => ({ ...(v.cutSound ? { cutSound: v.cutSound } : {}), ...(v.endCard ? { endCard: v.endCard } : {}), ...(v.shapes?.length ? { shapes: v.shapes } : {}), ...(v.langs?.length ? { langs: v.langs.slice(0, LANGS_MOST) } : {}) });
export const FINISH: Finish = { fps: 30, sound: 192, format: 'mp4' };
/** Cover, pictures a second, sound and file kind, on the page where the film is made. */
export function StudioFinish({ p, edit, lim, v, onChange, show, onBusy }: { p: E.Project; edit: Edit; lim: { formats?: string[]; fps?: number[]; sounds?: number[] }; v: Finish; onChange: (v: Finish) => void; show: (m: string, k?: any) => void; onBusy: (b: boolean) => void }) {
  const all = E.total(p.clips), at = Math.min(p.cover?.at ?? 0, Math.max(0, all - 0.1)), how = p.cover?.url ? 'photo' : p.cover ? 'moment' : 'none'; const [up, setUp] = useState(false); const cover = (c: E.Project['cover'], tag?: string) => edit(q => ({ ...q, cover: c }), tag);
  const photo = async () => { if (up) return; const [x] = await pickMany('gallery', { allow: 'images', max: 1 } as any); if (!x) return; setUp(true); onBusy(true); try { const u = await uploadMedia(x.uri, x.mime, x.name); if (u.kind !== 'image') throw new Error(w('not_photo', 'Choose a photo')); cover({ url: u.url }); } finally { setUp(false); onBusy(false); } };
  return <Card style={gap}><Text style={[T.h3, { marginBottom: 6 }]}>{w('cover', 'Cover picture')}</Text><Choices options={[{ key: 'none', label: w('c_none', 'By itself') }, { key: 'moment', label: w('c_moment', 'A moment of the film') }, { key: 'photo', label: w('c_photo', 'My photo') }]} value={how} onChange={k => (k === 'none' ? cover(null) : k === 'moment' ? cover({ at: 0 }) : photo().catch(e => show(e?.message ?? w('failed', 'That didn’t work. Try again.'), 'err')))} />
    {how === 'moment' ? <View style={{ marginTop: 10 }}><StudioPlayer p={p} t={at} playing={false} height={240} onTime={() => {}} onEnd={() => {}} /><LevelBar label={w('c_at', 'Which moment')} value={Math.round(at / Math.max(0.1, all) * 100)} text={E.clock(at)} onChange={x => cover({ at: Math.round(x / 100 * all * 10) / 10 }, 'cover')} /></View> : null}
    {how === 'photo' ? <Image source={{ uri: mediaUri(p.cover!.url!) }} accessibilityLabel={w('cover', 'Cover picture')} resizeMode="cover" style={{ height: 240, aspectRatio: { '9:16': 9 / 16, '16:9': 16 / 9, '1:1': 1, '4:5': 4 / 5 }[p.shape], maxWidth: '100%', alignSelf: 'center', borderRadius: 16, marginTop: 10 }} /> : null}
    {how !== 'none' ? <Text style={[T.small, { marginTop: 8 }]}>{w('c_sub', 'It goes on your post when you post the film on Glow.')}</Text> : null}
    <Text style={[T.h3, { marginTop: 14, marginBottom: 6 }]}>{w('fps', 'Pictures a second')}</Text><Choices options={(lim.fps ?? [30]).map(x => ({ key: String(x), label: String(x) }))} value={String(v.fps)} onChange={x => onChange({ ...v, fps: Number(x) })} />
    <Text style={[T.h3, { marginTop: 14, marginBottom: 6 }]}>{w('sound', 'Sound')}</Text><Choices options={(lim.sounds ?? [192]).map((x, i, a) => ({ key: String(x), label: a.length < 3 ? String(x) : [w('s_small', 'Small file'), w('s_good', 'Good'), w('s_best', 'Best')][i] }))} value={String(v.sound)} onChange={x => onChange({ ...v, sound: Number(x) })} />
    <Text style={[T.h3, { marginTop: 14, marginBottom: 6 }]}>{w('kind', 'File kind')}</Text><Choices options={(lim.formats ?? ['mp4']).map(x => ({ key: x, label: x === 'webm' ? 'WebM' : x.toUpperCase() }))} value={v.format} onChange={x => onChange({ ...v, format: x })} />
    <Text style={[T.small, { marginTop: 8 }]}>{v.format === 'webm' ? w('k_webm', 'WebM is for websites. Some iPhones can’t play it.') : v.format === 'mov' ? w('k_mov', 'MOV is for other editing programs.') : w('k_mp4', 'MP4 plays everywhere.')}</Text>
    <FinishMore p={p} v={v} onChange={onChange} /></Card>;
}

export const LANGS_MOST = 6;
const SHAPES: { key: E.Shape; label: () => string }[] = [{ key: '9:16', label: () => w('tall', 'Tall 9:16') }, { key: '4:5', label: () => w('feed', 'Feed 4:5') }, { key: '1:1', label: () => w('square', 'Square 1:1') }, { key: '16:9', label: () => w('wide', 'Wide 16:9') }];
/** Finishing parts (owner 28 Dec; studio_finish, OFF): a sound on every cut, a closing card, the other shapes in one go. Each shows only with its switch. */
export function FinishMore({ p, v, onChange }: { p: E.Project; v: Finish; onChange: (v: Finish) => void }) {
  const f = useConfig(x => x.cfg.features as any); const part = useParts();      // each part: its own switch, and not hidden by the person or by staff (studioTools.project.parts)
  const cuts = f.studioCutSounds === true && part('cutSounds'), card = f.studioEndCard === true && part('endCard'), all = f.studioAllShapes === true && part('allShapes'), tongues = f.studioAllLangs === true && part('allLangs');
  if (!cuts && !card && !all && !tongues) return null;
  const sound = v.cutSound ?? 'none'; const chosen = v.shapes ?? []; const said = v.langs ?? [];
  return <>
    {cuts ? <><Text style={[T.h3, { marginTop: 14, marginBottom: 6 }]}>{w('cut_sound', 'Sound on every cut')}</Text><Choices<'none' | CutSound> options={[{ key: 'none', label: w('cs_none', 'None') }, { key: 'pop', label: w('cs_pop', 'Pop') }, { key: 'whoosh', label: w('cs_whoosh', 'Whoosh') }, { key: 'ding', label: w('cs_ding', 'Ding') }]} value={sound} onChange={k => onChange({ ...v, cutSound: k === 'none' ? null : k })} />
      <Text style={[T.small, { marginTop: 8 }]}>{p.clips.length < 2 ? w('cs_one', 'With one clip there is no cut to sound.') : w('cs_sub', 'A short sound of our own at each cut, made for this film.')}</Text></> : null}
    {card ? <><ToggleRow label={w('end_card', 'Closing card at the end')} value={!!v.endCard} onChange={on => onChange({ ...v, endCard: on ? { name: '', line: '' } : null })} />
      {v.endCard ? <><Field label={w('ec_name', 'Name on the card')} value={v.endCard.name} onChangeText={t => onChange({ ...v, endCard: { ...v.endCard!, name: t } })} maxLength={40} placeholder={w('ec_name_ph', 'Empty: your account name')} />
        <Field label={w('ec_line', 'One line of your own')} value={v.endCard.line} onChangeText={t => onChange({ ...v, endCard: { ...v.endCard!, line: t } })} maxLength={80} placeholder={w('ec_line_ph', 'Follow for more, or where to find you')} />
        <Text style={[T.small, { marginTop: 8 }]}>{w('ec_sub', 'Three seconds at the end, with the LoopVib mark. It is in the film, not on your project.')}</Text></> : null}</> : null}
    {all ? <><Text style={[T.h3, { marginTop: 14, marginBottom: 6 }]}>{w('all_shapes', 'Also make it in')}</Text>
      {SHAPES.filter(s => s.key !== p.shape).map(s => <ToggleRow key={s.key} label={s.label()} value={chosen.includes(s.key)} onChange={on => onChange({ ...v, shapes: on ? [...chosen, s.key] : chosen.filter(x => x !== s.key) })} />)}
      <Text style={[T.small, { marginTop: 8 }]}>{w('as_sub', 'One film for each shape, made one after the other. Each counts as a film of the day.')}</Text></> : null}
    {tongues ? <><Text style={[T.h3, { marginTop: 14, marginBottom: 6 }]}>{w('all_langs', 'Also make it in these languages')}</Text>
      {Object.entries(LANG_NAMES).map(([k, name]) => <ToggleRow key={k} label={name} value={said.includes(k)} onChange={on => onChange({ ...v, langs: on ? [...said, k].slice(0, LANGS_MOST) : said.filter(x => x !== k) })} />)}
      <Text style={[T.small, { marginTop: 8 }]}>{said.length >= LANGS_MOST ? w('al_full', 'Up to six languages in one go.') : w('al_sub', 'The captions are translated into each language. Where a voice for the language is here and Words to voice is on, they are read aloud too; else the voice stays as filmed. Each counts as a film of the day.')}</Text></> : null}
  </>;
}

/** Charts in videos (owner 21 Dec; features.studioCharts OFF): a bar chart card from the creator's own numbers, drawn by the server (studio_render.chart_pic). */
export const isChart = (i: E.Item) => i.layer?.kind === 'chart';
export function StudioChart({ p, t, all, edit, open }: { p: E.Project; t: number; all: number; edit: Edit; open: boolean }) {
  const [title, setTitle] = useState(''); const [rows, setRows] = useState('');
  const xs = E.items(p, 'overlay').filter(isChart); if (!open && !xs.length) return null;
  const bars = rows.split('\n').map(r => r.split(/[:=,]/)).filter(r => r.length >= 2 && r[0].trim() && isFinite(Number(r[1]))).slice(0, 8).map(r => ({ label: r[0].trim().slice(0, 24), value: Math.max(0, Number(r[1])) }));
  return <Card style={gap}><Text style={[T.h3, { marginBottom: 6 }]}>{w('chart', 'Chart')}</Text>
    {open ? <><Field label={w('chart_title', 'Title (optional)')} value={title} onChangeText={setTitle} maxLength={50} />
      <Field label={w('chart_rows', 'One bar a line, e.g. Mon: 12')} value={rows} onChangeText={setRows} multiline />
      <Btn small icon="plus" title={w('put_chart', 'Put the chart on')} disabled={!bars.length || t >= all - 0.2} onPress={() => { edit(q => E.addItem(q, 'overlay', { at: t, until: Math.min(all, t + 5), layer: { kind: 'chart', value: title.trim(), bars, color: BARS[0], y: 0.3, scale: 1 } })); setTitle(''); setRows(''); }} /></> : null}
    {xs.map(x => <View key={x.id} style={{ borderTopWidth: 1, borderTopColor: C.line, marginTop: 12, paddingTop: vsp(8) }}><Text style={T.body}>{x.layer.value || w('chart', 'Chart')} · {(x.layer.bars ?? []).length} {w('bars_n', 'bars')}  <Text style={T.small}>{E.clock(x.at)}</Text></Text>
      <LevelBar label={w('height', 'Top to bottom')} value={Math.round((x.layer.y ?? 0.3) * 100)} onChange={v => edit(q => E.setItem(q, 'overlay', x.id, { layer: { ...x.layer, y: v / 100 } }), 'cy' + x.id)} />
      <Colours label={w('colour', 'Colour')} all={BARS} value={x.layer.color} onChange={v => edit(q => E.setItem(q, 'overlay', x.id, { layer: { ...x.layer, color: v } }))} />
      <View style={[wrap, { marginTop: 8 }]}><Btn small kind="ghost" title={w('start', 'Start here')} onPress={() => edit(q => E.setItem(q, 'overlay', x.id, { at: t }))} /><Btn small kind="ghost" title={w('end', 'End here')} onPress={() => edit(q => E.setItem(q, 'overlay', x.id, { until: t }))} /><Btn small kind="ghost" icon="trash" title={w('out', 'Take out')} onPress={() => edit(q => E.dropItem(q, 'overlay', x.id))} /></View></View>)}
  </Card>;
}

export function StudioSafe({ p, edit, open }: { p: E.Project; edit: Edit; open: boolean }) {
  if (!open) return null; const xs = unsafeParts(p);
  return <Card style={gap}><Text style={[T.h3, { marginBottom: 6 }]}>{w('safe_h', 'Clear of the buttons')}</Text>
    {xs.length ? <>{xs.map(x => <View key={x.key} style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 6 }}><Text style={[T.body, { flex: 1 }]}>{x.kind === 'captions' ? w('safe_caps', 'Captions sit under the buttons at the bottom') : `${x.kind === 'overlay' ? w('safe_layer', 'Text on the picture') : w('safe_extra', 'Picture over the film')}${x.label ? ` “${x.label}”` : ''} ${E.clock(x.at)}`}</Text><Btn small kind="ghost" title={w('safe_fix', 'Move it')} onPress={() => edit(x.fix)} /></View>)}
      {xs.length > 1 ? <Btn small title={w('safe_all', 'Move all')} style={{ marginTop: 8 }} onPress={() => edit(q => xs.reduce((z, x) => x.fix(z), q))} /> : null}</>
      : <Text style={T.small}>{w('safe_ok', 'Nothing sits under the buttons.')}</Text>}</Card>;
}

/** Two-camera cut (owner 21 Dec, idea 3; features.studioAngles, OFF): line up two videos of the same moment by their sound, then switch angle at a tap. */
export function StudioAngles({ p, t, edit, open, show }: { p: E.Project; t: number; edit: Edit; open: boolean; show: (m: string, k?: any) => void }) {
  const vids = p.files.filter(f => f.kind === 'video'); const [b, setB] = useState<string | null>(null); const [pair, setPair] = useState<Pair | null>(null); const [busy, setBusy] = useState(false);
  if (!open || vids.length < 2) return null;
  const a = p.clips[E.at(p.clips, t).i]; const A = vids.find(f => f.url === a?.url) ?? vids[0];
  const line = (other: E.File) => { setBusy(true); setB(other.url); call<{ offset: number; ok: boolean; says: string }>('POST', '/studio/angles/sync', { a: A.url, b: other.url })
    .then(r => { show(r.says, r.ok ? undefined : 'err'); setPair(r.ok ? { a: A, b: other, offset: r.offset } : null); }).catch(e => show(e?.message ?? w('fail', 'That did not work'), 'err')).finally(() => setBusy(false)); };
  return <Card style={gap}><Text style={[T.h3, { marginBottom: 6 }]}>{w('angles', 'Two cameras')}</Text>
    <Text style={T.small}>{w('angles_pick', 'The other video of the same moment')}</Text>
    <View style={[wrap, { marginTop: 6 }]}>{vids.filter(f => f.url !== A.url).map(f => <Btn key={f.url} small kind={b === f.url ? 'ink' : 'ghost'} title={f.name} disabled={busy} onPress={() => line(f)} />)}</View>
    {pair ? <Btn small icon="copy" title={w('angle_here', 'Switch angle here')} style={{ marginTop: 10 }} onPress={() => { if (switchAngle(p, t, pair) === p) show(w('angle_no', 'The other camera was not filming at this moment'), 'err'); else edit(q => switchAngle(q, t, pair)); }} /> : null}
  </Card>;
}
