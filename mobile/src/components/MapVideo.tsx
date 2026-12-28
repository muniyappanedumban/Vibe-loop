// Map video: a short flight over a 3D place with the person's own words (owner 16 Dec 2026; server switch travelMapVideo, OFF). A part of the Story
// maker, not a second maker. The phone draws the flight and the words; our server joins the pictures and keeps nothing. No model is used for the
// picture. RAJI gives first words only when asked, and every word can be changed. "Computer-made" and the map credit are on every video.
import { vfs, vsp } from '../theme/tokens';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { PanResponder, Platform, Text, View } from 'react-native';
import { AudioModule, RecordingPresets, useAudioRecorder, useAudioRecorderState } from 'expo-audio';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, ToggleRow } from './UI';
import { CityPicture, Waiting, lightName, useCity3d, useFlatWhy } from './City3dView';
import { DesignSheet, SheetRef } from './DesignSheet';
import { call } from '../lib/api';
import { t as $t, useShownLang, useSwitch } from '../lib/config';
import { micHold } from '../lib/micHold';
import { audio } from '../lib/sound';
import { uploadMedia } from '../lib/uploads';
import { saveFile } from '../lib/savePng';
import type { At } from '../lib/cityMap';
import { Cam, City3dInfo, FLIGHTS, degrees, dragCam, nearer, Flight, LIGHTS, Light, LookPrefs, cityAt, flightCam, metres, middleOf, pointNow, wordTimes } from '../lib/city3d';
import { openFilm } from '../lib/city3dGl';
import { loadLook } from '../lib/city3dKeep';
import { FILM, MapPoint, filmMb, flightId, onLine, ready, wordOps, POINT_MAX } from '../lib/mapVideo';

type Rules = { on: boolean; left: number; perDay: number; lengths: number[]; fps: number; ready: boolean; raji: boolean; points: number; partMax: number };
const FL: Record<Flight, () => string> = { circle: () => $t('app.components.MapVideo.f_circle', 'Circle round'), down: () => $t('app.components.MapVideo.f_down', 'Circle and come down'), along: () => $t('app.components.MapVideo.f_along', 'Fly along') };
const rowStyle = { flexDirection: 'row' as const, flexWrap: 'wrap' as const, gap: S.sm, marginBottom: S.md };

