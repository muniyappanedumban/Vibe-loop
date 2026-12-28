// Studio effects (API backend/app/studio_fx.py; switch videoRender): waveform video from audio, image-to-motion,
// freeze-frame with reaction zoom, lower-third title and animated counter. The server renders a real MP4 from your own
// uploads; nothing is faked on the phone. Exports never upscale: higher sizes are offered only when your file has them.
import { Ev } from '../lib/motionEvent';
import { t as $t, useSwitch } from '../lib/config';
import { WAITING, waitJob } from '../lib/jobWait';
import React, { useState, useEffect, useRef } from 'react';
import { View, Text } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, useToast } from '../components/UI';
import { call, online, useSession } from '../lib/api';
import { postOnce } from '../lib/postOnce';
import { pickMedia } from '../lib/media';
import { uploadMedia } from '../lib/uploads';
import { useConfig } from '../lib/config';
import { MotionLibrary } from '../components/MotionLibrary';
import { SlideBar } from '../components/SlideBar';
import { useEngineValues } from '../lib/socialEngines';

type Op = 'audiogram' | 'motion' | 'freeze' | 'lowerthird' | 'counter' | 'boomerang' | 'frame' | 'preset';
const OPS: [Op, string, string][] = [['audiogram', 'Audiogram', 'Waveform video from a voice note or song'], ['motion', 'Image to motion', 'Slow zoom, pan or parallax on a photo'],
  ['freeze', 'Freeze frame', 'Hold a moment, with an optional reaction zoom'], ['lowerthird', 'Lower third', 'Name and title card over your video'], ['counter', 'Counter', 'A number that counts up on screen'], ['boomerang', 'Loop magic', 'A clip that plays forward then back, seamlessly'], ['frame', 'Frame magic', 'White frame, film strip, border or side-by-side photo frames'], ['preset', 'Movements', '220 ready movements for a photo or a video']];

/** Another account starts with a fresh page. */
/** What a person reads on the frame chips; the values sent to the server stay as they are (owner 28 Dec: plain labels, no other company's name). */
export const FRAME_WORDS = { polaroid: 'White frame', film: 'Film strip', border: 'Border', split2: 'Side by side' } as const;
export const MOVE_WORDS = { zoom: 'Zoom', pan: 'Slide', parallax: 'Depth' } as const;
export function StudioFx(p: any) { const me = useSession(s => s.activeId); return <Effects key={me ?? ''} {...p} />; }

