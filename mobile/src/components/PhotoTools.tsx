// Studio extras, the parts of 26 Dec (page 99), each behind its own switch, all OFF: a new background behind the subject (newBackground), and what is in a photo and where (thingPlaces).
// Own photos only; the first photo is never changed. Server: backend/app/photo_tools.py.
import React, { useEffect, useState } from 'react';
import { Image, Pressable, Text, View } from 'react-native';
import * as ImagePicker from 'expo-image-picker';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { uploadMedia } from '../lib/uploads';
import { thingName } from '../lib/thingNames';
import { counted } from '../lib/thingRules';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip } from './UI';
import { FestPic } from './FestivalDay';
import { Colours } from './StudioExtras';

export type Made = { url: string; view?: Record<string, string>; says?: string };
type Show = (m: string, k?: any) => void; type Picked = { url: string; uri: string; ratio: number };
type Thing = { key: string; sure: number; x: number; y: number; w: number; h: number };
const BACKS = ['#FFFFFF', '#101828', '#1F3FBF', '#0F9D8A', '#FFD500', '#FF8A3D', '#B0307A'];
const failed = () => $t('app.components.PhotoTools.failed', 'That didn’t work. Try again.');
export async function pickOne(kinds: ('images' | 'videos')[] = ['images']): Promise<(Picked & { kind: string }) | null> {
  const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: kinds, quality: 0.95 }); const a = r.canceled ? null : r.assets[0]; if (!a) return null; const film = a.type === 'video';
  const m = await uploadMedia(a.uri, a.mimeType ?? (film ? 'video/mp4' : 'image/jpeg'), a.fileName ?? (film ? 'video.mp4' : 'photo.jpg')); return { url: m.url, uri: a.uri, ratio: a.width && a.height ? a.width / a.height : 1, kind: film ? 'video' : 'image' };
}