export function MapVideo({ navigation, start, show, sounds, myId }: { navigation: any; start?: { lat: number; lng: number; name?: string } | null; show: (m: string, k?: 'ok' | 'err') => void; sounds: { id: string; title: string }[]; myId?: string | null }) {
  const realOn = useSwitch('photorealStyle');      // owner 29 Dec: the photoreal look of the 3D engine
  const lang = useShownLang(); const [rules, setRules] = useState<Rules | null>(null); const [info, setInfo] = useState<City3dInfo | null | undefined>(undefined); const [look, setLook] = useState<LookPrefs | null>(null); const why = useFlatWhy(look ? { ...look, flatLow: false } : null);
  const [at, setAt] = useState<At | null>(start ? { lat: start.lat, lng: start.lng } : null); const [place, setPlace] = useState(start?.name ?? ''); const [flight, setFlight] = useState<Flight>('down'); const [sec, setSec] = useState(20); const [light, setLight] = useState<Light>('morning');
  const [points, setPoints] = useState<MapPoint[]>([{ name: start?.name ?? '', text: '', ...(start ? { lat: start.lat, lng: start.lng } : {}) }]); const [words, setWords] = useState(true); const [withId, setWithId] = useState(true); const [sound, setSound] = useState<string | null>(null); const [voice, setVoice] = useState<{ uri: string; sec: number } | null>(null);
  const [play, setPlay] = useState(false); const [now, setNow] = useState(0); const [busy, setBusy] = useState<number | null>(null); const [made, setMade] = useState<string | null>(null); const [note, setNote] = useState(''); const [asking, setAsking] = useState(false); const [dead, setDead] = useState(false); const stop = useRef(false); const sheets = useRef<(SheetRef | null)[]>([]);
  useEffect(() => { call<Rules>('GET', '/maker/story/flight').then(setRules).catch(() => setRules(null)); call<any>('GET', '/travel/map?side=glow').then(r => setInfo(r.city3d ?? null)).catch(() => setInfo(null)); loadLook().then(setLook); return () => { stop.current = true; }; }, []);
  useEffect(() => { const c = info?.cities[0]; if (c && (!at || !cityAt(info, at))) { setAt(middleOf(c.box)); if (!place) setPlace(c.name); } }, [info]);
  const town = useCity3d('glow', at ?? { lat: 0, lng: 0 }, look, !!at && !!cityAt(info, at) && why !== 'old'); const moving = info?.moving === true;
  const stops = useMemo(() => points.filter(p => p.lat != null && p.lng != null).map(p => metres(town.at, { lat: p.lat!, lng: p.lng! })), [points, town.at]); const shown = onLine(points); const times = wordTimes(Math.max(1, shown.length), sec);
  const [aim, setAim] = useState<Cam | null>(null); const still = useMemo(() => ({ cam: aim ?? flightCam(flight, 0.35, stops), light }), [aim, flight, stops, light]); const camR = useRef<Cam>(still.cam); camR.current = still.cam; const from = useRef<Cam>(still.cam);
  const hands = useMemo(() => PanResponder.create({ onMoveShouldSetPanResponder: (_, g) => Math.abs(g.dx) + Math.abs(g.dy) > 6, onPanResponderTerminationRequest: () => false, onPanResponderGrant: () => { from.current = camR.current; }, onPanResponderMove: (_, g) => setAim(dragCam(from.current, g.dx, g.dy, 420, false)) }), []);
  useEffect(() => { setAim(null); }, [flight, town.at]);
  useEffect(() => { if (!play) return; const t0 = Date.now(); const id = setInterval(() => { const f = (Date.now() - t0) / 1000 / sec; if (f >= 1) { setPlay(false); setNow(0); } else setNow(f); }, 200); return () => clearInterval(id); }, [play, sec]);
  useEffect(() => { setMade(null); }, [points, flight, sec, light, sound, voice, words, withId, at]);
  const put = (i: number, p: Partial<MapPoint>) => setPoints(a => a.map((x, j) => (j === i ? { ...x, ...p } : x)));
  const draft = async () => { if (asking) return; const stopsIn = points.map(p => ({ name: p.name.trim(), note: p.text.trim() || undefined })).filter(p => p.name); if (!stopsIn.length) { show($t('app.components.MapVideo.name_first', 'Give each point a name first'), 'err'); return; } setAsking(true);
    try { const r = await call<{ points: { name: string; text: string }[]; note: string }>('POST', '/raji/map/points', { title: place.trim() || undefined, stops: stopsIn, lang: lang === 'ta' || lang === 'hi' ? lang : 'en' }, 45000); let n = 0; setPoints(a => a.map(p => (p.name.trim() && r.points[n] ? { ...p, text: r.points[n++].text.slice(0, POINT_MAX) } : p))); setNote(r.note); }
    catch (e: any) { show(e?.message ?? 'Not written', 'err'); } finally { setAsking(false); } };
  // The film: pictures drawn one by one, sent in small parts, then joined on the server with the words, the sound and the person's own voice.
  const make = async () => { if (busy !== null || !rules || !town.city) return; stop.current = false; setPlay(false); setBusy(0); const id = flightId(); let film: Awaited<ReturnType<typeof openFilm>> | null = null;
    try { const ov = words ? await Promise.all(shown.map((_, i) => sheets.current[i]!.png(720, 1280))) : []; const spoken = voice ? (await uploadMedia(voice.uri, 'audio/mp4', `map-voice-${Date.now()}.m4a`)).url : undefined;
      film = await openFilm(town.city, moving && look?.moving === true, FILM.w, FILM.h, undefined, realOn); const count = sec * rules.fps; let part: string[] = [], from = 0;
      for (let i = 0; i < count; i++) { if (stop.current) return; part.push(await film.shot(flightCam(flight, i / (count - 1), stops), light, i / rules.fps)); if (part.length === rules.partMax || i === count - 1) { await call('POST', '/maker/story/flight/part', { id, at: from, frames: part }, 60000); from = i + 1; part = []; setBusy(from / count * 0.9); } }
      const r = await call<{ mp4: string; left: number }>('POST', '/maker/story/flight/finish', { id, count, words: ov.map((png, i) => ({ png: png.replace(/\s/g, ''), ...times[i] })), ...(sound ? { sound } : {}), ...(spoken ? { voice: spoken } : {}) }, 240000); if (stop.current) return; setMade(r.mp4); setRules(x => (x ? { ...x, left: r.left } : x)); }
    catch (e: any) { if (!stop.current) show(e?.message ?? 'The video was not made. Please try again.', 'err'); } finally { film?.close(); if (!stop.current) setBusy(null); } };
  const save = async () => { if (made && await saveFile(made, 'map-video', 'mp4', 'video/mp4')) show($t('app.components.MapVideo.saved', 'Video saved')); };
  const post = async () => { if (!made || busy !== null) return; setBusy(0.95); let uri = `data:video/mp4;base64,${made}`;
    try { if (Platform.OS !== 'web') { const F = require('expo-file-system/legacy'); uri = `${F.cacheDirectory}map-video.mp4`; await F.writeAsStringAsync(uri, made, { encoding: 'base64' }); } else uri = URL.createObjectURL(await (await fetch(uri)).blob());
      const u = await uploadMedia(uri, 'video/mp4', `map-video-${Date.now()}.mp4`); navigation.navigate('NewPost', { mediaUrl: u.url, aiMade: true }); }
    catch (e: any) { show(e?.message ?? 'Not uploaded', 'err'); } finally { setBusy(null); } };
  if (rules === null && info === undefined) return <Text style={T.small}>…</Text>;
  if (!rules?.on || !info?.cities.length) return <Text style={T.small}>{$t('app.components.MapVideo.off', "Map videos aren't available right now.")}</Text>;
  if (why === 'old' || dead) return <Text style={T.small}>{$t('app.components.MapVideo.old', 'This phone can’t draw the 3D map, so it can’t make a map video. Your other stories work as before.')}</Text>;
  const cam = play ? pointNow(Math.max(1, shown.length), now) : 0; const on = shown[cam]; const working = busy !== null;
  return <View>
      {!town.city ? <Waiting part={town.part} height={420} err={town.err} /> : <CityPicture real={realOn} city={town.city} still={still} play={play} eye={play ? s => ({ cam: flightCam(flight, s / sec, stops), light }) : undefined} moving={moving && look?.moving === true} height={420} onFail={() => setDead(true)} handlers={play || working ? undefined : hands.panHandlers}>
        <View pointerEvents="none" style={{ position: 'absolute', left: 12, right: 12, bottom: 14, alignItems: 'center' }}>{words && on ? <View style={{ backgroundColor: 'rgba(10,14,30,0.62)', borderRadius: 12, paddingHorizontal: vsp(12), paddingVertical: vsp(8) }}><Text style={{ color: '#FFD24A', fontWeight: '800', fontSize: vfs(18), textAlign: 'center' }}>{on.name}</Text>{on.text ? <Text style={{ color: '#fff', fontWeight: '600', fontSize: vfs(14), textAlign: 'center' }}>{on.text}</Text> : null}</View> : null}</View>
        <Text style={{ position: 'absolute', left: 10, top: 10, color: '#fff', fontSize: vfs(11), backgroundColor: 'rgba(10,14,30,0.6)', borderRadius: 8, paddingHorizontal: vsp(8), paddingVertical: vsp(3), overflow: 'hidden' }}>{$t('app.components.MapVideo.made_by', 'Computer-made')}</Text></CityPicture>}
      <View style={[rowStyle, { marginTop: S.sm }]}><Btn small icon={play ? 'pause' : 'play'} disabled={!town.city || working} title={play ? $t('app.components.MapVideo.stop', 'Stop') : $t('app.components.MapVideo.play', 'Play the flight')} onPress={() => { setNow(0); setAim(null); setPlay(!play); }} />
        <Btn small kind="ghost" icon="plus" title={$t('app.components.MapVideo.nearer', 'Nearer')} disabled={play} onPress={() => setAim(nearer(camR.current, 0.75))} /><Btn small kind="ghost" title={$t('app.components.MapVideo.further', 'Further away')} disabled={play} onPress={() => setAim(nearer(camR.current, 1.33))} /></View>
      <Text style={[T.small, { marginBottom: S.md }]}>{$t('app.components.MapVideo.drag', 'Drag the picture to a spot, then tap “Stop here” on a point. The camera visits the stops in order.')}</Text>
    <Card><Text style={T.h3}>{$t('app.components.MapVideo.s1', '1. Choose')}</Text>
      <Field label={$t('app.components.MapVideo.place', 'Name of the place')} value={place} onChangeText={setPlace} maxLength={60} />
      <View style={rowStyle}>{info.cities.map(c => <Chip key={c.name} label={c.name} icon="pin" active={!!at && cityAt(info, at)?.name === c.name} onPress={() => { if (!working) { setAt(middleOf(c.box)); setPlace(c.name); setPoints([{ name: c.name, text: '' }]); } }} />)}</View>
      <Text style={T.small}>{$t('app.components.MapVideo.flight', 'Flight')}</Text><View style={rowStyle}>{FLIGHTS.map(f => <Chip key={f} label={FL[f]()} active={flight === f} onPress={() => setFlight(f)} />)}</View>
      <Text style={T.small}>{$t('app.components.MapVideo.length', 'Length')}</Text><View style={rowStyle}>{rules.lengths.map(n => <Chip key={n} label={`${n} s`} active={sec === n} onPress={() => setSec(n)} />)}</View>
      <Text style={T.small}>{$t('app.components.MapVideo.light', 'Light')}</Text><View style={[rowStyle, { marginBottom: 0 }]}>{LIGHTS.map(l => <Chip key={l} label={lightName(l)} active={light === l} onPress={() => setLight(l)} />)}</View></Card>
    <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t('app.components.MapVideo.s2', '2. Your points')}</Text><Text style={[T.small, { marginBottom: S.sm }]}>{$t('app.components.MapVideo.s2_note', 'Each point is one stop. Its words show while the camera is there.')}</Text>
      {points.map((p, i) => <View key={i} style={{ marginBottom: S.md }}><Field label={`${$t('app.components.MapVideo.point', 'Point')} ${i + 1}`} value={p.name} onChangeText={v => put(i, { name: v })} maxLength={40} /><Field label={$t('app.components.MapVideo.words_of', 'Its words')} value={p.text} onChangeText={v => put(i, { text: v })} maxLength={POINT_MAX} multiline />
        <View style={rowStyle}><Btn small kind="ghost" icon="pin" disabled={!town.city || play} title={p.lat != null ? $t('app.components.MapVideo.stop_set', 'Stop set. Move it here') : $t('app.components.MapVideo.stop_here', 'Stop here')} onPress={() => put(i, degrees(town.at, [camR.current.x, camR.current.y]))} />
        {points.length > 1 ? <Btn small kind="ghost" icon="trash" style={{ alignSelf: 'flex-start' }} title={$t('app.components.MapVideo.remove', 'Remove this point')} onPress={() => setPoints(a => a.filter((_, j) => j !== i))} /> : null}</View></View>)}
      <View style={[rowStyle, { marginBottom: 0 }]}>{points.length < rules.points ? <Btn small kind="ghost" icon="plus" title={$t('app.components.MapVideo.add', 'Add a point')} onPress={() => setPoints([...points, { name: '', text: '' }])} /> : null}
        {rules.raji ? <Btn small kind="ghost" icon="spark" title={asking ? '…' : $t('app.components.MapVideo.draft', 'Ask RAJI for first words')} disabled={asking} onPress={draft} /> : null}</View>
      {rules.raji ? <Text style={[T.small, { marginTop: S.sm }]}>{note || $t('app.components.MapVideo.check', 'RAJI can be wrong. Check the facts before you post.')}</Text> : null}</Card>
    <Card style={{ marginTop: S.md }}><Text style={[T.h3, { marginBottom: S.sm }]}>{$t('app.components.MapVideo.s3', '3. Voice, music and words')}</Text>
      <ToggleRow label={$t('app.components.MapVideo.words_on', 'Words on the video')} value={words} onChange={setWords} />{myId ? <ToggleRow label={$t('app.components.MapVideo.my_id', 'Show my @ID on the video')} value={withId} onChange={setWithId} /> : null}
      <Text style={[T.small, { marginVertical: S.sm }]}>{$t('app.components.MapVideo.always', '“Computer-made” and the open map credit are always on the video.')}</Text>
      <Voice most={sec} clip={voice} setClip={setVoice} show={show} />
      {sounds.length ? <><Text style={[T.small, { marginTop: S.sm }]}>{$t('app.components.MapVideo.music', 'Music you may use')}</Text><View style={rowStyle}><Chip label={$t('app.components.MapVideo.no_music', 'No music')} active={!sound} onPress={() => setSound(null)} />{sounds.map(x => <Chip key={x.id} label={x.title} active={sound === x.id} onPress={() => setSound(x.id)} />)}</View></> : null}
      <Text style={T.small}>{!rules.ready ? $t('app.components.MapVideo.not_ready', 'Video isn’t ready on this server yet.') : rules.left < 1 ? $t('app.components.MapVideo.none_left', 'You’ve made today’s map videos. Please come back tomorrow.') : $t('app.components.MapVideo.left', '{n} left today. Making it sends about {m} MB; Wi-Fi is better.').replace('{n}', String(rules.left)).replace('{m}', String(filmMb(sec, rules.fps)))}</Text>
      {working ? <View style={{ marginTop: S.sm }} accessibilityLiveRegion="polite"><Text style={T.small}>{$t('app.components.MapVideo.making', 'Making your video. Keep this page open.')} {Math.round((busy ?? 0) * 100)}%</Text><View style={{ height: 6, borderRadius: 3, backgroundColor: C.line, marginTop: 6, overflow: 'hidden' }}><View style={{ height: 6, width: `${Math.round((busy ?? 0) * 100)}%`, backgroundColor: C.violet }} /></View>
        <Btn small kind="ghost" style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={$t('app.components.MapVideo.cancel', 'Stop making it')} onPress={() => { stop.current = true; setBusy(null); }} /></View> : null}
      <View style={[rowStyle, { marginTop: S.md, marginBottom: 0 }]}>{made ? <><Btn icon="download" title={$t('app.components.MapVideo.save', 'Save the video')} disabled={working} onPress={save} /><Btn kind="ink" icon="send" title={$t('app.components.MapVideo.post', 'Post it')} disabled={working} onPress={post} /></>
        : <Btn icon="film" title={$t('app.components.MapVideo.make', 'Make the video')} disabled={working || !town.city || !rules.ready || rules.left < 1 || !ready(points)} onPress={make} />}</View></Card>
    <View style={{ position: 'absolute', left: -2000, top: 0, opacity: 0 }} pointerEvents="none" importantForAccessibility="no-hide-descendants" accessibilityElementsHidden>{shown.map((p, i) => <DesignSheet key={i} ref={r => { sheets.current[i] = r; }} ops={wordOps(p, withId && myId ? `@${myId.replace(/^@/, '')}` : '')} w={360} h={640} shown={360} />)}</View>
  </View>; }