function Effects({ navigation, route }: any) {
  const given: string | undefined = route?.params?.mediaUrl;      // a finished RAJI Studio clip, edited before posting
  const { toast, show } = useToast(); const [op, setOp] = useState<Op>(given ? 'lowerthird' : route?.params?.op === 'boomerang' ? 'boomerang' : 'motion');
  const bounce = useSwitch('bounceClip'); const own = useEngineValues('bounceClip'); const [ms, setMs] = useState(own.bounceMs); const [ghost, setGhost] = useState(own.bounceGhost); const [way, setWay] = useState<'both' | 'forward'>('both');      // the social engines, 26 Dec
  const lib = useConfig(c => (c.cfg.features as any).motionLibrary === true); const [preset, setPreset] = useState(''); const [photo, setPhoto] = useState(false);   // R132 screen 23
  const [src, setSrc] = useState<{ url: string; name: string } | null>(given ? { url: given, name: 'RAJI clip' } : null); const [img, setImg] = useState<{ url: string } | null>(null);
  const [effect, setEffect] = useState<'zoom' | 'pan' | 'parallax'>('zoom'); const [secs, setSecs] = useState('6'); const [at, setAt] = useState('1'); const [zoom, setZoom] = useState(true);
  const [title, setTitle] = useState(''); const [sub, setSub] = useState(''); const [from, setFrom] = useState('0'); const [to, setTo] = useState('1000'); const [label, setLabel] = useState('');
  const [heights, setHeights] = useState<number[]>([720]); const [height, setHeight] = useState(720);
  const [busy, setBusy] = useState(''); const [out, setOut] = useState<string | null>(null); const [caption, setCaption] = useState('');
  const kind = op === 'audiogram' ? 'audio' : op === 'motion' || op === 'frame' || (op === 'preset' && photo) ? 'images' : 'videos'; const [style, setStyle] = useState<'polaroid' | 'film' | 'border' | 'split2'>('polaroid');
  const pick = async () => {
    try {
      let m: { uri: string; mime: string; name: string } | null;
      if (kind === 'audio') {   // songs / voice notes come from Files (expo-document-picker), not the photo gallery
        const DocumentPicker = require('expo-document-picker'); const r = await DocumentPicker.getDocumentAsync({ type: 'audio/*', copyToCacheDirectory: true, multiple: false });
        const a = !r.canceled ? r.assets[0] : null; m = a ? { uri: a.uri, mime: a.mimeType ?? 'audio/mp4', name: a.name } : null;
      } else m = await pickMedia('gallery', kind as any);
      if (!m) return;
      setBusy('Uploading…'); const up = await uploadMedia(m.uri, m.mime, m.name); setSrc({ url: up.url, name: m.name }); setOut(null);
      if (kind !== 'audio') call<any>('GET', `/studio/fx/heights?mediaUrl=${encodeURIComponent(up.url)}`).then(r => { setHeights(r.allowed); setHeight(720); }).catch(() => setHeights([720]));
    } catch (e: any) { show(e.message, 'err'); } finally { setBusy(''); }
  };
  const pickCover = async () => { try { const m = await pickMedia('gallery', 'images'); if (!m) return; setBusy('Uploading…'); setImg({ url: (await uploadMedia(m.uri, m.mime, m.name)).url }); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(''); } };
  const body = (): any => {
    const h = { height };
    if (op === 'audiogram') return { op, audioUrl: src!.url, ...(img ? { imageUrl: img.url } : {}), ...h };
    if (op === 'motion') return { op, imageUrl: src!.url, effect, seconds: Math.round(Number(secs) || 6), ...h };
    if (op === 'preset') return { op, preset, ...(photo ? { imageUrl: src!.url, seconds: Math.round(Number(secs) || 6) } : { videoUrl: src!.url }), ...h };
    if (op === 'freeze') return { op, videoUrl: src!.url, at: Number(at) || 0, hold: 2, zoom, ...h };
    if (op === 'lowerthird') return { op, videoUrl: src!.url, title: title.trim(), subtitle: sub.trim(), seconds: 4, ...h };
    if (op === 'frame') return { op, imageUrl: src!.url, style, ...(style === 'split2' && img ? { imageUrl2: img.url } : {}) };
    if (op === 'boomerang' && bounce) return { op, videoUrl: src!.url, start: Number(at) || 0, seconds: ms / 1000, times: way === 'both' ? 3 : 4, ghost, way, ...h };
    if (op === 'boomerang') return { op, videoUrl: src!.url, start: Number(at) || 0, seconds: Math.min(6, Math.max(1, Number(secs) || 2)), times: 3, ...h };
    return { op, videoUrl: src!.url, from_n: Math.round(Number(from) || 0), to_n: Math.round(Number(to) || 0), label: label.trim(), seconds: 3, ...h };
  };
  // See JoinClips: a job that waits is neither failed nor sent again.
  const here = useRef(true); useEffect(() => { here.current = true; return () => { here.current = false; }; }, []); const [jobId, setJobId] = useState<string | null>(null); const [waits, setWaits] = useState('');
  const follow = async (id: string) => {
    setJobId(id); setWaits('');
    const r = await waitJob(() => call<any>('GET', `/studio/fx/${id}`), { tries: 200, sleep: () => new Promise(z => setTimeout(z, 1500)), here: () => here.current, failed: $t('app.screens.StudioFx.rendering_failed', 'Rendering failed') });
    if (r.state === 'left') return; if (r.state === 'waiting') return setWaits(WAITING(r.queued));
    setJobId(null); if (r.state === 'failed') return show(r.say, 'err'); setOut(r.job.mediaUrl);
  };
  const again = async () => { if (!jobId || busy) return; setBusy('Rendering on the server…'); try { await follow(jobId); } finally { setBusy(''); } };
  const make = async () => {
    if (!online()) return show($t('app.screens.StudioFx.needs_a_connection', 'Needs a connection'), 'err');
    setBusy('Rendering on the server…'); setOut(null);
    try {
      const j = await call<any>('POST', '/studio/fx', body());
      await follow(String(j.id));
    } catch (e: any) { show(e?.status === 403 ? 'Video editing is switched off right now' : e.message, 'err'); } finally { setBusy(''); }
  };
  const post = () => postOnce({ kind: 'photo', text: caption.trim() || 'New video', mediaUrl: out }).then(() => { show($t('app.screens.StudioFx.posted', 'Posted')); setTimeout(() => navigation.goBack(), 600); }).catch(e => show(e.message, 'err'));
  return (<View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.StudioFx.studio_effects", "Studio effects")} />
    <Card style={{ marginBottom: 10 }}>
      {OPS.filter(o => lib || o[0] !== 'preset').map(([k, t, d]) => <Chip key={k} label={t} active={op === k} onPress={() => { setOp(k); setSrc(null); setOut(null); }} />)}
      <Text style={[T.small, { marginTop: 6 }]}>{OPS.find(o => o[0] === op)![2]}</Text>
    </Card>
    <Card style={{ marginBottom: 10 }}>
      <Btn small kind="ghost" title={src ? `Change ${kind === 'audio' ? 'audio' : kind === 'images' ? 'photo' : 'video'}` : `Pick ${kind === 'audio' ? 'an audio or video' : kind === 'images' ? 'a photo' : 'a video'}`} onPress={pick} />
      {src ? <Text style={[T.small, { marginTop: 4 }]}>{src.name}</Text> : null}
      {op === 'audiogram' ? <Btn small kind="ghost" title={img ? 'Change cover photo' : 'Add a cover photo (optional)'} onPress={pickCover} style={{ marginTop: 6 }} /> : null}
      {op === 'motion' ? <><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>{(['zoom', 'pan', 'parallax'] as const).map(e => <Chip key={e} label={MOVE_WORDS[e]} active={effect === e} onPress={() => setEffect(e)} />)}</View>
        <Field value={secs} onChangeText={setSecs} placeholder={$t("app.screens.StudioFx.seconds_3_15", "Seconds (3–15)")} keyboardType="number-pad" maxLength={2} /></> : null}
      {op === 'preset' ? <><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}><Chip label={$t("app.screens.StudioFx.on_a_video", "On a video")} active={!photo} onPress={() => { setPhoto(false); setSrc(null); }} /><Chip label={$t("app.screens.StudioFx.on_a_photo", "On a photo")} active={photo} onPress={() => { setPhoto(true); setSrc(null); }} /></View>
        {photo ? <Field value={secs} onChangeText={setSecs} placeholder={$t("app.screens.StudioFx.seconds_3_15", "Seconds (3–15)")} keyboardType="number-pad" maxLength={2} /> : <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.StudioFx.up_to_60", "Videos up to 60 seconds")}</Text>}
        <MotionLibrary value={preset} onPick={setPreset} /></> : null}
      {op === 'frame' ? <><View style={{ flexDirection: 'row', gap: 8, marginTop: 8, flexWrap: 'wrap' }}>{(['polaroid', 'film', 'border', 'split2'] as const).map(k => <Chip key={k} label={FRAME_WORDS[k]} active={style === k} onPress={() => setStyle(k)} />)}</View>
        {style === 'split2' ? <Btn small kind="ghost" title={img ? 'Change second photo' : 'Pick the second photo'} onPress={pickCover} style={{ marginTop: 6 }} /> : null}</> : null}
      {op === 'boomerang' && bounce ? <><Field value={at} onChangeText={setAt} placeholder={$t("app.screens.StudioFx.start_at_second", "Start at second")} keyboardType="decimal-pad" maxLength={5} />
        <SlideBar label={$t('app.screens.StudioFx.length', 'Length')} min={0.4} max={3} step={0.1} unit=" s" value={ms / 1000} onChange={v => setMs(Math.round(v * 1000))} /><SlideBar label={$t('app.screens.StudioFx.trail', 'Trail')} min={0} max={8} step={1} unit="" value={ghost} onChange={setGhost} />
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}><Chip label={$t('app.screens.StudioFx.both_ways', 'Forward and back')} active={way === 'both'} onPress={() => setWay('both')} /><Chip label={$t('app.screens.StudioFx.forward', 'Forward only')} active={way === 'forward'} onPress={() => setWay('forward')} /></View></> : op === 'boomerang' ? <><Field value={at} onChangeText={setAt} placeholder={$t("app.screens.StudioFx.start_at_second", "Start at second")} keyboardType="decimal-pad" maxLength={5} /><Field value={secs} onChangeText={setSecs} placeholder={$t("app.screens.StudioFx.length_1_6_s", "Length (1–6 s)")} keyboardType="number-pad" maxLength={1} /></> : null}
      {op === 'freeze' ? <><Field value={at} onChangeText={setAt} placeholder={$t("app.screens.StudioFx.freeze_at_second", "Freeze at second")} keyboardType="decimal-pad" maxLength={5} />
        <Chip label={zoom ? 'Reaction zoom on' : 'Reaction zoom off'} active={zoom} onPress={() => setZoom(!zoom)} /></> : null}
      {op === 'lowerthird' ? <><Field value={title} onChangeText={setTitle} placeholder={$t("app.screens.StudioFx.name_or_title", "Name or title")} maxLength={40} /><Field value={sub} onChangeText={setSub} placeholder={$t("app.screens.StudioFx.second_line_optional", "Second line (optional)")} maxLength={50} /></> : null}
      {op === 'counter' ? <><Field value={from} onChangeText={setFrom} placeholder={$t("app.screens.StudioFx.from", "From")} keyboardType="number-pad" /><Field value={to} onChangeText={setTo} placeholder={$t("app.screens.StudioFx.to", "To")} keyboardType="number-pad" /><Field value={label} onChangeText={setLabel} placeholder={$t("app.screens.StudioFx.label_e_g_fans", "Label, e.g. fans")} maxLength={20} /></> : null}
      {heights.length > 1 ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>{heights.map(h => <Chip key={h} label={`${h}p`} active={height === h} onPress={() => setHeight(h)} />)}</View> : null}
      {waits && jobId && !busy ? <><Text style={[T.small, { marginTop: 8 }]}>{waits}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}><Btn small title={$t("app.screens.StudioFx.check_again", "Check again")} onPress={again} /><Btn small kind="ghost" title={$t("app.screens.StudioFx.start_over", "Start over")} onPress={() => { setJobId(null); setWaits(''); }} /></View></> : null}
      <Btn title={busy || 'Render'} disabled={!src || !!busy || !!jobId || (op === 'preset' && !preset) || (op === 'lowerthird' && !title.trim()) || (op === 'frame' && style === 'split2' && !img)} onPress={make} style={{ marginTop: 10 }} />
    </Card>
    <BeatFinder show={show} />
    {out ? <Card><Ev key={out} motionKey="glow.r132_studio_audio_wave" kind="slide" when={op === 'audiogram'}><Text style={T.h3}>{$t("app.screens.StudioFx.ready", "Ready")}</Text></Ev><Field value={caption} onChangeText={setCaption} placeholder={$t("app.screens.StudioFx.caption", "Caption")} maxLength={300} /><Btn title={$t("app.screens.StudioFx.post_as_a_flick", "Post as a Flick")} onPress={post} style={{ marginTop: 8 }} /></Card> : null}
  </Screen>{toast}</View>);
}

