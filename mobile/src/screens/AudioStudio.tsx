import { inkOn } from '../lib/contrast';
import { vfs, vsp } from '../theme/tokens';
import { ListLoading, EmptyNote } from '../components/ListStates';
import { Mo } from '../lib/motionKit';
// Audio Studio (Soundboard): record with the mic or browse the sound library.
//  Record → preview → save as your own sound (POST /sounds) and/or post it as an audio Drop (POST /posts kind "audio").
//  Library → trending this week (GET /sounds/trending) + most used / search (GET /sounds) → preview → "Use this sound" (picked sound is attached to your next post).
// Admin switches: features.sounds (library + saving), features.audioPosts (audio Drops), limits.soundMaxSec.
import { EmptyArt } from '../components/EmptyArt';
import { t as $t } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import { audio } from '../lib/sound';
import { micHold } from '../lib/micHold';
import React, { useEffect, useRef, useState } from 'react';
import { Ev } from '../lib/motionEvent';
import { View, Text, Pressable, ActivityIndicator } from 'react-native';
import { useAudioRecorder, RecordingPresets, AudioModule, useAudioRecorderState } from 'expo-audio';
import { C } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, LoadState, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { Icon } from '../components/Icon';
import { AudioPlayer } from '../components/AudioPlayer';
import { call } from '../lib/api';
import { postOnce } from '../lib/postOnce';
import { feature, useConfig, useLimit, LimitKey } from '../lib/config';
import { uploadMedia } from '../lib/uploads';
import { SoundFromFile } from '../components/SoundFromFile';
import { useSoundPick, PickedSound } from '../store/useSoundPick';

type Sound = PickedSound & { genre: string; source: 'library' | 'original'; uses: number; by?: { handle: string } | null; usesInWindow?: number; trend?: 'new' | 'up' | 'steady' | 'down' };
const TREND: Record<string, string> = { new: 'New', up: '▲ Rising', steady: 'Steady', down: '▼ Cooling' };

export function AudioStudio() {
  const [tab, setTab] = useState<'record' | 'library'>(feature('sounds') ? 'library' : 'record');
  const { toast, show } = useToast();
  if (!feature('sounds') && !feature('audioPosts')) {
    return <Screen><Header title={$t("app.screens.AudioStudio.audio_studio", "Audio Studio")} /><OffNote text={$t("app.screens.AudioStudio.audio_studio_is_switched_off_right_now", "Audio Studio is switched off right now.")} of={['audioStudio']} /></Screen>;
  }
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Ev motionKey="both.r132_screen_audio_library_enter" kind="rise"><Header title={$t("app.screens.AudioStudio.audio_studio", "Audio Studio")} sub={$t("app.screens.AudioStudio.record_browse_sounds_post_audio", "Record, browse sounds, post audio")} /></Ev>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 14 }}>
          {feature('sounds') ? <Chip label={$t("app.screens.AudioStudio.sound_library", "Sound library")} icon="search" active={tab === 'library'} onPress={() => setTab('library')} /> : null}
          <Chip label={$t("app.screens.AudioStudio.record", "Record")} icon="mic" active={tab === 'record'} onPress={() => setTab('record')} />
        </View>
        {tab === 'library' ? <Library show={show} /> : <Recorder show={show} />}
      </Screen>
      {toast}
    </View>
  );
}

