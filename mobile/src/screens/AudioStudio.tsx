// Audio Studio (Soundboard): record with the mic or browse the sound library.
//  Record → preview → save as your own sound (POST /sounds) and/or post it as an audio Drop (POST /posts kind "audio").
//  Library → trending this week (GET /sounds/trending) + most used / search (GET /sounds) → preview → "Use this sound" (picked sound is attached to your next post).
// Admin switches: features.sounds (library + saving), features.audioPosts (audio Drops), limits.soundMaxSec.
import { audio } from '../lib/sound';
import React, { useEffect, useRef, useState } from 'react';
import { View, Text, Pressable, ActivityIndicator } from 'react-native';
import { useAudioRecorder, RecordingPresets, AudioModule, useAudioRecorderState } from 'expo-audio';
import { C } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, Row, Toggle, useToast } from '../components/UI';
import { chat, useChat } from '../chat/useChat';
import { Icon } from '../components/Icon';
import { AudioPlayer } from '../components/AudioPlayer';
import { call } from '../lib/api';
import { feature, useLimit, LimitKey } from '../lib/config';
import { uploadMedia } from '../lib/uploads';
import { useSoundPick, PickedSound } from '../store/useSoundPick';

type Sound = PickedSound & { genre: string; source: 'library' | 'original'; uses: number; by?: { handle: string } | null; usesInWindow?: number; trend?: 'new' | 'up' | 'steady' | 'down' };
const TREND: Record<string, string> = { new: 'New', up: '▲ Rising', steady: 'Steady', down: '▼ Cooling' };

export function AudioStudio() {
  const [tab, setTab] = useState<'record' | 'library' | 'phone'>(feature('sounds') ? 'library' : 'record');
  const { toast, show } = useToast();
  const prof = useChat(s => s.profile) as any; const clipsOn = prof?.sound_clips !== false;   // my own switch; the server enforces it too
  useEffect(() => { if (!prof) chat.ensure(); }, []);
  if (!feature('sounds') && !feature('audioPosts')) {
    return <Screen><Header title="Audio Studio" /><Card><Text style={{ color: C.inkSoft }}>Audio Studio is switched off right now.</Text></Card></Screen>;
  }
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Header title="Audio Studio" sub="Record, browse sounds, post audio" />
        <View style={{ flexDirection: 'row', gap: 8, marginBottom: 14 }}>
          {feature('sounds') ? <Chip label="Sound library" icon="search" active={tab === 'library'} onPress={() => setTab('library')} /> : null}
          <Chip label="Record" icon="mic" active={tab === 'record'} onPress={() => setTab('record')} />
          {feature('soundClips') && clipsOn ? <Chip label="From phone" icon="download" active={tab === 'phone'} onPress={() => setTab('phone')} /> : null}
        </View>
        {tab === 'library' ? <Library show={show} /> : tab === 'phone' && clipsOn ? <PhoneImport show={show} /> : <Recorder show={show} />}
        {feature('soundClips') && prof ? <Row icon="download" title="Sound clips from my phone" sub="Import and crop songs or a video's sound" right={<Toggle value={clipsOn} onChange={v => { if (!v && tab === 'phone') setTab('library'); chat.saveProfile({ sound_clips: v } as any).catch((e: any) => show(e.message, 'err')); }} label="Sound clips from my phone" />} /> : null}
      </Screen>
      {toast}
    </View>
  );
}

