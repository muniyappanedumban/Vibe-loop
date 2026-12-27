// Cutroom · Join clips (#49): pick 2–10 of your videos, trim each, choose a speed, and the server stitches them into one
// real MP4 (POST /cutroom/jobs, poll GET /cutroom/jobs/{id}); then post it as a Drop. Nothing is faked on the phone.
import { t as $t } from '../lib/config';
import { WAITING, waitJob } from '../lib/jobWait';
import React, { useState, useEffect, useMemo, useRef } from 'react';
import { View, Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, useToast } from '../components/UI';
import { call, online } from '../lib/api';
import { postOnce } from '../lib/postOnce';
import { useConfig, useFeature, useSwitch } from '../lib/config';
import { pickMany } from '../lib/media';
import { AudioPlayer, mediaUri } from '../components/AudioPlayer';
import { TrimBar } from '../components/TrimBar';
import { DragList } from '../components/DragList';
import { useSimple } from '../lib/simple';
import { reordered } from '../lib/touchLayers';
import { LevelBar } from '../components/LevelBar';
import { VideoClip } from '../components/VideoClip';
import { LEVELS, mixBody, type Levels } from '../lib/mixLevels';
import { beatsFor, cutToBeats, tempoBeats, type Every } from '../lib/beatCuts';
import { SlideBar } from '../components/SlideBar';
import { useEngineValues } from '../lib/socialEngines';
import { uploadMedia } from '../lib/uploads';
import { Ev } from '../lib/motionEvent';
import { StudioProjects } from '../components/StudioProjects';
import { fitSlots, slotsOf } from '../lib/socialMore';
import type { Clip, Edit } from '../lib/studioProject';

const BEAT_CUTS = ['punch', 'whip', 'flash', 'split'] as const; type Between = 'none' | 'fade' | 'black' | 'slide' | 'wipe' | (typeof BEAT_CUTS)[number]; const isBeatCut = (k: string) => (BEAT_CUTS as readonly string[]).includes(k);