function Library({ show }: { show: (m: string, k?: 'ok' | 'err') => void }) {
  const [q, setQ] = useState(''); const [items, setItems] = useState<Sound[]>([]); const [busy, setBusy] = useState(false); const [bad, setBad] = useState<string | null>(null);
  const [open, setOpen] = useState<string | null>(null); const pick = useSoundPick(); const [hot, setHot] = useState<Sound[]>([]);
  // VibeReach SN2: real trending (last 7 days of public posts, growth-boosted) from GET /sounds/trending
  useEffect(() => { call<{ items: Sound[] }>('GET', '/sounds/trending?days=7&limit=10').then(r => setHot(r.items)).catch(() => setHot([])); }, []);
  const nearOn = useConfig(x => (x.cfg.features as any).soundsNearMe === true); const [near, setNear] = useState<Sound[]>([]);      // popular in my state (STUDIO-020)
  useEffect(() => { if (nearOn) call<{ items: Sound[] }>('GET', '/sounds/trending?days=7&limit=10&near=true').then(r => setNear(r.items)).catch(() => setNear([])); else setNear([]); }, [nearOn]);
  const turn = useRef(0);
  const load = async (query: string) => {
    const mine = ++turn.current; setBusy(true); setBad(null);      // a slow answer to the words before never replaces the newer one
    try { const r = await call<{ items: Sound[] }>('GET', `/sounds${query.trim() ? `?q=${encodeURIComponent(query.trim())}` : ''}`); if (mine === turn.current) setItems(r.items); }
    catch (e: any) { if (mine === turn.current) setBad(e?.message ?? 'Could not load sounds'); }
    finally { if (mine === turn.current) setBusy(false); }
  };
  useEffect(() => { load(''); }, []);
  const t = useRef<any>(null);
  const renderSound = (s: Sound, extra?: string, list = 'hot-') => { const key = (extra ? list : '') + s.id; return (
        <Card key={key} style={{ marginBottom: 10 }}>
          <Pressable onPress={() => setOpen(open === key ? null : key)} accessibilityRole="button" accessibilityState={{ expanded: open === key }} style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
            <View style={{ width: 44, height: 44, borderRadius: 12, backgroundColor: C.violetSoft, alignItems: 'center', justifyContent: 'center' }}><Icon name="mic" size={20} color={C.violet} /></View>
            <View style={{ flex: 1 }}>
              <Text numberOfLines={1} style={{ fontWeight: '700', color: C.ink }}>{s.title}</Text>
              <Text numberOfLines={1} style={{ color: C.inkSoft, fontSize: vfs(12) }}>{s.artist || s.by?.handle} · {s.durationSec}s · {extra ?? `${s.uses} ${s.uses === 1 ? 'post' : 'posts'}`}{s.source === 'library' ? ' · Library' : ''}</Text>
            </View>
          </Pressable>
          {open === key ? (
            <View style={{ marginTop: 12, gap: 10 }}>
              <AudioPlayer url={s.url} durationSec={s.durationSec} />
              <Btn small icon="check" title={pick.pick?.id === s.id ? 'Selected for your next post' : 'Use this sound'}
                onPress={() => { pick.set({ id: s.id, title: s.title, artist: s.artist, url: s.url, durationSec: s.durationSec }); show('Sound added — it goes on your next post'); }} />
            </View>
          ) : null}
        </Card>
  ); };
  return (
    <View>
      <Field placeholder={$t("app.screens.AudioStudio.search_sounds_or_artists", "Search sounds or artists")} value={q} onChangeText={v => { setQ(v); clearTimeout(t.current); t.current = setTimeout(() => load(v), 350); }} />
      {pick.pick ? (
        <Card style={{ marginTop: 10, backgroundColor: C.violetSoft }}>
          <Text style={{ fontWeight: '700', color: C.ink }}>{$t("app.screens.AudioStudio.using", "Using “")}{pick.pick.title}” on your next post</Text>
          <Btn small kind="ghost" title={$t("app.screens.AudioStudio.remove", "Remove")} onPress={() => pick.set(null)} style={{ marginTop: 8, alignSelf: 'flex-start' }} />
        </Card>
      ) : null}
      {!q.trim() && hot.length ? (<>
        <Text style={{ color: C.inkSoft, fontWeight: '700', marginTop: 14, marginBottom: 8, fontSize: vfs(12) }}>{$t("app.screens.AudioStudio.trending_this_week", "TRENDING THIS WEEK")}</Text>
        {hot.map(s => renderSound(s, `${s.usesInWindow ?? 0} ${s.usesInWindow === 1 ? 'post' : 'posts'} this week${s.trend ? ` · ${TREND[s.trend]}` : ''}`))}
      </>) : null}
      {!q.trim() && near.length ? (<>
        <Text style={{ color: C.inkSoft, fontWeight: '700', marginTop: 14, marginBottom: 8, fontSize: vfs(12) }}>{$t("app.screens.AudioStudio.popular_in_your_state", "POPULAR IN YOUR STATE")}</Text>
        {near.map(s => renderSound(s, `${s.usesInWindow ?? 0} posts this week`, 'near-'))}
      </>) : null}
      <Text style={{ color: C.inkSoft, fontWeight: '700', marginTop: 14, marginBottom: 8, fontSize: vfs(12) }}>{q.trim() ? 'RESULTS' : 'MOST USED'}</Text>
      {busy && !items.length ? <ListLoading /> : null}
      {!busy && bad ? <LoadState err={bad} onRetry={() => load(q)} /> : null}
      {!busy && !bad && !items.length ? <><EmptyArt k="both.r132_screen_audio_library_empty_art" icon="music" /><Text style={{ color: C.inkSoft }}>{q.trim() ? 'No sounds match that.' : 'No sounds yet. Record one to start the library.'}</Text></> : null}
      {items.map(s => renderSound(s))}
      <SoundRights />
    </View>
  );
}