export function PhotoTools({ onMade, show }: { onMade: (m: Made) => void; show: Show }) {
  const back = useSwitch('newBackground'), things = useSwitch('thingPlaces'); const [info, setInfo] = useState<{ thingsReady: boolean; festivals: { id: string; name: string; look: string[]; pic?: string }[] } | null>(null);
  const [busy, setBusy] = useState(''); const [pic, setPic] = useState<Picked | null>(null); const [colour, setColour] = useState(''); const [most, setMost] = useState(8), [flat, setFlat] = useState(false); const [seen, setSeen] = useState<{ pic: Picked; things: Thing[]; says: string } | null>(null);
  useEffect(() => { if (back || things) call<any>('GET', '/studio/photo-tools').then(setInfo, () => {}); }, [back, things]);
  const run = async (b: string, f: () => Promise<void>) => { if (busy) return; setBusy(b); try { await f(); } catch (e: any) { show(e?.message ?? failed(), 'err'); } finally { setBusy(''); } };
  const put = (what: { colour?: string; photo?: string; festival?: string; scene?: boolean }) => run('back', async () => { onMade(await call<Made>('POST', '/studio/new-back', { url: pic!.url, ...what })); });
  if (!back && !things) return null; const row = { flexDirection: 'row', flexWrap: 'wrap', gap: 8 } as const; const f = info?.festivals ?? [], drawn = f.filter(x => x.pic), scenes = drawn.length > 0 && !flat, list = scenes ? drawn : f;
  return <>
    {back ? <Card><Text style={T.h3}>{$t('app.components.PhotoTools.back', 'New background')}</Text>
      <Text style={[T.small, { marginBottom: S.sm }]}>{$t('app.components.PhotoTools.back_sub', 'Whoever or whatever stands out in your photo stays. Your first photo is not changed.')}</Text>
      {pic ? <Image source={{ uri: pic.uri }} accessibilityLabel={$t('app.components.PhotoTools.yours', 'Your photo')} style={{ height: 160, aspectRatio: pic.ratio, maxWidth: '100%', alignSelf: 'center', borderRadius: 12, marginBottom: S.sm }} resizeMode="contain" /> : null}
      <Btn small kind="ghost" icon="image" disabled={!!busy} title={pic ? $t('app.components.PhotoTools.change', 'Change photo') : $t('app.components.PhotoTools.choose', 'Choose a photo')} onPress={() => run('pick', async () => { const p = await pickOne(); if (p) { setPic(p); setColour(''); } })} />
      {pic ? <View style={{ gap: S.sm, marginTop: S.sm }}><Colours label={$t('app.components.PhotoTools.colour', 'Background colour')} all={BACKS} value={colour} onChange={v => { if (busy) return; setColour(v); void put({ colour: v }); }} />
        <Btn small kind="ghost" icon="image" disabled={!!busy} title={$t('app.components.PhotoTools.own', 'Another photo of mine')} onPress={() => run('back', async () => { const p = await pickOne(); if (p) { setColour(''); onMade(await call<Made>('POST', '/studio/new-back', { url: pic.url, photo: p.url })); } })} />
        {f.length ? <><Text style={T.small}>{$t('app.components.PhotoTools.fest', 'A festival')}</Text>{drawn.length ? <View style={row}><Chip label={$t('app.components.PhotoTools.scene', 'Scene of a festival')} active={!flat} onPress={() => setFlat(false)} /><Chip label={$t('app.components.PhotoTools.festival', 'Colours of a festival')} active={flat} onPress={() => setFlat(true)} /></View> : null}
          <View style={row}>{list.slice(0, most).map(x => scenes ? <Pressable key={x.id} disabled={!!busy} onPress={() => { setColour(''); void put({ festival: x.id, scene: true }); }} accessibilityRole="button" accessibilityLabel={x.name} style={{ width: 76, gap: 4 }}><FestPic pic={x.pic} style={{ width: 76, height: 100, borderRadius: 12 }} /><Text style={T.tiny}>{x.name}</Text></Pressable> : <Chip key={x.id} label={x.name} onPress={() => { if (busy) return; setColour(''); void put({ festival: x.id }); }} />)}</View>
          {list.length > most ? <Btn small kind="ghost" title={$t('app.components.PhotoTools.more', 'More festivals')} onPress={() => setMost(n => n + 24)} /> : null}</> : null}</View> : null}
      {busy === 'back' || busy === 'pick' ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginTop: S.sm }]}>{$t('app.components.PhotoTools.working', 'Working on it…')}</Text> : null}</Card> : null}
    {things && info ? <Card><Text style={T.h3}>{$t('app.components.PhotoTools.things', 'What is in a photo')}</Text>
      {!info.thingsReady ? <Text style={T.small}>{$t('app.components.PhotoTools.things_wait', 'This isn’t ready yet. Our team is still putting it in place.')}</Text> : <>
        <Text style={[T.small, { marginBottom: S.sm }]}>{$t('app.components.PhotoTools.things_sub', 'Shows which things are in your photo and where. It never says who somebody is, and nothing is kept.')}</Text>
        <Btn small kind="ghost" icon="image" disabled={!!busy} title={$t('app.components.PhotoTools.choose', 'Choose a photo')} onPress={() => run('things', async () => { const p = await pickOne(); if (p) { setSeen(null); setSeen({ pic: p, ...(await call<any>('POST', '/studio/things', { url: p.url })) }); } })} />
        {busy === 'things' ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginTop: S.sm }]}>{$t('app.components.PhotoTools.working', 'Working on it…')}</Text> : null}
        {seen ? <View style={{ gap: S.sm, marginTop: S.sm }}><View style={{ width: '100%', aspectRatio: seen.pic.ratio }}><Image source={{ uri: seen.pic.uri }} accessibilityLabel={$t('app.components.PhotoTools.yours', 'Your photo')} style={{ width: '100%', height: '100%', borderRadius: 12 }} />
          {seen.things.map((x, i) => <View key={i} pointerEvents="none" style={{ position: 'absolute', left: `${x.x * 100}%`, top: `${x.y * 100}%`, width: `${x.w * 100}%`, height: `${x.h * 100}%`, borderWidth: 2, borderColor: '#FFD500', borderRadius: 6 }}><Text numberOfLines={1} adjustsFontSizeToFit style={[T.tiny, { alignSelf: 'flex-start', backgroundColor: '#FFD500', color: '#101828', paddingHorizontal: 4 }]}>{thingName(x.key)}</Text></View>)}</View>
          <Text style={T.body}>{seen.things.length ? counted(seen.things.map(x => x.key)).map(([k, n]) => (n > 1 ? `${thingName(k)} × ${n}` : thingName(k))).join(', ') : $t('app.components.PhotoTools.things_none', 'None of the things it knows were found.')}</Text>
          <Text style={[T.small, { color: C.inkSoft }]}>{$t('app.components.PhotoTools.things_note', 'It can be wrong, and it only knows eighty kinds of things.')}</Text></View> : null}</>}</Card> : null}
  </>;
}