function Library({ show }: { show: (m: string, k?: 'ok' | 'err') => void }) {
  const [q, setQ] = useState(''); const [items, setItems] = useState<Sound[]>([]); const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState<string | null>(null); const pick = useSoundPick(); const [hot, setHot] = useState<Sound[]>([]);
  // VibeReach SN2: real trending (last 7 days of public posts, growth-boosted) from GET /sounds/trending
  useEffect(() => { call<{ items: Sound[] }>('GET', '/sounds/trending?days=7&limit=10').then(r => setHot(r.items)).catch(() => setHot([])); }, []);
  const load = async (query: string) => {
    setBusy(true);
    try { const r = await call<{ items: Sound[] }>('GET', `/sounds${query.trim() ? `?q=${encodeURIComponent(query.trim())}` : ''}`); setItems(r.items); }
    catch (e: any) { show(e?.message ?? 'Could not load sounds', 'err'); }
    finally { setBusy(false); }
  };
  useEffect(() => { load(''); }, []);
  const t = useRef<any>(null);
  const renderSound = (s: Sound, extra?: string) => { const key = (extra ? 'hot-' : '') + s.id; return (
        <Card key={key} style={{ marginBottom: 10 }}>
          <Pressable onPress={() => setOpen(open === key ? null : key)} accessibilityRole="button" accessibilityState={{ expanded: open === key }} style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
            <View style={{ width: 44, height: 44, borderRadius: 12, backgroundColor: C.violetSoft, alignItems: 'center', justifyContent: 'center' }}><Icon name="mic" size={20} color={C.violet} /></View>
            <View style={{ flex: 1 }}>
              <Text numberOfLines={1} style={{ fontWeight: '700', color: C.ink }}>{s.title}</Text>
              <Text numberOfLines={1} style={{ color: C.inkSoft, fontSize: 12 }}>{s.artist || s.by?.handle} · {s.durationSec}s · {extra ?? `${s.uses} ${s.uses === 1 ? 'post' : 'posts'}`}{s.source === 'library' ? ' · Library' : ''}</Text>
            </View>
          </Pressable>
          {open === key ? (
            <View style={{ marginTop: 12, gap: 10 }}>
              <AudioPlayer url={s.url} durationSec={s.durationSec} />
              <Btn small icon="check" title={pick.pick?.id === s.id ? 'Selected for your next post' : 'Use this sound'}
                onPress={() => { pick.set({ id: s.id, title: s.title, artist: s.artist, url: s.url, durationSec: s.durationSec }); show('Sound added — it goes on your next post'); }} />
              <Btn small kind="ghost" icon="send" title="Share" onPress={() => shareSound(s)} />
            </View>
          ) : null}
        </Card>
  ); };
  return (
    <View>
      <Field placeholder="Search sounds or artists" value={q} onChangeText={v => { setQ(v); clearTimeout(t.current); t.current = setTimeout(() => load(v), 350); }} />
      {pick.pick ? (
        <Card style={{ marginTop: 10, backgroundColor: C.violetSoft }}>
          <Text style={{ fontWeight: '700', color: C.ink }}>Using “{pick.pick.title}” on your next post</Text>
          <Btn small kind="ghost" title="Remove" onPress={() => pick.set(null)} style={{ marginTop: 8, alignSelf: 'flex-start' }} />
        </Card>
      ) : null}
      {!q.trim() && hot.length ? (<>
        <Text style={{ color: C.inkSoft, fontWeight: '700', marginTop: 14, marginBottom: 8, fontSize: 12 }}>TRENDING THIS WEEK</Text>
        {hot.map(s => renderSound(s, `${s.usesInWindow ?? 0} ${s.usesInWindow === 1 ? 'post' : 'posts'} this week${s.trend ? ` · ${TREND[s.trend]}` : ''}`))}
      </>) : null}
      <Text style={{ color: C.inkSoft, fontWeight: '700', marginTop: 14, marginBottom: 8, fontSize: 12 }}>{q.trim() ? 'RESULTS' : 'MOST USED'}</Text>
      {busy && !items.length ? <ActivityIndicator color={C.violet} /> : null}
      {!busy && !items.length ? <Text style={{ color: C.inkSoft }}>{q.trim() ? 'No sounds match that.' : 'No sounds yet. Record one to start the library.'}</Text> : null}
      {items.map(s => renderSound(s))}
      <SoundRights />
    </View>
  );
}

