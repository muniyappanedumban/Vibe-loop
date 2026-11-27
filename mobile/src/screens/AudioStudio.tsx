// Audio Studio (Soundboard): record with the mic or browse the sound library.
//  Record → preview → save as your own sound (POST /sounds) and/or post it as an audio Drop (POST /posts kind "audio").
//  Library → trending this week (GET /sounds/trending) + most used / search (GET /sounds) → preview → "Use this sound" (picked sound is attached to your next post).
// Admin switches: features.sounds (library + saving), features.audioPosts (audio Drops), limits.soundMaxSec.
import React, { useEffect, useRef, useState } from 'react';
import { View, Text, Pressable, ActivityIndicator } from 'react-native';
import { useAudioRecorder, RecordingPresets, AudioModule, setAudioModeAsync, useAudioRecorderState } from 'expo-audio';
import { C } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Field, useToast } from '../components/UI';
import { Icon } from '../components/Icon';
import { AudioPlayer } from '../components/AudioPlayer';
import { call } from '../lib/api';
import { feature, useLimit, LimitKey } from '../lib/config';
import { uploadMedia } from '../lib/uploads';
import { useSoundPick, PickedSound } from '../store/useSoundPick';

type Sound = PickedSound & { genre: string; source: 'library' | 'original'; uses: number; by?: { handle: string } | null; usesInWindow?: number; trend?: 'new' | 'up' | 'steady' | 'down' };
const TREND: Record<string, string> = { new: 'New', up: '▲ Rising', steady: 'Steady', down: '▼ Cooling' };

export function AudioStudio() {
  const [tab, setTab] = useState<'record' | 'library'>(feature('sounds') ? 'library' : 'record');
  const { toast, show } = useToast();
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
        </View>
        {tab === 'library' ? <Library show={show} /> : <Recorder show={show} />}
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
          <Pressable onPress={() => setOpen(open === key ? null : key)} accessibilityRole="button" style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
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
    </View>
  );
}

function Recorder({ show }: { show: (m: string, k?: 'ok' | 'err') => void }) {
  const rec = useAudioRecorder(RecordingPresets.HIGH_QUALITY); const state = useAudioRecorderState(rec, 250);
  const maxSec = useLimit('soundMaxSec' as LimitKey, 300);
  const [clip, setClip] = useState<{ uri: string; sec: number } | null>(null);
  const [title, setTitle] = useState(''); const [caption, setCaption] = useState(''); const [busy, setBusy] = useState<string | null>(null);
  const start = async () => {
    try {
      const p = await AudioModule.requestRecordingPermissionsAsync(); if (!p.granted) return show('Microphone permission is off', 'err');
      await setAudioModeAsync({ allowsRecording: true, playsInSilentMode: true }); await rec.prepareToRecordAsync(); rec.record(); setClip(null);
    } catch (e: any) { show(e?.message ?? 'Could not start recording', 'err'); }
  };
  const stop = async () => {
    try { await rec.stop(); await setAudioModeAsync({ allowsRecording: false, playsInSilentMode: true });
      const sec = Math.round((state.durationMillis || 0) / 1000);
      if (!rec.uri || sec < 1) return show('Record at least a second', 'err');
      setClip({ uri: rec.uri, sec: Math.min(sec, maxSec) });
    } catch (e: any) { show(e?.message ?? 'Recording failed', 'err'); }
  };
  useEffect(() => { if (state.isRecording && (state.durationMillis || 0) / 1000 >= maxSec) stop(); }, [state.durationMillis]);  // admin limit
  const upload = async () => (await uploadMedia(clip!.uri, 'audio/mp4', `sound-${Date.now()}.m4a`)).url;
  const saveSound = async () => {
    if (!title.trim()) return show('Give your sound a name', 'err');
    setBusy('sound');
    try { const url = await upload(); const s = await call<Sound>('POST', '/sounds', { mediaUrl: url, title: title.trim() });
      useSoundPick.getState().set({ id: s.id, title: s.title, artist: s.artist, url: s.url, durationSec: s.durationSec });
      show('Saved to the sound library'); }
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
