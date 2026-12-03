// Cutroom · Join clips (#49): pick 2–10 of your videos, trim each, choose a speed, and the server stitches them into one
// real MP4 (POST /cutroom/jobs, poll GET /cutroom/jobs/{id}); then post it as a Drop. Nothing is faked on the phone.
import { t as $t } from '../lib/config';
import { WAITING, waitJob } from '../lib/jobWait';
import React, { useState, useEffect, useRef } from 'react';
import { View, Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, useToast } from '../components/UI';
import { call, online } from '../lib/api';
import { useFeature } from '../lib/config';
import { pickMany } from '../lib/media';
import { uploadMedia } from '../lib/uploads';

type Clip = { uri: string; mime: string; name: string; dur: number; start: string; end: string; url?: string };

export function JoinClips({ navigation }: any) {
  const { toast, show } = useToast(); const [clips, setClips] = useState<Clip[]>([]); const [speed, setSpeed] = useState(1); const [phase, setPhase] = useState<'pick' | 'working' | 'done'>('pick');
  const [vo, setVo] = useState<{ uri: string; url?: string } | null>(null); const [keepOrig, setKeepOrig] = useState(true);
  // #299 music mix (admin switch cutroomMix): pick a cleared library sound; music ducks under your voice, mix is loudness-normalised.
  const mixOn = useFeature('cutroomMix'); const [sounds, setSounds] = useState<{ id: string; title: string; artist: string }[] | null>(null); const [music, setMusic] = useState<{ id: string; title: string } | null>(null);
  // ONE LIST 579 (admin switch cutroomLooks)
  const looksOn = useFeature('cutroomLooks'); const [between, setBetween] = useState<'none' | 'fade' | 'black' | 'slide' | 'wipe'>('none'); const [shape, setShape] = useState<'9:16' | '1:1' | '16:9'>('9:16');
  const loadSounds = () => call<any>('GET', '/sounds').then(r => setSounds(r.items)).catch(e => show(e.message, 'err'));
  const { useVoiceRecorder } = require('../chat/VoiceNote'); const rec = useVoiceRecorder((f: { uri: string }) => setVo({ uri: f.uri }), (m: string) => show(m, 'err'));
  const [out, setOut] = useState<{ mediaUrl: string; durationSec?: number } | null>(null); const [caption, setCaption] = useState(''); const [note, setNote] = useState('');
  const add = async () => {
    const xs = await pickMany('gallery', { allow: 'videos', max: 10 - clips.length });
    setClips(c => [...c, ...xs.map(x => ({ uri: x.uri, mime: x.mime, name: x.name, dur: Math.round(x.durationSec ?? 0), start: '0', end: String(Math.round(x.durationSec ?? 0) || '') }))].slice(0, 10));
  };
  const move = (i: number, d: number) => setClips(c => { const n = [...c]; const j = i + d; if (j < 0 || j >= n.length) return n; [n[i], n[j]] = [n[j], n[i]]; return n; });
  // The job that was started: a queue that takes long, or a paused server, is not a failure, and it is never sent twice.
  const here = useRef(true); useEffect(() => { here.current = true; return () => { here.current = false; }; }, []); const [jobId, setJobId] = useState<string | null>(null); const [waits, setWaits] = useState('');
  const follow = async (id: string) => {
    setJobId(id); setWaits(''); setPhase('working'); setNote('Joining on the server…');
    const r = await waitJob(() => call<any>('GET', `/cutroom/jobs/${id}`), { tries: 240, sleep: () => new Promise(z => setTimeout(z, 1500)), here: () => here.current, failed: 'Joining failed' });
    if (r.state === 'left') return; if (r.state === 'waiting') return setWaits(WAITING(r.queued));
    setJobId(null); if (r.state === 'failed') { setPhase('pick'); return show(r.say, 'err'); }
    setOut({ mediaUrl: r.job.mediaUrl, durationSec: r.job.durationSec }); setPhase('done');
  };
  const join = async () => {
    if (!online()) return show('Joining clips needs a connection', 'err');
    setPhase('working'); setNote('Uploading clips…');
    try {
      const ups: Clip[] = [];
      for (const c of clips) ups.push(c.url ? c : { ...c, url: (await uploadMedia(c.uri, c.mime, c.name)).url });
      setClips(ups);
      let audio: any = undefined;
      if (vo) { const url = vo.url ?? (await uploadMedia(vo.uri, 'audio/mp4', 'voiceover.m4a')).url; setVo({ ...vo, url }); audio = { mediaUrl: url, volume: 1, keepOriginal: keepOrig }; }
      setNote('Joining on the server…');
      const mix = mixOn && (music || vo) ? { ...(music ? { music: { soundId: music.id, volume: 0.5 } } : {}), ...(audio ? { voiceOver: { mediaUrl: audio.mediaUrl, volume: 1 } } : {}), keepOriginal: keepOrig, duck: true } : null;
      const j = await call<any>('POST', '/cutroom/jobs', { speed, ...(looksOn ? { transition: between, shape } : {}), ...(mix ? mix : audio ? { audio } : {}), clips: ups.map(c => ({ mediaUrl: c.url, start: Number(c.start) || 0, ...(Number(c.end) > 0 ? { end: Number(c.end) } : {}) })) });
      await follow(String(j.id));
    } catch (e: any) { show(e.message, 'err'); setPhase('pick'); }
  };
  const post = async () => {
    if (!out) return;
    try { await call('POST', '/posts', { kind: 'photo', text: caption.trim() || 'New Flick', mediaUrl: out.mediaUrl }); show('Posted'); setTimeout(() => navigation.goBack(), 600); }
    catch (e: any) { show(e.message, 'err'); }
  };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.JoinClips.join_clips", "Join clips")} sub={$t("app.screens.JoinClips.cutroom_several_clips_one_video", "Cutroom · several clips → one video")} />
      {phase === 'done' && out ? <Card>
        <Text style={T.h3}>{$t("app.screens.JoinClips.your_video_is_ready", "Your video is ready")}{out.durationSec ? ` · ${Math.round(out.durationSec)} s` : ''}</Text>
        <Field label={$t("app.screens.JoinClips.caption", "Caption")} value={caption} onChangeText={setCaption} maxLength={2200} />
        <Btn title={$t("app.screens.JoinClips.post_as_a_drop", "Post as a Drop")} icon="check" onPress={post} />
      </Card> : <>
        {clips.map((c, i) => <Card key={i} style={{ marginBottom: 8 }}>
          <Text style={T.h3}>{$t("app.screens.JoinClips.clip", "Clip")} {i + 1}{c.dur ? ` · ${c.dur} s` : ''}</Text>
          <View style={{ flexDirection: 'row', gap: 8 }}><View style={{ flex: 1 }}><Field label={$t("app.screens.JoinClips.from_s", "From (s)")} value={c.start} onChangeText={v => setClips(x => x.map((y, k) => (k === i ? { ...y, start: v.replace(/[^0-9.]/g, '') } : y)))} keyboardType="decimal-pad" /></View>
            <View style={{ flex: 1 }}><Field label={$t("app.screens.JoinClips.to_s", "To (s)")} value={c.end} onChangeText={v => setClips(x => x.map((y, k) => (k === i ? { ...y, end: v.replace(/[^0-9.]/g, '') } : y)))} keyboardType="decimal-pad" /></View></View>
          <View style={{ flexDirection: 'row', gap: 8 }}><Btn small kind="ghost" title={$t("app.screens.JoinClips.up", "Up")} onPress={() => move(i, -1)} /><Btn small kind="ghost" title={$t("app.screens.JoinClips.down", "Down")} onPress={() => move(i, 1)} /><Btn small kind="ghost" title={$t("app.screens.JoinClips.remove", "Remove")} onPress={() => setClips(x => x.filter((_, k) => k !== i))} /></View>
        </Card>)}
        {clips.length < 10 ? <Btn kind="ghost" icon="plus" title={clips.length ? 'Add more clips' : 'Pick video clips'} onPress={add} disabled={phase === 'working'} /> : null}
        <View style={{ flexDirection: 'row', gap: 8, marginVertical: S.md }}>{[0.5, 1, 1.5, 2].map(v => <Chip key={v} label={`${v}×`} active={speed === v} onPress={() => setSpeed(v)} />)}</View>
        {looksOn ? <Card style={{ marginBottom: S.md }}>
          <Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.screens.JoinClips.between_clips", "Between clips")}</Text>
          <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap', marginBottom: S.md }}>{([['none', $t("app.screens.JoinClips.cut", "Cut")], ['fade', $t("app.screens.JoinClips.fade", "Fade")], ['black', $t("app.screens.JoinClips.through_black", "Through black")], ['slide', $t("app.screens.JoinClips.slide", "Slide")], ['wipe', $t("app.screens.JoinClips.wipe", "Wipe")]] as const).map(([v, l]) => <Chip key={v} label={l} active={between === v} onPress={() => setBetween(v)} />)}</View>
          <Text style={[T.h3, { marginBottom: 6 }]}>{$t("app.screens.JoinClips.shape", "Shape of the video")}</Text>
          <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap' }}>{([['9:16', $t("app.screens.JoinClips.tall", "Tall 9:16")], ['1:1', $t("app.screens.JoinClips.square", "Square 1:1")], ['16:9', $t("app.screens.JoinClips.wide", "Wide 16:9")]] as const).map(([v, l]) => <Chip key={v} label={l} active={shape === v} onPress={() => setShape(v)} />)}</View>
        </Card> : null}
        <Card style={{ marginBottom: S.md }}>
          <Text style={T.h3}>{$t("app.screens.JoinClips.voice_over_optional", "Voice-over (optional)")}</Text>
          <Text style={[T.small, { marginBottom: 6 }]}>{vo ? 'Recorded — it plays over the joined video.' : 'Record your voice to lay over the video.'}</Text>
          <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap' }}>
            <Btn small kind="ghost" icon="music" title={rec.on ? 'Stop recording' : vo ? 'Record again' : 'Record voice-over'} onPress={() => (rec.on ? rec.stop(true) : rec.start())} />
            {vo ? <Chip label={keepOrig ? 'Keep clip sound' : 'Voice only'} active={keepOrig} onPress={() => setKeepOrig(!keepOrig)} /> : null}
            {vo ? <Btn small kind="ghost" title={$t("app.screens.JoinClips.remove", "Remove")} onPress={() => setVo(null)} /> : null}
          </View>
        </Card>
        {mixOn ? <Card style={{ marginBottom: S.md }}>
          <Text style={T.h3}>{$t("app.screens.JoinClips.music_optional", "Music (optional)")}</Text>
          <Text style={[T.small, { marginBottom: 6 }]}>{music ? `${music.title} — it softens while you speak.` : 'Only sounds cleared for use are listed.'}</Text>
          {music ? <Btn small kind="ghost" title={$t("app.screens.JoinClips.remove_music", "Remove music")} onPress={() => setMusic(null)} /> : !sounds ? <Btn small kind="ghost" icon="music" title={$t("app.screens.JoinClips.choose_music", "Choose music")} onPress={loadSounds} /> :
            <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap' }}>{sounds.slice(0, 20).map(x => <Chip key={x.id} label={x.title} onPress={() => setMusic({ id: x.id, title: x.title })} />)}{!sounds.length ? <Text style={T.small}>{$t("app.screens.JoinClips.no_sounds_yet", "No sounds yet.")}</Text> : null}</View>}
        </Card> : null}
        {waits && jobId ? <><Text style={[T.small, { marginTop: 8 }]}>{waits}</Text><View style={{ flexDirection: 'row', gap: 8, marginTop: 8 }}><Btn small title="Check again" onPress={() => follow(jobId)} /><Btn small kind="ghost" title="Start over" onPress={() => { setJobId(null); setWaits(''); setPhase('pick'); }} /></View></> : null}
        <Btn title={phase === 'working' ? note : `Join ${clips.length} clips`} icon="film" disabled={phase === 'working' || clips.length < 2} onPress={join} />
        <Text style={[T.small, { marginTop: S.md, color: C.inkSoft }]}>{$t("app.screens.JoinClips.up_to_10_clips_and_3_minutes", "Up to 10 clips and 3 minutes in total. Clips are fitted into the frame; clips without sound get silence.")}</Text>
      </>}
    </Screen>{toast}</View>
  );
}