function Recorder({ show, imported }: { show: (m: string, k?: 'ok' | 'err') => void; imported?: { uri: string; sec: number; url: string } }) {
  const rec = useAudioRecorder(RecordingPresets.HIGH_QUALITY); const state = useAudioRecorderState(rec, 250);
  const held = React.useRef(false); const release = () => { if (held.current) { held.current = false; audio.endRecording(); } }; React.useEffect(() => release, []);
  const maxSec = useLimit('soundMaxSec' as LimitKey, 300);
  const [clip, setClip] = useState<{ uri: string; sec: number; url?: string } | null>(imported ?? null);
  const [title, setTitle] = useState(''); const [decl, setDecl] = useState<Decl>(NO_DECL); const [caption, setCaption] = useState(''); const [busy, setBusy] = useState<string | null>(null);
  const start = async () => {
    try {
      const p = await AudioModule.requestRecordingPermissionsAsync(); if (!p.granted) return show('Microphone permission is off', 'err');
      await audio.beginRecording(); held.current = true; await rec.prepareToRecordAsync(); rec.record(); setClip(null);
    } catch (e: any) { release(); show(e?.message ?? 'Could not start recording', 'err'); }
  };
  const stop = async () => {
    try { await rec.stop(); release();
      const sec = Math.round((state.durationMillis || 0) / 1000);
      if (!rec.uri || sec < 1) return show('Record at least a second', 'err');
      setClip({ uri: rec.uri, sec: Math.min(sec, maxSec) });
    } catch (e: any) { release(); show(e?.message ?? 'Recording failed', 'err'); }
  };
  useEffect(() => { if (state.isRecording && (state.durationMillis || 0) / 1000 >= maxSec) stop(); }, [state.durationMillis]);  // admin limit
  const upload = async () => clip!.url ?? (await uploadMedia(clip!.uri, 'audio/mp4', `sound-${Date.now()}.m4a`)).url;   // imported clips are already on the server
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
    if (!caption.trim()) return show('Add a caption for your audio Drop', 'err');
    setBusy('post');
    try { const url = await upload(); await call('POST', '/posts', { kind: 'audio', text: caption.trim(), mediaUrl: url }); setClip(null); setCaption(''); show('Audio Drop posted'); }
    catch (e: any) { show(e?.message ?? 'Could not post', 'err'); } finally { setBusy(null); }
  };
  const secs = Math.floor((state.durationMillis || 0) / 1000);
  return (
    <View>
      <Card dark style={{ alignItems: 'center', paddingVertical: 28 }}>
        <Text style={{ color: '#fff', fontSize: 40, fontWeight: '700' }}>{`${Math.floor(secs / 60)}:${String(secs % 60).padStart(2, '0')}`}</Text>
        <Text style={{ color: '#cfcfe0', marginTop: 4 }}>{state.isRecording ? 'Recording…' : clip ? 'Recorded — listen below' : `Up to ${maxSec} seconds`}</Text>
        <Pressable onPress={state.isRecording ? stop : start} accessibilityRole="button" accessibilityLabel={state.isRecording ? 'Stop recording' : 'Start recording'}
          style={{ marginTop: 18, width: 76, height: 76, borderRadius: 38, backgroundColor: state.isRecording ? C.danger : C.violet, alignItems: 'center', justifyContent: 'center' }}>
          <Icon name={state.isRecording ? 'pause' : 'mic'} size={30} color="#fff" />
        </Pressable>
      </Card>
      {clip ? (
        <View style={{ marginTop: 14, gap: 12 }}>
          <Card><AudioPlayer url={clip.uri} title="Your recording" durationSec={clip.sec} /></Card>
          {feature('sounds') ? (
            <Card>
              <Text style={{ fontWeight: '700', color: C.ink, marginBottom: 8 }}>Save as a sound</Text>
              <Field placeholder="Sound name" value={title} onChangeText={setTitle} maxLength={80} />
              <RightsForm d={decl} set={setDecl} />
              <Btn title={busy === 'sound' ? 'Saving…' : 'Save to sound library'} icon="check" disabled={!!busy} onPress={saveSound} style={{ marginTop: 10 }} />
            </Card>
          ) : null}
          {feature('audioPosts') ? (
            <Card>
              <Text style={{ fontWeight: '700', color: C.ink, marginBottom: 8 }}>Post as an audio Drop</Text>
              <Field placeholder="Caption" value={caption} onChangeText={setCaption} maxLength={2200} />
              <Btn title={busy === 'post' ? 'Posting…' : 'Post audio'} icon="send" disabled={!!busy} onPress={postAudio} style={{ marginTop: 10 }} />
            </Card>
          ) : null}
          <Btn kind="ghost" title="Discard and record again" onPress={() => setClip(null)} />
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
      <Text style={{ fontWeight: '700', color: C.ink, marginBottom: 6 }}>Where does this sound come from?</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 8 }}>{KINDS.map(([k, l]) => <Chip key={k} label={l} active={d.kind === k} onPress={() => set({ ...d, kind: k })} />)}</View>
      {d.kind === 'licensed' || d.kind === 'permission' ? <Field placeholder="Licence name (e.g. CC BY 4.0, or your licence)" value={d.licenseName} onChangeText={v => set({ ...d, licenseName: v })} maxLength={120} /> : null}
      {d.kind === 'permission' ? <Field placeholder="Where the permission is recorded (link or reference)" value={d.evidenceRef} onChangeText={v => set({ ...d, evidenceRef: v })} maxLength={300} autoCapitalize="none" /> : null}
      <Field placeholder="In a sentence: who made it and how you can use it" value={d.statement} onChangeText={v => set({ ...d, statement: v })} maxLength={2000} multiline />
      <Pressable onPress={() => set({ ...d, agree: !d.agree })} accessibilityRole="checkbox" accessibilityState={{ checked: d.agree }} aria-checked={d.agree} style={{ flexDirection: 'row', gap: 8, alignItems: 'center', marginTop: 6 }}>
        <View style={{ width: 20, height: 20, borderRadius: 6, borderWidth: 2, borderColor: C.violet, backgroundColor: d.agree ? C.violet : 'transparent', alignItems: 'center', justifyContent: 'center' }}>{d.agree ? <Icon name="check" size={12} color="#fff" /> : null}</View>
        <Text style={{ flex: 1, color: C.inkSoft, fontSize: 12 }}>This is true. Sounds are checked before others can use them; non-commercial or no-derivatives licences (CC BY-NC / BY-ND) aren't accepted.</Text>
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
  useEffect(() => { load(); }, []);
  if (err && !d) return <Card style={{ marginTop: 14 }}><Text style={{ fontWeight: '700', color: C.ink }}>Your sound rights</Text><Text style={{ color: C.danger, fontSize: 12, marginTop: 4 }}>{err}</Text><Btn small kind="ghost" title="Try again" onPress={load} /></Card>;
  if (!d || !d.items?.length) return null;
  const send = async (id: string) => { try { await call('POST', `/me/rights/declarations/${id}/appeal`, { statement: (appeal[id] ?? '').trim() }); setMsg('Appeal sent'); load(); } catch (e: any) { setMsg(e.message); } };
  return (
    <Card style={{ marginTop: 14 }}>
      <Text style={{ fontWeight: '700', color: C.ink }}>Your sound rights · strikes {d.strikes}/{d.strikeLimit}</Text>
      {msg ? <Text style={{ color: C.inkSoft, fontSize: 12, marginTop: 4 }}>{msg}</Text> : null}
      {err ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 4 }}><Text style={{ color: C.danger, fontSize: 12, flex: 1 }}>{err}</Text><Btn small kind="ghost" title="Try again" onPress={load} /></View> : null}
      {d.items.map(it => (
        <View key={it.id} style={{ marginTop: 10 }}>
          <Text style={{ color: C.ink }}>{it.soundTitle} · <Text style={{ fontWeight: '700' }}>{it.status === 'pending' ? 'Waiting for rights check' : it.status}</Text></Text>
          {it.reason ? <Text style={{ color: C.inkSoft, fontSize: 12 }}>{it.reason}</Text> : null}
          {it.canAppeal ? <View style={{ marginTop: 6 }}><Field placeholder="Why this decision is wrong (one appeal)" value={appeal[it.id] ?? ''} onChangeText={v => setAppeal(a => ({ ...a, [it.id]: v }))} maxLength={2000} multiline />
            <Btn small kind="ghost" title="Send appeal" disabled={(appeal[it.id] ?? '').trim().length < 10} onPress={() => send(it.id)} /></View> : null}
        </View>))}
    </Card>
  );
}


