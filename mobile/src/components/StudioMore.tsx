// Studio tools, the parts of 16 Dec (backend studio_more.py): the colour of a video with an own look file, photos changed, made smaller or put in one PDF,
// and the parts of a split video posted as Moods. Each has its own switch; the server shows only tools that are on.
import React, { useEffect, useRef, useState } from 'react';
import { Image, Platform, Text, View } from 'react-native';
import { call } from '../lib/api';
import { blinkAudience } from '../lib/blinkAudience';
import { confirm } from '../lib/dialog';
import { t as $t } from '../lib/config';
import { pickMany } from '../lib/media';
import { signed } from '../lib/photoLight';
import { PHOTOS_MOST, moodSets, type Photo, type Picks, type Src, type StudioJob, type ToolId } from '../lib/studioTools';
import { uploadMedia } from '../lib/uploads';
import { C, S, T } from '../theme/tokens';
import { LevelBar } from './LevelBar';
import { Btn, Card, Chip } from './UI';

const K = 'app.components.StudioMore.'; const row = { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 } as const;
type Run = (what: string, f: () => Promise<void>) => Promise<void>; type Look = { id: string; name: string };
const readText = async (a: { uri: string; file?: any }) => Platform.OS === 'web' ? await (a.file ?? await (await fetch(a.uri)).blob()).text() : await new (require('expo-file-system').File)(a.uri).text();

export function ColourPart({ src, picks, set, onError }: { src: Src; picks: Picks; set: (x: Partial<Picks>) => void; onError: (m: string) => void }) {
  const [looks, setLooks] = useState<{ items: Look[]; max: number } | null>(null), [pic, setPic] = useState<string | null>(null), [ar, setAr] = useState(16 / 9), [busy, setBusy] = useState(false); const job = useRef(0);
  const load = () => call<{ items: Look[]; max: number }>('GET', '/studio/looks').then(setLooks).catch(() => setLooks({ items: [], max: 0 })); useEffect(() => { load(); }, []);
  const { temp, tint, strength, look } = picks;
  // A picture of the video with the colour on it, asked for when the fingers rest. The server sends it back and keeps nothing.
  useEffect(() => { const me = ++job.current; const t = setTimeout(() => { setBusy(true); call<{ jpg: string }>('POST', '/studio/colour/preview', { src: src.url, temp, tint, strength, look: look || null, at: Math.min(1, src.dur / 2) }).then(r => { if (me !== job.current) return; const uri = `data:image/jpeg;base64,${r.jpg}`; setPic(uri); Image.getSize(uri, (w, h) => setAr(w / h), () => {}); }).catch(e => { if (me === job.current) onError(e?.message ?? $t(K + 'no_preview', 'The preview could not be made.')); }).finally(() => { if (me === job.current) setBusy(false); }); }, 450); return () => clearTimeout(t); }, [src.url, temp, tint, strength, look]);
  const add = async () => { try { const r = await require('expo-document-picker').getDocumentAsync({ type: '*/*', copyToCacheDirectory: true, multiple: false }); const a = r.canceled ? null : r.assets[0]; if (!a) return;
    if (!/\.cube$/i.test(a.name)) { onError($t(K + 'cube_only', 'Choose a look file that ends in .cube')); return; } if ((a.size ?? 0) > 4_000_000) { onError($t(K + 'cube_big', 'This look file is too big.')); return; }
    const l = await call<Look>('POST', '/studio/looks', { name: a.name.slice(0, 40), text: await readText(a) }); await load(); set({ look: l.id }); } catch (e: any) { onError(e?.message ?? $t(K + 'cube_bad', 'This look file could not be read.')); } };
  const drop = async (l: Look) => { if (!await confirm({ title: $t(K + 'drop_look', 'Delete this look?'), message: l.name, ok: $t(K + 'delete', 'Delete'), destructive: true })) return; try { await call('DELETE', `/studio/looks/${l.id}`); } catch (e: any) { onError(e?.message || $t('app.ux6.not_removed', 'Not removed. Try again.')); return; } if (look === l.id) set({ look: '' }); load(); };
  const side = (v: number) => Math.round((v + 100) / 2), from = (v: number) => { const n = v * 2 - 100; return Math.abs(n) < 5 ? 0 : n; };
  return <View style={{ marginTop: S.md }}>
    <View style={{ width: '100%', maxWidth: 420, aspectRatio: ar, maxHeight: 420, alignSelf: 'center', borderRadius: 12, overflow: 'hidden', backgroundColor: C.night }}>{pic ? <Image source={{ uri: pic }} style={{ width: '100%', height: '100%', opacity: busy ? 0.7 : 1 }} resizeMode="contain" accessibilityLabel={$t(K + 'preview', 'One picture of your video with this colour')} /> : null}</View>
    <LevelBar label={$t(K + 'temp', 'Temperature')} value={side(temp)} text={signed(temp)} onChange={v => set({ temp: from(v) })} /><LevelBar label={$t(K + 'tint', 'Tint')} value={side(tint)} text={signed(tint)} onChange={v => set({ tint: from(v) })} />
    <Text style={[T.h3, { marginTop: S.md }]}>{$t(K + 'look', 'Look')}</Text>
    <View style={row}><Chip label={$t(K + 'none', 'None')} active={!look} onPress={() => set({ look: '' })} />{looks?.items.map(l => <Chip key={l.id} label={l.name} active={look === l.id} onPress={() => set({ look: l.id })} />)}</View>
    {look ? <LevelBar label={$t(K + 'strength', 'Strength of the look')} value={strength} onChange={v => set({ strength: v })} /> : null}
    <View style={row}>{looks && looks.items.length < looks.max ? <Btn small kind="ghost" icon="plus" title={$t(K + 'add_look', 'Add a look file (.cube)')} onPress={add} /> : null}{look && looks?.items.some(l => l.id === look) ? <Btn small kind="ghost" icon="trash" title={$t(K + 'delete_look', 'Delete this look')} onPress={() => drop(looks.items.find(l => l.id === look)!)} /> : null}</View></View>;
}