export function JoinClips({ navigation, route }: any) {
  const slots = useMemo(() => slotsOf(route?.params?.slots), [route?.params?.slots]);      // "Use as template" with the cuts of a video (flicksCuts, OFF)
  const { toast, show } = useToast(); const [clips, setClips] = useState<Clip[]>([]); const [speed, setSpeed] = useState(1); const [phase, setPhase] = useState<'pick' | 'working' | 'done'>('pick');
  const [vo, setVo] = useState<{ uri: string; url?: string } | null>(null); const [keepOrig, setKeepOrig] = useState(true);
  // #299 music mix (admin switch cutroomMix): pick a cleared library sound; music ducks under your voice, mix is loudness-normalised.
  const mixOn = useFeature('cutroomMix'); const [sounds, setSounds] = useState<{ id: string; title: string; artist: string; url: string; durationSec?: number }[] | null>(null); const [music, setMusic] = useState<{ id: string; title: string } | null>(null);
  const [levels, setLevels] = useState<Levels>(LEVELS); const [hear, setHear] = useState<string | null>(null); const song = sounds?.find(x => x.id === (music?.id ?? hear));   // RA2
  // ONE LIST 579 (admin switch cutroomLooks)
  const looksOn = useFeature('cutroomLooks'); const [between, setBetween] = useState<Between>('none'); const [shape, setShape] = useState<'9:16' | '1:1' | '16:9'>('9:16');
  // ONE LIST 952: each clip ends on a beat of the chosen music. Undo is offered until the clips are changed again.
  const latest = useRef(clips); latest.current = clips; const [cut, setCut] = useState<{ now: Clip[]; was: Clip[] } | null>(null); const [listening, setListening] = useState(false);
  const chosen = useRef(music?.id); chosen.current = music?.id;
  // beatCuts (OFF): four quick cuts, on every beat, every second one or each half; without music the beat is a tempo
  const drum = useSwitch('beatCuts'); const own = useEngineValues('beatCuts'); const [every, setEvery] = useState<Every>(own.beatEvery as Every); const [bpm, setBpm] = useState(own.beatBpm);
  const toBeat = async (id: string | null, style: Between = between, on: Every = every, from: Clip[] = latest.current) => {
    setListening(true);
    try {
      const r = id ? await call<{ beats: number[] }>('GET', `/studio/beats?soundId=${encodeURIComponent(id)}`) : { beats: tempoBeats(bpm, 180) }; if (id && chosen.current !== id) return;   // the music was removed or changed meanwhile
      const was = from, now = cutToBeats(was, speed, drum ? beatsFor(r.beats, on) : r.beats, drum && isBeatCut(style) ? 0.2 : 0);
      if (!now.some((c, i) => c !== was[i])) return show(r.beats.length ? 'Your clips are already on the beat, or too short to move' : 'No clear beat in this music'); setClips(now); setCut({ now, was }); show('Clips now change on the beat');
    } catch (e: any) { show(e.message, 'err'); } finally { setListening(false); }
  };
  const pick = (v: Between) => { setBetween(v); if (drum && cut?.now === clips) toBeat(music?.id ?? null, v, every, cut.was); };      // another cut lasts longer or shorter: the clips are cut again
  const [soundsIn, setSoundsIn] = useState(false); const loadSounds = () => { setSoundsIn(true); call<any>('GET', '/sounds').then(r => setSounds(r.items)).catch(e => show(e.message, 'err')).finally(() => setSoundsIn(false)); };
  const { useVoiceRecorder } = require('../chat/VoiceNote'); const rec = useVoiceRecorder((f: { uri: string }) => setVo({ uri: f.uri }), (m: string) => show(m, 'err'));
  const [out, setOut] = useState<{ mediaUrl: string; view?: string; durationSec?: number } | null>(null); const [caption, setCaption] = useState(''); const [note, setNote] = useState('');
  const add = async () => {
    const xs = await pickMany('gallery', { allow: 'videos', max: 10 - clips.length });
    setClips(c => fitSlots([...c, ...xs.map(x => ({ uri: x.uri, mime: x.mime, name: x.name, dur: Math.round(x.durationSec ?? 0), start: '0', end: String(Math.round(x.durationSec ?? 0) || '') }))].slice(0, 10), slots.map((n, i) => (i < c.length ? 0 : n))));
  };
  const touch = useSimple();   // simple LoopVib (OFF): drag the ends to trim, hold the grip and drag to reorder; the fields and Up / Down stay
  const move = (i: number, d: number) => setClips(c => { const n = [...c]; const j = i + d; if (j < 0 || j >= n.length) return n; [n[i], n[j]] = [n[j], n[i]]; return n; });
  // The job that was started: a queue that takes long, or a paused server, is not a failure, and it is never sent twice.
  const here = useRef(true); useEffect(() => { here.current = true; return () => { here.current = false; }; }, []); const [jobId, setJobId] = useState<string | null>(null); const [waits, setWaits] = useState('');
  const follow = async (id: string) => {
    setJobId(id); setWaits(''); setPhase('working'); setNote('Joining on the server…');
    const r = await waitJob(() => call<any>('GET', `/cutroom/jobs/${id}`), { tries: 240, sleep: () => new Promise(z => setTimeout(z, 1500)), here: () => here.current, failed: 'Joining failed' });
    if (r.state === 'left') return; if (r.state === 'waiting') return setWaits(WAITING(r.queued));
    setJobId(null); if (r.state === 'failed') { setPhase('pick'); return show(r.say, 'err'); }
    setOut({ mediaUrl: r.job.mediaUrl, view: r.job.view, durationSec: r.job.durationSec }); setPhase('done');
  };
  // R135 §3: saved projects (OFF). The clips and the voice go up once; joining them afterwards sends nothing again.
  const draftsOn = useFeature('drafts'); const projects = useConfig(x => (x.cfg.features as any).studioJobs === true) && draftsOn; const [saving, setSaving] = useState(false);
  const edit: Edit = { clips, speed, keepOrig, voice: vo?.url ?? vo?.uri ?? null, music, levels };
  const uploadAll = async (): Promise<Edit> => {
    const ups: Clip[] = []; for (const c of clips) ups.push(c.url ? c : { ...c, url: (await uploadMedia(c.uri, c.mime, c.name)).url });
    const voice = vo ? vo.url ?? (await uploadMedia(vo.uri, 'audio/mp4', 'voiceover.m4a')).url : null;
    if (here.current) { setClips(now => now.map(c => (c.url ? c : { ...c, url: ups.find(u => u.uri === c.uri)?.url }))); if (vo && voice) setVo(v => (v && v.uri === vo.uri ? { ...v, url: voice } : v)); }
    return { clips: ups, speed, keepOrig, voice, music, levels };
  };
  const openProject = (e: Edit) => { setClips(e.clips); setSpeed(e.speed); setKeepOrig(e.keepOrig); setMusic(e.music); setLevels(e.levels ?? LEVELS); setVo(e.voice ? { uri: '', url: e.voice } : null); };
  const join = async () => {
    if (!online()) return show('Joining clips needs a connection', 'err');
    setPhase('working'); setNote('Uploading clips…');
    try {
      const ups: Clip[] = [];
      // Each clip that arrived is kept: after a lost connection only the rest goes up again.
      const todo = clips.filter(c => !c.url).length; let n = 0;
      for (const c of clips) { if (c.url) { ups.push(c); continue; } n++;
        const say = (p: number) => here.current && setNote($t('app.screens.JoinClips.sending', 'Uploading clip {i} of {n} · {p}%').replace('{i}', String(n)).replace('{n}', String(todo)).replace('{p}', String(Math.round(p * 100)))); say(0);
        const url = (await uploadMedia(c.uri, c.mime, c.name, say)).url; ups.push({ ...c, url }); if (here.current) setClips(now => now.map(x => (x.uri === c.uri && !x.url ? { ...x, url } : x))); }
      setClips(ups);
      let audio: any = undefined;
      if (vo) { const url = vo.url ?? (await uploadMedia(vo.uri, 'audio/mp4', 'voiceover.m4a')).url; setVo({ ...vo, url }); audio = { mediaUrl: url, volume: 1, keepOriginal: keepOrig }; }
      setNote('Joining on the server…');
      const mix = mixOn ? mixBody(levels, keepOrig, music?.id ?? null, audio?.mediaUrl ?? null) : null;
      const j = await call<any>('POST', '/cutroom/jobs', { speed, ...(looksOn ? { transition: between, shape } : drum && between !== 'none' ? { transition: between } : {}), ...(mix ? mix : audio ? { audio } : {}), clips: ups.map(c => ({ mediaUrl: c.url, start: Number(c.start) || 0, ...(Number(c.end) > 0 ? { end: Number(c.end) } : {}) })) });
      await follow(String(j.id));
    } catch (e: any) { show(e.message, 'err'); setPhase('pick'); }
  };
  const post = async () => {
    if (!out) return;
    try { await postOnce({ kind: 'photo', text: caption.trim(), mediaUrl: out.mediaUrl }); show('Posted'); setTimeout(() => navigation.goBack(), 600); }
    catch (e: any) { show(e.message, 'err'); }
  };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.JoinClips.join_clips", "Join clips")} sub={$t("app.screens.JoinClips.cutroom_several_clips_one_video", "Cutroom · several clips → one video")} />
      {phase === 'done' && out ? <Card>
        <Ev motionKey="glow.r132_studio_render_done" kind="pop"><Text style={T.h3}>{$t("app.screens.JoinClips.your_video_is_ready", "Your video is ready")}{out.durationSec ? ` · ${Math.round(out.durationSec)} s` : ''}</Text></Ev>
        {out.view ? <View style={{ height: 420, borderRadius: 14, overflow: 'hidden', marginVertical: S.sm }}><VideoClip uri={mediaUri(out.view)} h={420} localSound seek fit="contain" /></View> : null}
        <Field label={$t("app.screens.JoinClips.caption", "Caption")} value={caption} onChangeText={setCaption} maxLength={2200} />
        <Btn title={$t("app.screens.JoinClips.post_as_a_drop", "Post as a Drop")} icon="check" onPress={post} />
        <Btn kind="ghost" title={$t("app.screens.JoinClips.change_it", "Change it")} onPress={() => { setOut(null); setPhase('pick'); }} />
      </Card> : <>
        {slots.length ? <Card style={{ marginBottom: 8 }}><Text style={T.h3}>{$t("app.screens.SocialMore.shots", "{n} shots to fill").replace('{n}', String(slots.length))}</Text>
          <Text style={[T.small, { marginTop: 4 }]}>{$t("app.screens.SocialMore.shots_sub", "Pick your own clips in order. Each is cut to the length of its shot; you can change it.")}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 8 }}>{slots.map((n, i) => <Chip key={i} label={`${i + 1}: ${n} s`} active={i < clips.length} onPress={add} />)}</View></Card> : null}
        {projects ? <StudioProjects edit={edit} upload={uploadAll} onOpen={openProject} busy={saving || phase === 'working'} setBusy={setSaving} /> : null}
        <DragList on={touch && phase !== 'working'} keys={clips.map((c, i) => `${c.uri || c.url}:${i}`)} onMove={(a, b) => setClips(x => reordered(x, a, b))}>{clips.map((c, i) => <Card key={i} style={{ marginBottom: 8 }}>
          <Text style={T.h3}>{$t("app.screens.JoinClips.clip", "Clip")} {i + 1}{c.dur ? ` · ${c.dur} s` : ''}</Text>
          {touch && c.dur ? <TrimBar duration={c.dur} start={Number(c.start) || 0} end={Number(c.end) > 0 ? Math.min(Number(c.end), c.dur) : c.dur} maxLen={c.dur} onChange={(a, b) => setClips(x => x.map((y, k) => (k === i ? { ...y, start: String(a), end: String(b) } : y)))} /> : null}
          <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: 8 }}><View style={{ flex: 1 }}><Field label={$t("app.screens.JoinClips.from_s", "From (sec)")} value={c.start} onChangeText={v => setClips(x => x.map((y, k) => (k === i ? { ...y, start: v.replace(/[^0-9.]/g, '') } : y)))} keyboardType="decimal-pad" /></View>
            <View style={{ flex: 1 }}><Field label={$t("app.screens.JoinClips.to_s", "To (sec)")} value={c.end} onChangeText={v => setClips(x => x.map((y, k) => (k === i ? { ...y, end: v.replace(/[^0-9.]/g, '') } : y)))} keyboardType="decimal-pad" /></View></View>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}><Btn small kind="ghost" title={$t("app.screens.JoinClips.up", "Up")} onPress={() => move(i, -1)} /><Btn small kind="ghost" title={$t("app.screens.JoinClips.down", "Down")} onPress={() => move(i, 1)} /><Btn small kind="ghost" title={$t("app.screens.JoinClips.remove", "Remove")} onPress={() => setClips(x => x.filter((_, k) => k !== i))} /></View>
        </Card>)}</DragList>
        {clips.length < 10 ? <Btn kind="ghost" icon="plus" title={clips.length ? 'Add more clips' : 'Pick video clips'} onPress={add} disabled={phase === 'working'} /> : null}
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginVertical: S.md }}>{[0.5, 1, 1.5, 2].map(v => <Chip key={v} label={`${v}×`} active={speed === v} onPress={() => setSpeed(v)} />)}</View>
        {looksOn ? <Card style={{ marginBottom: S.md }}>
          <Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.screens.JoinClips.between_clips", "Between clips")}</Text>
          <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap', marginBottom: S.md }}>{([['none', $t("app.screens.JoinClips.cut", "Cut")], ['fade', $t("app.screens.JoinClips.fade", "Fade")], ['black', $t("app.screens.JoinClips.through_black", "Through black")], ['slide', $t("app.screens.JoinClips.slide", "Slide")], ['wipe', $t("app.screens.JoinClips.wipe", "Wipe")]] as const).map(([v, l]) => <Chip key={v} label={l} active={between === v} onPress={() => pick(v)} />)}</View>
          <Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.screens.JoinClips.shape", "Shape of the video")}</Text>
          <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap' }}>{([['9:16', $t("app.screens.JoinClips.tall", "Tall 9:16")], ['1:1', $t("app.screens.JoinClips.square", "Square 1:1")], ['16:9', $t("app.screens.JoinClips.wide", "Wide 16:9")]] as const).map(([v, l]) => <Chip key={v} label={l} active={shape === v} onPress={() => setShape(v)} />)}</View>
        </Card> : null}
        {drum ? <Card style={{ marginBottom: S.md }}>
          <Text style={T.h3}>{$t("app.screens.JoinClips.beat_cuts", "Beat cuts")}</Text>
          <Text style={[T.small, { marginBottom: 8 }]}>{$t("app.screens.JoinClips.beat_cuts_sub", "The next clip comes exactly on the drum.")}</Text>
          <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap' }}>{([['punch', $t("app.screens.JoinClips.punch", "Punch")], ['whip', $t("app.screens.JoinClips.whip", "Whip")], ['flash', $t("app.screens.JoinClips.flash", "Flash")], ['split', $t("app.screens.JoinClips.split", "Split")]] as const).map(([v, l]) => <Chip key={v} label={l} active={between === v} onPress={() => pick(between === v ? 'none' : v)} />)}</View>
          <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap', marginTop: 8 }}>{([['beat', $t("app.screens.JoinClips.every_beat", "Every beat")], ['two', $t("app.screens.JoinClips.every_two", "Every 2 beats")], ['half', $t("app.screens.JoinClips.every_half", "Half beats")]] as const).map(([v, l]) => <Chip key={v} label={l} active={every === v} onPress={() => { setEvery(v); if (cut?.now === clips) toBeat(music?.id ?? null, between, v, cut.was); }} />)}</View>
          {music ? null : <SlideBar label={$t("app.screens.JoinClips.tempo", "Tempo")} value={bpm} min={70} max={180} step={1} unit=" BPM" onChange={setBpm} />}
          {clips.length > 1 ? <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap', marginTop: 6 }}>
            <Btn small icon="music" title={listening ? $t("app.screens.JoinClips.finding_the_beat", "Finding the beat…") : $t("app.screens.JoinClips.cut_to_the_beat", "Cut to the beat")} disabled={listening || phase === 'working'} onPress={() => { const style = between === 'none' ? own.beatStyle as Between : between; setBetween(style); toBeat(music?.id ?? null, style, every, cut?.now === clips ? cut.was : clips); }} />
            {cut && cut.now === clips ? <Btn small kind="ghost" title={$t("app.screens.JoinClips.undo_cuts", "Undo cuts")} disabled={phase === 'working'} onPress={() => { setClips(cut.was); setCut(null); }} /> : null}</View> : null}
        </Card> : null}
        <Card style={{ marginBottom: S.md }}>
          <Text style={T.h3}>{$t("app.screens.JoinClips.voice_over_optional", "Voice-over (optional)")}</Text>
          <Text style={[T.small, { marginBottom: 6 }]}>{vo ? 'Recorded — it plays over the joined video.' : 'Record your voice to lay over the video.'}</Text>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
            <Btn small kind="ghost" icon="music" title={rec.on ? 'Stop recording' : vo ? 'Record again' : 'Record voice-over'} onPress={() => (rec.on ? rec.stop(true) : rec.start())} />
            {vo ? <Chip label={keepOrig ? 'Keep clip sound' : 'Voice only'} active={keepOrig} onPress={() => setKeepOrig(!keepOrig)} /> : null}
            {vo ? <Btn small kind="ghost" title={$t("app.screens.JoinClips.remove", "Remove")} onPress={() => setVo(null)} /> : null}
          </View>
        </Card>
        {mixOn ? <Card style={{ marginBottom: S.md }}>
          <Text style={T.h3}>{$t("app.screens.JoinClips.music_optional", "Music (optional)")}</Text>
          <Text style={[T.small, { marginBottom: 6 }]}>{music ? `${music.title} — it softens while you speak.` : 'Only sounds cleared for use are listed.'}</Text>
          {music ? <Btn small kind="ghost" title={$t("app.screens.JoinClips.remove_music", "Remove music")} onPress={() => { setMusic(null); setHear(null); }} /> : !sounds ? <Btn small kind="ghost" icon="music" title={soundsIn ? $t('app.components.UI.loading', 'Loading') : $t("app.screens.JoinClips.choose_music", "Choose music")} disabled={soundsIn} onPress={loadSounds} /> :
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>{sounds.slice(0, 20).map(x => <Chip key={x.id} label={x.title} active={hear === x.id} onPress={() => setHear(x.id)} />)}{!sounds.length ? <Text style={T.small}>{$t("app.screens.JoinClips.no_sounds_yet", "No sounds yet.")}</Text> : null}</View>}
          {song ? <View style={{ marginTop: 10 }}><AudioPlayer key={song.id} url={song.url} title={song.title} sub={song.artist} durationSec={song.durationSec} /></View> : null}
          {song && !music ? <Btn small title={$t("app.screens.JoinClips.use_this_music", "Use this music")} onPress={() => setMusic({ id: song.id, title: song.title })} /> : null}
          {!drum && ((music && clips.length > 1) || cut?.now === clips) ? <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap', marginVertical: 6 }}>
            {music && clips.length > 1 ? <Btn small kind="ghost" icon="music" title={listening ? $t("app.screens.JoinClips.finding_the_beat", "Finding the beat…") : $t("app.screens.JoinClips.cut_to_the_beat", "Cut to the beat")} disabled={listening || phase === 'working'} onPress={() => toBeat(music.id)} /> : null}
            {cut && cut.now === clips ? <Btn small kind="ghost" title={$t("app.screens.JoinClips.undo_cuts", "Undo cuts")} disabled={phase === 'working'} onPress={() => { setClips(cut.was); setCut(null); }} /> : null}
          </View> : null}
          {music ? <LevelBar label={$t("app.screens.JoinClips.music_volume", "Music")} min={5} value={levels.music} disabled={phase === 'working'} onChange={v => setLevels(l => ({ ...l, music: v }))} /> : null}
          {vo ? <LevelBar label={$t("app.screens.JoinClips.voice_volume", "Your voice")} min={5} value={levels.voice} disabled={phase === 'working'} onChange={v => setLevels(l => ({ ...l, voice: v }))} /> : null}
          {(music || vo) && keepOrig ? <LevelBar label={$t("app.screens.JoinClips.clip_volume", "Clip sound")} value={levels.clips} disabled={phase === 'working'} onChange={v => setLevels(l => ({ ...l, clips: v }))} /> : null}
          {music ? <Chip label={$t("app.screens.JoinClips.fade_music", "Music fades in and out")} active={levels.fade} onPress={() => setLevels(l => ({ ...l, fade: !l.fade }))} /> : null}
        </Card> : null}
        {waits && jobId ? <><Text style={[T.small, { marginTop: 8 }]}>{waits}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}><Btn small title={$t("app.screens.JoinClips.check_again", "Check again")} onPress={() => follow(jobId)} /><Btn small kind="ghost" title={$t("app.screens.JoinClips.start_over", "Start over")} onPress={() => { setJobId(null); setWaits(''); setPhase('pick'); }} /></View></> : null}
        <Btn title={phase === 'working' ? note : `Join ${clips.length} clips`} icon="film" disabled={phase === 'working' || saving || clips.length < 2} onPress={join} />
        <Text style={[T.small, { marginTop: S.md, color: C.inkSoft }]}>{$t("app.screens.JoinClips.up_to_10_clips_and_3_minutes", "Up to 10 clips and 3 minutes in total. Clips are fitted into the frame; clips without sound get silence.")}</Text>
      </>}
    </Screen>{toast}</View>
  );
}