/** The person's own recording for under the video. */
function Voice({ most, clip, setClip, show }: { most: number; clip: { uri: string; sec: number } | null; setClip: (c: { uri: string; sec: number } | null) => void; show: (m: string, k?: 'ok' | 'err') => void }) {
  const rec = useAudioRecorder(RecordingPresets.HIGH_QUALITY), st = useAudioRecorderState(rec, 250); const [mic] = useState(() => micHold({ begin: audio.beginRecording, end: audio.endRecording })); useEffect(() => { mic.enter(); return mic.leave; }, [mic]); const ms = st.durationMillis || 0;
  const start = async () => { try { const p = await AudioModule.requestRecordingPermissionsAsync(); if (mic.left()) return; if (!p.granted) return show($t('app.components.MapVideo.no_mic', 'Microphone permission is off'), 'err'); if (!(await mic.take())) return; await rec.prepareToRecordAsync(); if (mic.left()) return; rec.record(); setClip(null); } catch (e: any) { mic.release(); if (!mic.left()) show(e?.message ?? 'Could not start recording', 'err'); } };
  const end = async () => { try { await rec.stop(); mic.release(); if (rec.uri && ms >= 1000) setClip({ uri: rec.uri, sec: Math.round(ms / 1000) }); } catch (e: any) { mic.release(); show(e?.message ?? 'Recording failed', 'err'); } };
  useEffect(() => { if (st.isRecording && ms >= most * 1000) end(); }, [ms]);
  return <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: S.sm }}><Btn small kind="ghost" icon="mic" title={st.isRecording ? `${$t('app.components.MapVideo.rec_stop', 'Stop recording')} · ${Math.round(ms / 1000)} s` : clip ? $t('app.components.MapVideo.rec_again', 'Record again') : $t('app.components.MapVideo.rec', 'Record your own voice')} onPress={st.isRecording ? end : start} />
    {clip ? <><Text style={T.small}>{clip.sec} s</Text><Btn small kind="ghost" icon="trash" title={$t('app.components.MapVideo.rec_drop', 'Remove')} onPress={() => setClip(null)} /></> : null}</View>; }