export function PhotosPart({ tool, list, onList, picks, set, formats, busy, run, onStart, name }: { tool: ToolId; list: Photo[]; onList: (l: Photo[]) => void; picks: Picks; set: (x: Partial<Picks>) => void; formats: string[]; busy: boolean; run: Run; onStart: () => void; name: string }) {
  const [seen, setSeen] = useState<Record<string, string>>({});
  const pick = () => run($t(K + 'uploading', 'Uploading'), async () => { const f = await pickMany('gallery', { allow: 'images', max: PHOTOS_MOST - list.length } as any); const out = [...list]; for (const m of f) { const up = await uploadMedia(m.uri, m.mime, m.name); out.push({ url: up.url, name: m.name }); setSeen(s => ({ ...s, [up.url]: m.uri })); onList([...out]); } });
  const move = (i: number) => { const n = [...list]; [n[i - 1], n[i]] = [n[i], n[i - 1]]; onList(n); };
  return <View style={{ marginTop: S.md }}>
    <Btn kind="ghost" icon="image" disabled={busy || list.length >= PHOTOS_MOST} title={list.length ? $t(K + 'more_photos', 'Add more photos') : $t(K + 'choose_photos', 'Choose photos')} onPress={pick} />
    {list.map((p, i) => <View key={`${p.url}${i}`} style={{ flexDirection: 'row', alignItems: 'center', gap: 10, marginTop: 8 }}>{seen[p.url] ? <Image source={{ uri: seen[p.url] }} style={{ width: 44, height: 44, borderRadius: 8 }} /> : null}<Text numberOfLines={1} style={[T.body, { flex: 1 }]}>{i + 1}. {p.name}</Text>
      {tool === 'photos_pdf' && i ? <Btn small kind="ghost" title={$t(K + 'up', 'Move up')} onPress={() => move(i)} /> : null}<Btn small iconOnly kind="ghost" icon="close" title={$t(K + 'remove', 'Remove {name}').replace('{name}', p.name)} onPress={() => onList(list.filter((_, k) => k !== i))} /></View>)}
    {list.length ? <>{tool === 'photo_change' ? <><Text style={[T.h3, { marginTop: S.md }]}>{$t(K + 'type', 'Type')}</Text><View style={row}>{formats.map(f => <Chip key={f} label={f.toUpperCase()} active={f === picks.format} onPress={() => set({ format: f })} />)}</View>
        <Text style={[T.h3, { marginTop: S.md }]}>{$t(K + 'size', 'Size')}</Text><View style={row}>{([['big', $t(K + 'big', 'Full size')], ['medium', $t(K + 'medium', 'Medium, 2048 wide')], ['small', $t(K + 'small', 'Small, 1280 wide')]] as const).map(([k, l]) => <Chip key={k} label={l} active={picks.size === k} onPress={() => set({ size: k })} />)}</View>
        <Text style={[T.small, { marginTop: 8 }]}>{$t(K + 'no_notes', 'The new photos do not say where or with which phone they were taken.')}</Text></> : <Text style={[T.small, { marginTop: 8 }]}>{$t(K + 'pdf_note', 'One photo on each page, in this order.')}</Text>}
      <Btn title={name} disabled={busy} onPress={onStart} style={{ marginTop: S.md }} /></> : null}</View>;
}

/** A split video whose parts are all ready: one tap, one question, then they go up in order. */
export function MoodsPart({ jobs, busy, run, say }: { jobs: StudioJob[]; busy: boolean; run: Run; say: (m: string, k?: any) => void }) {
  const [gone, setGone] = useState<string[]>([]), [who, setWho] = useState<'public' | 'circle'>('circle'); const s = moodSets(jobs).find(x => !gone.includes(x[0].set!)); if (!s) return null;
  const post = async () => { if (!await confirm({ title: $t(K + 'post_q', 'Post {n} Moods?').replace('{n}', String(s.length)), message: $t(K + 'post_why', 'They go up one after the other and end after 24 hours, like every Mood.'), ok: $t(K + 'post', 'Post') })) return;
    await run($t(K + 'posting', 'Posting'), async () => { for (const j of s) await call('POST', '/sparks', { id: `sp_${j.id}`, text: '', mediaUrl: j.out, hours: 24, ...blinkAudience(who) }); setGone(g => [...g, s[0].set!]); say($t(K + 'posted', 'Your Moods are up.')); }); };
  return <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{$t(K + 'ready_moods', '{n} parts are ready').replace('{n}', String(s.length))}</Text><Text style={[T.small, { marginTop: 4 }]}>{$t(K + 'in_order', 'You can post them as Moods, in order.')}</Text><View style={row}><Chip label={$t(K + 'circle', 'My circle')} active={who === 'circle'} onPress={() => setWho('circle')} /><Chip label={$t(K + 'everyone', 'Everyone')} active={who === 'public'} onPress={() => setWho('public')} /></View><View style={row}><Btn small title={$t(K + 'post_all', 'Post as Moods')} disabled={busy} onPress={post} /><Btn small kind="ghost" title={$t(K + 'not_now', 'Not now')} onPress={() => setGone(g => [...g, s[0].set!])} /></View></Card>;
}