function Recorder({ show }: { show: (m: string, k?: 'ok' | 'err') => void }) {
  // R72 slice 3 (features.audioWaveform, OFF = as before): the mic level while recording, drawn as a waveform that stays with the take.
  const waveOn = useConfig(x => (x.cfg.features as any).audioWaveform === true);
  const rec = useAudioRecorder(waveOn ? { ...RecordingPresets.HIGH_QUALITY, isMeteringEnabled: true } : RecordingPresets.HIGH_QUALITY); const state = useAudioRecorderState(rec, 250);
  const [levels, setLevels] = useState<number[]>([]);
  useEffect(() => { if (!waveOn || !state.isRecording || typeof state.metering !== 'number') return; const v = Math.max(0, Math.min(1, (state.metering + 60) / 60)); setLevels(l => [...l, v].slice(-120)); }, [state.durationMillis]);   // eslint-disable-line react-hooks/exhaustive-deps
  const [mic] = useState(() => micHold({ begin: audio.beginRecording, end: audio.endRecording })); const release = mic.release; useEffect(() => { mic.enter(); return mic.leave; }, [mic]);
  const maxSec = useLimit('soundMaxSec' as LimitKey, 300);
  const [clip, setClip] = useState<{ uri: string; sec: number; url?: string } | null>(null); const fromFile = useConfig(x => (x.cfg.features as any).soundClips === true);   // url: already on the server
  const [title, setTitle] = useState(''); const [decl, setDecl] = useState<Decl>(NO_DECL); const [caption, setCaption] = useState(''); const [busy, setBusy] = useState<string | null>(null);
  const start = async () => {
    try {
      const p = await AudioModule.requestRecordingPermissionsAsync(); if (mic.left()) return; if (!p.granted) return show('Microphone permission is off', 'err');
      if (!(await mic.take())) return;
      await rec.prepareToRecordAsync(); if (mic.left()) return; rec.record(); setClip(null); setLevels([]);
    } catch (e: any) { release(); if (!mic.left()) show(e?.message ?? 'Could not start recording', 'err'); }
  };
  const stop = async () => {
    try { await rec.stop(); release();
      const sec = Math.round((state.durationMillis || 0) / 1000);
      if (!rec.uri || sec < 1) return show('Record at least a second', 'err');
      setClip({ uri: rec.uri, sec: Math.min(sec, maxSec) });
    } catch (e: any) { release(); show(e?.message ?? 'Recording failed', 'err'); }
  };
  useEffect(() => { if (state.isRecording && (state.durationMillis || 0) / 1000 >= maxSec) stop(); }, [state.durationMillis]);  // admin limit
  const upload = async () => clip!.url ?? (await uploadMedia(clip!.uri, 'audio/mp4', `sound-${Date.now()}.m4a`)).url;
  const saveSound = async () => {
    if (!title.trim()) return show('Give your sound a name', 'err');
    setBusy('sound');
    const d = decl; const need = d.kind === 'licensed' || d.kind === 'permission';
    if (d.statement.trim().length < 10) { setBusy(null); return show('Tell us in a sentence where this sound comes from', 'err'); }
    if (need && !d.licenseName.trim()) { setBusy(null); return show('Add the licence name', 'err'); }
    if (d.kind === 'permission' && !d.evidenceRef.trim()) { setBusy(null); return show('Add where the permission is recorded (link or reference)', 'err'); }
    if (!d.agree) { setBusy(null); return show('Tick the box to confirm', 'err'); }
    try { const url = await upload();
      const declaration = { kind: d.kind, statement: d.statement.trim(), agree: true, ...(need ? { licenseName: d.licenseName.trim() } : {}), ...(d.kind === 'permission' ? { evidenceRef: d.evidenceRef.trim() } : {}) };
      const s = await call<Sound & { status?: string }>('POST', '/sounds', { mediaUrl: url, title: title.trim(), declaration });
      if (s.status === 'pending') show('Saved — waiting for a rights check before anyone can use it');
      else { useSoundPick.getState().set({ id: s.id, title: s.title, artist: s.artist, url: s.url, durationSec: s.durationSec }); show('Saved to the sound library'); } }
    catch (e: any) { show(e?.message ?? 'Could not save', 'err'); } finally { setBusy(null); }
  };
  const postAudio = async () => {
    if (!clip) return show('Record your audio first', 'err');
    setBusy('post');
    try { const url = await upload(); await postOnce({ kind: 'audio', text: caption.trim(), mediaUrl: url }, `audio ${clip.uri} ${caption}`); setClip(null); setCaption(''); show('Audio post posted'); }
    catch (e: any) { show(e?.message ?? 'Could not post', 'err'); } finally { setBusy(null); }
  };
  const secs = Math.floor((state.durationMillis || 0) / 1000);
  return (
    <View>
      <Card dark style={{ alignItems: 'center', paddingVertical: vsp(28) }}>
        <Text style={{ color: '#fff', fontSize: vfs(40), fontWeight: '700' }}>{`${Math.floor(secs / 60)}:${String(secs % 60).padStart(2, '0')}`}</Text>
        <Text style={{ color: '#cfcfe0', marginTop: 4 }}>{state.isRecording ? 'Recording…' : clip ? 'Recorded — listen below' : `Up to ${maxSec} seconds`}</Text>
        {waveOn && levels.length ? <Mo motionKey="glow.r72_flicks_video_waveform_draw" style={{ flexDirection: 'row', alignItems: 'center', height: 48, gap: 2, marginTop: 12 }}>
          {levels.slice(-60).map((v, i) => <View key={i} style={{ width: 3, height: Math.max(3, v * 46), borderRadius: 2, backgroundColor: state.isRecording ? '#FF7AA8' : '#cfcfe0' }} />)}</Mo> : null}
        <Pressable onPress={state.isRecording ? stop : start} accessibilityRole="button" accessibilityLabel={state.isRecording ? 'Stop recording' : 'Start recording'}
          style={{ marginTop: 18, width: 76, height: 76, borderRadius: 38, backgroundColor: state.isRecording ? C.danger : C.violet, alignItems: 'center', justifyContent: 'center' }}>
          <Icon name={state.isRecording ? 'pause' : 'mic'} size={30} color={inkOn(state.isRecording ? C.danger : C.violet)} />
        </Pressable>
      </Card>
      {fromFile ? <SoundFromFile maxSec={maxSec} disabled={state.isRecording || !!busy} onClip={setClip} /> : null}
      {clip ? (
        <View style={{ marginTop: 14, gap: 12 }}>
          <Card><AudioPlayer url={clip.uri} title={$t("app.screens.AudioStudio.your_recording", "Your recording")} durationSec={clip.sec} /></Card>
          {feature('sounds') ? (
            <Card>
              <Text style={{ fontWeight: '700', color: C.ink, marginBottom: 8 }}>{$t("app.screens.AudioStudio.save_as_a_sound", "Save as a sound")}</Text>
              <Field placeholder={$t("app.screens.AudioStudio.sound_name", "Sound name")} value={title} onChangeText={setTitle} maxLength={80} />
              <RightsForm d={decl} set={setDecl} />
              <Btn title={busy === 'sound' ? 'Saving…' : 'Save to sound library'} icon="check" disabled={!!busy} onPress={saveSound} style={{ marginTop: 10 }} />
            </Card>
          ) : null}
          {feature('audioPosts') ? (
            <Card>
              <Text style={{ fontWeight: '700', color: C.ink, marginBottom: 8 }}>{$t("app.screens.AudioStudio.post_as_an_audio_drop", "Post as an audio Drop")}</Text>
              <Field placeholder={$t("app.screens.AudioStudio.caption", "Caption")} value={caption} onChangeText={setCaption} maxLength={2200} />
              <Btn title={busy === 'post' ? 'Posting…' : 'Post audio'} icon="send" disabled={!!busy} onPress={postAudio} style={{ marginTop: 10 }} />
            </Card>
          ) : null}
          <Btn kind="ghost" title={$t("app.screens.AudioStudio.discard_and_record_again", "Discard and record again")} onPress={() => setClip(null)} />
        </View>
      ) : null}
    </View>
  );
}