/** SOC Beat Sync: find the beats in your music (GET /studio/beats) to line cuts up in Join clips. */
function BeatFinder({ show }: { show: (m: string, k?: any) => void }) {
  const [r, setR] = useState<{ bpm: number | null; beats: number[] } | null>(null); const [busy, setBusy] = useState(false);
  const go = async () => {
    try {
      const DocumentPicker = require('expo-document-picker'); const x = await DocumentPicker.getDocumentAsync({ type: 'audio/*', copyToCacheDirectory: true });
      const a = !x.canceled ? x.assets[0] : null; if (!a) return; setBusy(true);
      const up = await uploadMedia(a.uri, a.mimeType ?? 'audio/mp4', a.name); setR(await call<any>('GET', `/studio/beats?audioUrl=${encodeURIComponent(up.url)}`));
    } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  return (<Card style={{ marginBottom: 10 }}>
    <Text style={T.h3}>{$t("app.screens.StudioFx.beat_sync", "Beat sync")}</Text><Text style={[T.small, { marginVertical: 4 }]}>{$t("app.screens.StudioFx.find_the_beats_in_a_song_then_set_clip_e", "Find the beats in a song, then set clip ends in Join clips to these times.")}</Text>
    <Btn small kind="ghost" title={busy ? 'Listening…' : 'Pick a song'} disabled={busy} onPress={go} />
    {r ? <Text style={[T.small, { marginTop: 6 }]}>{r.bpm ? `${r.bpm} BPM · ` : ''}{r.beats.length} {$t("app.screens.StudioFx.beats", "beats")}{r.beats.length ? `: ${r.beats.slice(0, 16).map(b => b.toFixed(2)).join(', ')}${r.beats.length > 16 ? '…' : ''} s` : ''}</Text> : null}
  </Card>);
}