/** One tap: the OS share sheet (WhatsApp, Instagram, Hush via the system sheet…). iOS shares the audio file; Android's built-in
 *  sheet takes text only, so it shares the name, artist and the in-app sound link. */
async function shareSound(s: { id: string; title: string; artist?: string; url: string }) {
  const { Share, Platform } = require('react-native');
  const msg = `🎵 ${s.title}${s.artist ? ` — ${s.artist}` : ''} · on VibeLoop`;
  try {
    if (Platform.OS === 'ios') {
      const { File, Directory, Paths } = require('expo-file-system'); const { useSession } = require('../lib/api');
      const f = await File.downloadFileAsync(useSession.getState().apiUrl + s.url, new Directory(Paths.cache), { idempotent: true });
      await Share.share({ url: f.uri, message: msg });
    } else await Share.share({ message: msg });
  } catch {}
}

/** From phone (features.soundClips): pick a song, BGM or video from the phone, crop it, and turn it into a sound or an
 *  audio Drop. Video files become audio-only. Cropping runs on the server (POST /sounds/clip); saving still asks where
 *  the sound comes from (rights declaration). */
function PhoneImport({ show }: { show: (m: string, k?: 'ok' | 'err') => void }) {
  const maxSec = useLimit('soundMaxSec' as LimitKey, 300);
  const [src, setSrc] = useState<{ url: string; name: string; sec: number; video: boolean } | null>(null);
  const [start, setStart] = useState('0'); const [end, setEnd] = useState(''); const [busy, setBusy] = useState<string | null>(null);
  const [out, setOut] = useState<{ uri: string; sec: number; url: string } | null>(null);
  const pick = async () => {
    try {
      const DP = require('expo-document-picker');
      const r = await DP.getDocumentAsync({ type: ['audio/*', 'video/*'], copyToCacheDirectory: true, multiple: false });
      if (r.canceled || !r.assets?.[0]) return;
      const a = r.assets[0]; const video = (a.mimeType || '').startsWith('video/');
      setBusy('upload'); setOut(null);
      const up = await uploadMedia(a.uri, a.mimeType || (video ? 'video/mp4' : 'audio/mpeg'), a.name || `import-${Date.now()}`);
      const sec = Math.round(up.durationSec || 0);
      setSrc({ url: up.url, name: a.name || 'file', sec, video }); setStart('0'); setEnd(String(Math.min(sec || maxSec, maxSec)));
    } catch (e: any) { show(e?.message ?? 'Could not open that file', 'err'); } finally { setBusy(null); }
  };
  const crop = async () => {
    const s0 = Number(start), e0 = Number(end);
    if (!(e0 > s0)) return show('End must be after start', 'err');
    if (e0 - s0 > maxSec) return show(`Clips can be up to ${maxSec} seconds`, 'err');
    setBusy('crop');
    try { const r = await call<{ mediaUrl: string; durationSec: number }>('POST', '/sounds/clip', { mediaUrl: src!.url, start: s0, end: e0 });
      setOut({ uri: r.mediaUrl, url: r.mediaUrl, sec: Math.round(r.durationSec || e0 - s0) }); show(src!.video ? 'Audio taken from the video' : 'Song cropped'); }
    catch (e: any) { show(e?.message ?? 'Could not crop', 'err'); } finally { setBusy(null); }
  };
  if (out) return <View><Btn small kind="ghost" icon="back" title="Crop again" onPress={() => setOut(null)} style={{ alignSelf: 'flex-start', marginBottom: 10 }} /><Recorder show={show} imported={out} /></View>;
  return (
    <View>
      <Card>
        <Text style={{ fontWeight: '700', color: C.ink }}>Songs, BGM or a video from your phone</Text>
        <Text style={{ color: C.inkSoft, marginTop: 4 }}>Crop the part you want. Videos become audio only. Only use music you own or have permission to share.</Text>
        <Btn icon="download" title={busy === 'upload' ? 'Uploading…' : src ? 'Pick another file' : 'Pick a file'} disabled={!!busy} onPress={pick} style={{ marginTop: 12 }} />
      </Card>
      {src ? (
        <Card style={{ marginTop: 10 }}>
          <Text style={{ fontWeight: '700', color: C.ink }} numberOfLines={1}>{src.video ? '🎬 ' : '🎵 '}{src.name}{src.sec ? ` · ${src.sec}s` : ''}</Text>
          {!src.video ? <View style={{ marginTop: 8 }}><AudioPlayer url={src.url} title="Original" durationSec={src.sec} /></View> : null}
          <View style={{ flexDirection: 'row', gap: 10, marginTop: 10 }}>
            <View style={{ flex: 1 }}><Field label="Start (s)" value={start} onChangeText={setStart} keyboardType="numeric" /></View>
            <View style={{ flex: 1 }}><Field label="End (s)" value={end} onChangeText={setEnd} keyboardType="numeric" /></View>
          </View>
          <Btn icon="check" title={busy === 'crop' ? 'Working…' : src.video ? 'Take the audio' : 'Crop'} disabled={!!busy} onPress={crop} />
        </Card>
      ) : null}
    </View>
  );
}