// ---------------- Copyright (owner policy, vibeloop3 RIGHTS-2): every saved sound declares where it comes from ----------------
type Decl = { kind: 'own_work' | 'licensed' | 'public_domain' | 'permission'; licenseName: string; evidenceRef: string; statement: string; agree: boolean };
const NO_DECL: Decl = { kind: 'own_work', licenseName: '', evidenceRef: '', statement: '', agree: false };
const KINDS: [Decl['kind'], string][] = [['own_work', 'I made it'], ['licensed', 'Licensed'], ['public_domain', 'Public domain'], ['permission', 'I have permission']];

function RightsForm({ d, set }: { d: Decl; set: (d: Decl) => void }) {
  return (
    <View style={{ marginTop: 12 }}>
      <Text style={{ fontWeight: '700', color: C.ink, marginBottom: 6 }}>{$t("app.screens.AudioStudio.where_does_this_sound_come_from", "Where does this sound come from?")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 8 }}>{KINDS.map(([k, l]) => <Chip key={k} label={l} active={d.kind === k} onPress={() => set({ ...d, kind: k })} />)}</View>
      {d.kind === 'licensed' || d.kind === 'permission' ? <Field placeholder={$t("app.screens.AudioStudio.licence_name_e_g_cc_by_4_0_or_your_licen", "Licence name (e.g. CC BY 4.0, or your licence)")} value={d.licenseName} onChangeText={v => set({ ...d, licenseName: v })} maxLength={120} /> : null}
      {d.kind === 'permission' ? <Field placeholder={$t("app.screens.AudioStudio.where_the_permission_is_recorded_link_or", "Where the permission is recorded (link or reference)")} value={d.evidenceRef} onChangeText={v => set({ ...d, evidenceRef: v })} maxLength={300} autoCapitalize="none" /> : null}
      <Field placeholder={$t("app.screens.AudioStudio.in_a_sentence_who_made_it_and_how_you_ca", "In a sentence: who made it and how you can use it")} value={d.statement} onChangeText={v => set({ ...d, statement: v })} maxLength={2000} multiline />
      <Pressable hitSlop={{ top: 10, bottom: 10, left: 12, right: 12 }} onPress={() => set({ ...d, agree: !d.agree })} accessibilityRole="checkbox" accessibilityState={{ checked: d.agree }} aria-checked={d.agree} style={{ flexDirection: 'row', gap: 8, alignItems: 'center', marginTop: 6 }}>
        <View style={{ width: 20, height: 20, borderRadius: 6, borderWidth: 2, borderColor: C.violet, backgroundColor: d.agree ? C.violet : 'transparent', alignItems: 'center', justifyContent: 'center' }}>{d.agree ? <Icon name="check" size={12} color={inkOn(C.violet)} /> : null}</View>
        <Text style={{ flex: 1, color: C.inkSoft, fontSize: vfs(12) }}>{$t("app.screens.AudioStudio.this_is_true_sounds_are_checked_before_o", "This is true. Sounds are checked before others can use them; non-commercial or no-derivatives licences (CC BY-NC / BY-ND) aren't accepted.")}</Text>
      </Pressable>
    </View>
  );
}

/** Your declarations: status, strikes, one appeal each. GET /me/rights/declarations (hidden until the server has it). */
export function SoundRights() {
  const [d, setD] = useState<{ strikes: number; strikeLimit: number; items: { id: string; soundTitle: string; status: string; reason?: string; canAppeal: boolean }[] } | null>(null);
  const [appeal, setAppeal] = useState<Record<string, string>>({}); const [msg, setMsg] = useState<string | null>(null);
  // A 404 means the server doesn't have rights declarations yet (stay hidden); any other failure keeps the last data and offers a retry.
  const [err, setErr] = useState<string | null>(null);
  const load = () => call<any>('GET', '/me/rights/declarations').then(r => { setD(r); setErr(null); }).catch((e: any) => { if (e?.status === 404) { setD(null); setErr(null); } else setErr(e?.message || 'Could not load your sound rights'); });
  usePulled(() => load());
  useEffect(() => { load(); }, []);
  if (err && !d) return <Card style={{ marginTop: 14 }}><Text style={{ fontWeight: '700', color: C.ink }}>{$t("app.screens.AudioStudio.your_sound_rights", "Your sound rights")}</Text><Text style={{ color: C.danger, fontSize: vfs(12), marginTop: 4 }}>{err}</Text><Btn small kind="ghost" title={$t("app.screens.AudioStudio.try_again", "Try again")} onPress={load} /></Card>;
  if (!d || !d.items?.length) return null;
  const send = async (id: string) => { try { await call('POST', `/me/rights/declarations/${id}/appeal`, { statement: (appeal[id] ?? '').trim() }); setMsg('Appeal sent'); load(); } catch (e: any) { setMsg(e.message); } };
  return (
    <Card style={{ marginTop: 14 }}>
      <Text style={{ fontWeight: '700', color: C.ink }}>{$t("app.screens.AudioStudio.your_sound_rights_strikes", "Your sound rights · strikes")} {d.strikes}/{d.strikeLimit}</Text>
      {msg ? <Text style={{ color: C.inkSoft, fontSize: vfs(12), marginTop: 4 }}>{msg}</Text> : null}
      {err ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 4 }}><Text style={{ color: C.danger, fontSize: vfs(12), flex: 1 }}>{err}</Text><Btn small kind="ghost" title={$t("app.screens.AudioStudio.try_again", "Try again")} onPress={load} /></View> : null}
      {d.items.map(it => (
        <View key={it.id} style={{ marginTop: 10 }}>
          <Text style={{ color: C.ink }}>{it.soundTitle} · <Text style={{ fontWeight: '700', color: C.ink }}>{it.status === 'pending' ? 'Waiting for rights check' : it.status}</Text></Text>
          {it.reason ? <Text style={{ color: C.inkSoft, fontSize: vfs(12) }}>{it.reason}</Text> : null}
          {it.canAppeal ? <View style={{ marginTop: 6 }}><Field placeholder={$t("app.screens.AudioStudio.why_this_decision_is_wrong_one_appeal", "Why this decision is wrong (one appeal)")} value={appeal[it.id] ?? ''} onChangeText={v => setAppeal(a => ({ ...a, [it.id]: v }))} maxLength={2000} multiline />
            <Btn small kind="ghost" title={$t("app.screens.AudioStudio.send_appeal", "Send appeal")} disabled={(appeal[it.id] ?? '').trim().length < 10} onPress={() => send(it.id)} /></View> : null}
        </View>))}
    </Card>
  );
}
