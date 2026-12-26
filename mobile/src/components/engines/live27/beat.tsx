// Live engines: music and dance (owner 26 Dec 2026, all OFF; backend app/live27/craft.py, choir: app/engine_chat.py). They extend voice notes, the beat maker, the singing teacher's ear and the pose coach's camera.
// Heard is only what may be heard: a voice given for this one choir, a beat the phone makes itself, a song of the LoopVib library with its rights, or the person's own file. A microphone and a camera are looked at on the phone and forgotten.
import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { AppState, Platform, Pressable, Text, View } from 'react-native';
import * as DocumentPicker from 'expo-document-picker';
import { File } from 'expo-file-system';
import { encodeBase64 } from 'tweetnacl-util';
import { useChat, chat } from '../../../chat/useChat';
import { useVaultView } from '../../../chat/vault';
import { useVoiceRecorder, VoicePlayer } from '../../../chat/VoiceNote';
import { INKS } from '../../../engines/Beat';
import { beatToken, beatWav, copyBeat, lineToken, MOODS, parseEngine, relayToken, STEPS, type Beat, type BeatMood } from '../../../engines/core';
import { Eye, filesFor, whyWord, type EyeRef } from '../../../engines/Eye';
import { far, type Seen } from '../../../engines/eyeRules';
import { pitch } from '../../../engines/hear';
import { SendTo } from '../../../engines/SendTo';
import { canHear, cantHear, useEar } from '../../../engines/useEar';
import { call } from '../../../lib/api';
import { t as $t, useConfig, useFeature, useSwitch } from '../../../lib/config';
import { isLowEnd } from '../../../lib/deviceClass';
import { confirm } from '../../../lib/dialog';
import { startValues } from '../../../lib/liveEngines';
import { LINE_SEC, limbs, lineOf, placeOf, SOUND_MOST, soundText, untilChecked, voicesFor } from '../../../lib/live27/beatReal';
import { num } from '../../../lib/locale';
import { mediaUri } from '../../../lib/mediaUri';
import { useScreenFocused } from '../../../lib/oneSound';
import { opening } from '../../../lib/ownWindow';
import { onEvent } from '../../../lib/realtime';
import { stayAwake } from '../../../lib/stayAwake';
import { uploadMedia } from '../../../lib/uploads';
import { shownChat } from '../../../lib/vaultRules';
import { C, S, T } from '../../../theme/tokens';
import { ListLoading } from '../../ListStates';
import { askBack, MyVoices } from '../../MyVoices';
import { ReportFlag } from '../../ReportFlag';
import { SlideBar } from '../../SlideBar';
import { Btn, Chip, Field, Row } from '../../UI';
import { withVault } from '../../VaultGate';
import { LivePhoto } from '../LivePhoto';
import { Failed, small } from '../LiveReal';
import { LineArt } from './beatCards';
import type { EnginePage } from './page';
const K = 'app.components.engines.live27.beat.', wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: 6 } as const;
const words = (e: any) => (typeof e?.message === 'string' && e.message ? e.message : $t(K + 'failed', 'That did not work. Try again.'));
const Note = ({ children }: { children: React.ReactNode }) => <Text style={[T.small, { color: C.inkSoft }]}>{children}</Text>;
const Said = ({ children }: { children: string }) => (children ? <Text style={T.small} accessibilityLiveRegion="polite">{children}</Text> : null);

// ---- a sound as text for the page
class TooBig extends Error { constructor() { super($t(K + 'too_big', 'This sound is too long for here. Choose one of up to about three minutes.')); } }
/** Reads a sound of our own server or of this phone. What was fetched for it is deleted again. */
async function asSound(uri: string, mime?: string | null, most = SOUND_MOST): Promise<string> {
  if (Platform.OS === 'web') { const r = await fetch(uri); if (!r.ok) throw new Error(); const b = await r.blob(); if (b.size > most) throw new TooBig();
    const t = await new Promise<string>((ok, no) => { const f = new (globalThis as any).FileReader(); f.onload = () => ok(f.result); f.onerror = no; f.readAsDataURL(b); }); return soundText(t.slice(t.indexOf(',') + 1), mime || b.type); }
  const F: any = await import('expo-file-system/legacy'), mine = !uri.startsWith('http'), at = mine ? uri : `${F.cacheDirectory}song-${Date.now()}-${Math.floor(Math.random() * 1e6)}`;
  try { let kind = mime; if (!mine) { const r = await F.downloadAsync(uri, at); if (r.status !== 200) throw new Error(); kind ??= r.mimeType; } const i = await F.getInfoAsync(at); if (!i.exists) throw new Error(); if ((i.size ?? 0) > most) throw new TooBig(); return soundText(await F.readAsStringAsync(at, { encoding: 'base64' }), kind); }
  finally { if (!mine) F.deleteAsync(at, { idempotent: true }).catch(() => {}); }
}
type Song = { sound: string; title: string; by: string };
type Lib = { id: string; title: string; artist?: string | null; url: string; durationSec?: number | null };
/** The three places a sound may come from. */
function SongPick({ onPick, first }: { onPick: (s: Song) => void; first: string }) {
  const lib = useFeature('sounds'), [open, setOpen] = useState(false), [q, setQ] = useState(''), [songs, setSongs] = useState<Lib[] | null>(null), [busy, setBusy] = useState(false), [err, setErr] = useState(''), here = useRef(true); useEffect(() => { here.current = true; return () => { here.current = false; }; }, []);
  useEffect(() => { if (!open || !lib) return; let on = true; const t = setTimeout(() => { call<{ items: Lib[] }>('GET', `/sounds${q.trim() ? `?q=${encodeURIComponent(q.trim())}` : ''}`).then(r => { if (on) { setSongs(r.items); setErr(''); } }).catch(e => { if (on) setErr(words(e)); }); }, q ? 350 : 0); return () => { on = false; clearTimeout(t); }; }, [open, q, lib]);
  const get = async (f: () => Promise<Song | null>) => { if (busy) return; setBusy(true); setErr(''); try { const s = await f(); if (s && here.current) { onPick(s); setOpen(false); } } catch (e: any) { if (here.current) setErr(e?.message ? words(e) : $t(K + 'no_open', 'This sound could not be opened. Try another one.')); } finally { if (here.current) setBusy(false); } };
  const file = () => get(async () => { const r = await (opening(), DocumentPicker).getDocumentAsync({ type: 'audio/*', copyToCacheDirectory: true }), a = r.canceled ? null : r.assets?.[0]; return a ? { sound: await asSound(a.uri, a.mimeType), title: (a.name ?? '').replace(/\.\w{1,5}$/, '').slice(0, 80) || $t(K + 'my_sound', 'My sound'), by: '' } : null; });
  const beats: [BeatMood, string][] = [['happy', $t(K + 'happy', 'Happy beat')], ['calm', $t(K + 'calm', 'Calm beat')], ['festival', $t(K + 'festival', 'Festival beat')]];
  return <View style={{ gap: S.sm }}><Text style={T.h3}>{first}</Text><View style={wrap}>{beats.map(([m, title]) => <Chip key={m} icon="music" label={title} active={false} onPress={() => void get(async () => ({ sound: soundText(encodeBase64(beatWav(MOODS[m])), 'audio/wav'), title, by: '' }))} />)}</View>
    <View style={wrap}>{lib ? <Btn small kind="ghost" icon="search" title={$t(K + 'library', 'LoopVib library')} disabled={busy} onPress={() => setOpen(x => !x)} /> : null}<Btn small kind="ghost" icon="music" title={$t(K + 'own_file', 'A sound of my own')} disabled={busy} onPress={() => void file()} /></View>
    {open && lib ? <View style={{ gap: S.sm }}><Field label={$t(K + 'find', 'Find a song')} value={q} maxLength={60} onChangeText={setQ} />{!songs ? err ? null : <ListLoading /> : songs.length ? songs.slice(0, 12).map(x => <Row key={x.id} icon="music" title={x.title} sub={x.artist ?? undefined} onPress={busy ? undefined : () => void get(async () => ({ sound: await asSound(mediaUri(x.url)!), title: x.title.slice(0, 80), by: (x.artist ?? '').slice(0, 80) }))} />) : <Text style={T.small}>{$t(K + 'no_song', 'No song found.')}</Text>}</View> : null}
    {busy ? <Said>{$t(K + 'fetching', 'Getting the sound…')}</Said> : null}<Said>{err}</Said><Note>{$t(K + 'own_why', 'Choose only a sound you made or may use. It stays on this phone.')}</Note></View>;
}
function ScratchDeck({ navigation }: any) {
  const [s, setS] = useState<Song | null>(null), [n, setN] = useState(0), pick = (x: Song) => { setS(x); setN(i => i + 1); };
  return <View style={{ gap: S.md }}>{s ? <><LivePhoto key={n} engine="scratchDeck" navigation={navigation} real={{ data: s }} /><Note>{$t(K + 'deck_how', 'Switch the sound on. Hold the record to stop it, turn it back to pull the sound back, and let go to play.')}</Note></> : <Text style={T.small}>{$t(K + 'deck_none', 'There is no record on the deck yet. Choose a sound and it starts to turn.')}</Text>}
    <SongPick first={s ? $t(K + 'other_song', 'Another sound') : $t(K + 'choose_song', 'Choose a sound')} onPick={pick} /></View>;
}
function BassRoom({ navigation }: any) {
  const [s, setS] = useState<Song | null>(null), [n, setN] = useState(0);
  return <View style={{ gap: S.md }}><LivePhoto key={n} engine="bassRoom" navigation={navigation} real={s ? { data: s } : undefined} />{s ? <Btn kind="ghost" title={$t(K + 'no_song_btn', 'Only the plain beat')} onPress={() => { setS(null); setN(i => i + 1); }} /> : null}
    <SongPick first={$t(K + 'with_song', 'With a sound of your choice')} onPick={x => { setS(x); setN(i => i + 1); }} /></View>;
}

// ---- crowd choir
type Voice = { id: string; /** the recording itself, for a report */ clip: string; name: string; avatar?: string | null; mine: boolean; sec?: number | null; url: string };
type Choir = { items: Voice[]; /** whom I don't want to hear */ hidden?: { id: string; name: string }[]; most: number; sec: number; mayRemove: boolean };
type Ready = { voices: { id: string; name: string; mine: boolean; sound: string; pic: number }[]; album?: string[] };
type Take = { uri: string; durationSec: number; /** where it was uploaded to */ url?: string; given?: boolean };
/** The recording is gone from this phone; one that was uploaded but not given is gone from our server too. */
function dropTake(c: Take) { try { if (Platform.OS === 'web') (globalThis as any).URL?.revokeObjectURL?.(c.uri); else new File(c.uri).delete(); } catch { /* gone already */ } if (c.url && !c.given) call('POST', '/me/choir/drop', { mediaUrl: c.url }).catch(() => {}); }
/** The chats I could open a choir in; a hidden chat is never in the list. */
function ChoirChats({ navigation }: any) {
  const convs = useChat(s => s.convs), vault = useVaultView(), [all, setAll] = useState(false); useEffect(() => { chat.ensure(); }, []); const l = convs.filter(c => shownChat(vault, c.id) && !c.request && !c.archived);
  return <View style={{ gap: S.sm }}><Text style={T.small}>{l.length ? $t(K + 'choir_which', 'A choir belongs to one chat. Choose the chat:') : $t(K + 'choir_no_chat', 'A choir belongs to a chat, and you have none yet. Start one in Hush first.')}</Text>
    {l.slice(0, all ? 200 : 8).map(c => <Row key={c.id} icon={c.group ? 'users' : 'chat'} title={c.title} onPress={() => navigation.push('Engines', { kind: 'crowdChoir', convId: c.id })} />)}{!all && l.length > 8 ? <Btn small kind="ghost" title={$t(K + 'more_chats', 'More chats')} onPress={() => setAll(true)} /> : null}<MyVoices /></View>;
}
// These three can show or send into one chat, so the cover of a locked chat comes first.
export const CrowdChoir = withVault('CrowdChoir', CrowdChoirScreen);
function CrowdChoirScreen({ navigation, route }: any) { const id = route?.params?.convId as string | undefined; return id ? <ChoirOf key={id} id={id} navigation={navigation} /> : <ChoirChats navigation={navigation} />; }
function ChoirOf({ id, navigation }: { id: string; navigation: any }) {
  const [d, setD] = useState<Choir | null>(null), [err, setErr] = useState(''), [said, setSaid] = useState(''), [ready, setReady] = useState<Ready | null>(null), [clip, setClip0] = useState<Take | null>(null), [busy, setBusy] = useState(false), kept = useRef<Record<string, string>>({}), here = useRef(true), take = useRef<Take | null>(null), sending = useRef(false);
  /** Another recording, or none: the one before is deleted on this phone. */
  const setClip = (c: Take | null) => { const was = take.current; take.current = c; if (was && was.uri !== c?.uri) dropTake(was); if (here.current) setClip0(c); };
  useEffect(() => () => { if (!sending.current) { const was = take.current; take.current = null; if (was) dropTake(was); } }, []);      // left the page: nothing stays behind; while it is on its way, act() does it
  const load = useCallback(() => call<Choir>('GET', `/conv/${encodeURIComponent(id)}/choir`).then(r => { if (here.current) { setD(r); setErr(''); } }).catch(e => { if (here.current) { setD(null); setReady(null); setErr(words(e)); } }), [id]);
  useEffect(() => { here.current = true; void load(); const off = onEvent('choir.changed', e => { if (e.convId === id) void load(); }); return () => { here.current = false; off(); }; }, [id, load]);
  const key = d ? d.items.map(v => v.url.split('?')[0]).join() : '';      // the ends of the links change, the sounds don't
  useEffect(() => { if (!d) return; let on = true; (async () => {
    const l = d.items, got = await Promise.all(l.map(async v => { const at = v.url.split('?')[0]; const sound = kept.current[at] ?? await asSound(mediaUri(v.url)!, null, 370_000).catch(() => ''); if (sound) kept.current[at] = sound; const face = v.avatar ? await small(mediaUri(v.avatar)!, 120).catch(() => '') : ''; return { v, sound, face }; }));
    const now = new Set(l.map(v => v.url.split('?')[0])); for (const k of Object.keys(kept.current)) if (!now.has(k)) delete kept.current[k];      // taken back: gone here too
    if (!on) return; const has = got.filter(x => x.sound), faces = has.filter(x => x.face), album = faces.length > 1 ? faces.map(x => x.face) : undefined;
    setReady({ voices: voicesFor(has.map(x => ({ id: x.v.id, name: x.v.name.slice(0, 40), mine: x.v.mine, sound: x.sound, pic: album && x.face ? faces.indexOf(x) : -1 }))), album }); })(); return () => { on = false; }; }, [key]);
  const rec = useVoiceRecorder(f => { setClip({ uri: f.uri, durationSec: f.durationSec }); setSaid(''); }, setSaid, d?.sec ?? 6), mine = d?.items.find(v => v.mine);
  const act = async (f: () => Promise<unknown>, ok: string) => { if (busy) return; setBusy(true); setSaid(''); sending.current = true; try { await f(); if (here.current) setSaid(ok); await load(); } catch (e) { if (here.current) setSaid(words(e)); } finally { sending.current = false; if (here.current) setBusy(false); else setClip(null); } };
  /** One upload for one recording, however often it is tapped. While our server still looks at the file the page waits by itself. */
  const give = () => act(async () => { const c = take.current!; c.url ??= (await uploadMedia(c.uri, 'audio/m4a', 'choir.m4a')).url; await untilChecked(() => call('PUT', `/conv/${encodeURIComponent(id)}/choir`, { mediaUrl: c.url, yes: true }), () => { if (here.current) setSaid($t(K + 'checking', 'Your recording is being checked. This page waits for it…')); }, () => here.current); c.given = true; setClip(null); }, $t(K + 'gave', 'Your voice sings in this choir now.'));
  const hide = (who: string, on: boolean) => act(() => call('PUT', `/conv/${encodeURIComponent(id)}/choir/${encodeURIComponent(who)}/hide`, { on }), on ? $t(K + 'hid', 'You do not hear this voice any more. Only you see that.') : $t(K + 'unhid', 'You hear this voice again.'));
  const back = async (v: Voice) => { if (v.mine ? await askBack() : await confirm({ title: $t(K + 'remove_q', 'Take this voice out?'), message: $t(K + 'back_w', 'The recording is deleted for everybody.'), ok: $t(K + 'remove', 'Take it out'), destructive: true })) void act(() => call('DELETE', `/conv/${encodeURIComponent(id)}/choir/${encodeURIComponent(v.mine ? 'me' : v.id)}`), $t(K + 'is_gone', 'It is gone for everybody.')); };
  if (err) return <View style={{ gap: S.md }}><Failed text={err} again={() => void load()} /><Btn kind="ghost" title={$t(K + 'choir_other', 'Choose another chat')} onPress={() => navigation.push('Engines', { kind: 'crowdChoir' })} /><MyVoices /></View>;
  if (!d) return <ListLoading />; const voices = ready?.voices ?? [], full = !mine && d.items.length >= d.most;
  return <View style={{ gap: S.md }}>
    {rec.on ? null : voices.length ? <LivePhoto key={voices.map(v => v.id + v.sound.length).join()} engine="crowdChoir" navigation={navigation} real={{ look: true, data: { voices }, ...(ready?.album ? { album: ready.album } : {}) }} /> : d.items.length ? ready ? <Text style={T.small}>{$t(K + 'choir_no_open', 'The voices could not be opened. Check your connection and open this page again.')}</Text> : <ListLoading /> : <Text style={T.small}>{$t(K + 'choir_none', 'Nobody has given a voice yet. Hold one note for a few seconds, and you are the first.')}</Text>}
    {clip ? <View style={{ gap: S.sm }}><VoicePlayer uri={clip.uri} me={false} durationSec={clip.durationSec} /><Text style={T.body}>{$t(K + 'yes_w', 'Everybody in this chat can hear it here, together with the others. It is used only for this choir. You can take it back at any time, and then it is deleted for everybody.')}</Text>
        <Btn title={$t(K + 'yes', 'Yes, give my voice')} disabled={busy} onPress={() => void give()} /><Btn kind="ghost" title={$t(K + 'drop', 'No, delete it')} disabled={busy} onPress={() => setClip(null)} /></View>
      : full ? <Text style={T.small}>{$t(K + 'choir_full', 'This choir is full.')}</Text> : <Btn icon="mic" kind={mine ? 'ghost' : undefined} title={rec.on ? $t(K + 'rec_stop', 'Stop') : mine ? $t(K + 'rec_new', 'Sing it again') : $t(K + 'rec', 'Give my voice')} disabled={busy} onPress={() => { setSaid(''); if (rec.on) rec.stop(true); else rec.start(); }} />}
    {rec.on ? <Said>{$t(K + 'rec_now', 'Hold one note, up to {n} seconds').replace('{n}', String(d.sec))}</Said> : null}<Said>{said}</Said>
    <View>{d.items.map(v => <Row key={v.id} icon="mic" title={v.mine ? $t(K + 'you', 'You') : v.name} right={<ReportFlag type="choir" id={v.clip} mine={v.mine}>{v.mine || d.mayRemove ? <Btn small kind="ghost" title={v.mine ? $t(K + 'back', 'Take it back') : $t(K + 'remove', 'Take it out')} disabled={busy} onPress={() => void back(v)} /> : <Btn small kind="ghost" title={$t(K + 'hide', 'Hide for me')} disabled={busy} onPress={() => void hide(v.id, true)} />}</ReportFlag>} />)}
      {(d.hidden ?? []).map(v => <Row key={v.id} icon="mic" title={v.name} sub={$t(K + 'hidden', 'Hidden for you')} right={<Btn small kind="ghost" title={$t(K + 'unhide', 'Hear again')} disabled={busy} onPress={() => void hide(v.id, false)} />} />)}</View>
    <Note>{$t(K + 'choir_n', '{n} of {m} voices').replace('{n}', String(d.items.length)).replace('{m}', String(d.most))}</Note></View>;
}

// ---- dance trail
/** Finger first. With the camera the same page as in the pose coach looks, and only where the hands and feet are comes here. */
function DanceTrail({ navigation }: any) {
  const [on, setOn] = useState(false), [size, setSize] = useState<number | null>(null), [l, setL] = useState<[number, number][] | null>(null), [ready, setReady] = useState(false), [load, setLoad] = useState<number | null>(null), [no, setNo] = useState(''), eye = useRef<EyeRef>(null), last = useRef(0), here = useScreenFocused(), weak = isLowEnd();
  useEffect(() => { let live = true; void filesFor('poses').then(x => { if (live) setSize(x); }); return () => { live = false; }; }, []); useEffect(() => { if (!here) setOn(false); }, [here]);
  useEffect(() => { if (!on) return; stayAwake(true, 'dance'); const t = setTimeout(() => setOn(false), 10 * 60_000), a = AppState.addEventListener('change', x => { if (x === 'background') setOn(false); }); return () => { stayAwake(false, 'dance'); clearTimeout(t); a.remove(); }; }, [on]);
  const seen = (m: Seen) => { if (m.t === 'load') setLoad(far(m.a, m.b)); else if (m.t === 'ready') setReady(true); else if (m.t === 'no') { setOn(false); setNo(whyWord(m.why)); } else if (m.t === 'pose') { const now = Date.now(); if (now - last.current < 60) return; last.current = now; setL(limbs(m.p)); } };
  const start = () => { setNo(''); setL(null); setReady(false); setLoad(null); setOn(true); };
  return <View style={{ gap: S.md }}><LivePhoto key={on ? 'cam' : 'hand'} engine="danceTrail" navigation={navigation} real={on ? { data: { limbs: l } } : undefined} />
    {on ? <><View style={{ width: 132, height: 176, borderRadius: 16, overflow: 'hidden', backgroundColor: '#000', alignSelf: 'center' }}><Eye ref={eye} look="pose" onSeen={seen} label={$t(K + 'you_cam', 'You, seen by the camera')} style={{ flex: 1 }} /></View>{ready ? null : <Said>{load === null ? $t(K + 'cam_opens', 'Opening the camera…') : $t(K + 'cam_loads', 'Loading {n}%').replace('{n}', String(load))}</Said>}
        <Btn title={$t(K + 'cam_stop', 'Stop the camera')} onPress={() => setOn(false)} /></>
      : <>{weak ? <Note>{$t(K + 'cam_weak', 'Dancing with the camera needs a stronger phone. Your finger works here.')}</Note> : size === null ? null : size > 0 ? <><Btn icon="camera" title={$t(K + 'cam', 'Dance in front of the camera')} onPress={start} /><Note>{$t(K + 'cam_once', 'Lean the phone on something and step back. The first time it loads {n} MB.').replace('{n}', num(size))}</Note></> : <Note>{size < 0 ? whyWord('offline') : $t(K + 'cam_wait', 'Dancing with the camera is not ready yet. Your finger works now.')}</Note>}</>}
    <Said>{no}</Said><Note>{$t(K + 'cam_why', 'The camera picture stays on this phone. It is not kept and not sent.')}</Note></View>;
}

// ---- beat relay
const trackNames = () => [$t(K + 'drum', 'Drum'), $t(K + 'tabla', 'Tabla'), $t(K + 'shaker', 'Shaker'), $t(K + 'flute', 'Flute')], EMPTY = (bpm: number): Beat => ({ bpm, grid: [0, 1, 2, 3].map(() => Array<boolean>(STEPS).fill(false)) });
export const BeatRelay = withVault('BeatRelay', BeatRelayScreen);
function BeatRelayScreen({ navigation, route }: any) {
  const p = route?.params ?? {}, convId = p.convId as string | undefined, got = useMemo(() => { const c = parseEngine(p.relay); return c?.t === 'relay' ? c : null; }, [p.relay]), sent = useConfig(c => (c.cfg.defaults as any)?.social), maker = useSwitch('beatMaker');
  const [beat, setBeat] = useState<Beat>(() => (got ? copyBeat(got.beat) : EMPTY(Number(startValues('beatRelay', sent).s)))), [waits, setWaits] = useState(!!got && p.mine === true), [pick, setPick] = useState(false), [busy, setBusy] = useState(false), [said, setSaid] = useState('');
  const done = got?.done ?? 0, turn = waits || done > 3 ? -1 : done, names = trackNames(), has = turn >= 0 && beat.grid[turn].some(Boolean), flip = (k: number) => { if (turn < 0 || k < 0 || k >= STEPS) return; setPick(false); setBeat(b => { const n = copyBeat(b); n.grid[turn][k] = !n.grid[turn][k]; return n; }); };
  const token = has ? relayToken(beat, turn + 1) : '', send = async () => { if (busy || !token) return; if (!convId) return setPick(x => !x); setBusy(true); setSaid(''); try { await chat.sendWords(convId, token); navigation.goBack(); } catch (e) { setSaid(words(e)); setBusy(false); } };
  return <View style={{ gap: S.md }}><LivePhoto engine="beatRelay" navigation={navigation} bare real={{ look: true, data: { grid: beat.grid, bpm: beat.bpm, turn, done } }} onAct={(n, v) => { if (n === 'step' && typeof v === 'number') flip(v); }} />
    {turn >= 0 ? <><Text style={T.h3}>{$t(K + 'your_layer', 'Your layer: {name}').replace('{name}', names[turn])}</Text><View style={{ flexDirection: 'row', gap: 4 }}>{beat.grid[turn].map((x, k) => <Pressable key={k} accessibilityRole="switch" accessibilityState={{ checked: x }} accessibilityLabel={$t(K + 'square', '{sound}, step {n}').replace('{sound}', names[turn]).replace('{n}', String(k + 1))} onPress={() => flip(k)} style={{ flex: 1, height: 48, borderRadius: 10, borderWidth: 1, borderColor: x ? INKS[turn] : C.line, backgroundColor: x ? INKS[turn] : C.violetSoft }} />)}</View>
        {done === 0 ? <SlideBar label={$t(K + 'speed', 'Beats a minute')} min={70} max={140} step={2} unit="" value={beat.bpm} onChange={bpm => { setPick(false); setBeat(b => ({ ...copyBeat(b), bpm: Math.round(bpm) })); }} /> : null}
        <Btn icon="send" title={done > 2 ? $t(K + 'finish', 'Send the finished track') : $t(K + 'pass', 'Pass it on')} disabled={!has || busy} onPress={() => void send()} />{has ? null : <Note>{$t(K + 'tap_first', 'Tap a few steps first.')}</Note>}
        {pick && token ? <SendTo words={token} onDone={to => { setPick(false); setWaits(true); setSaid(to); }} /> : null}</>
      : <><Text style={T.body}>{done > 3 ? $t(K + 'all_four', 'All four layers are there.') : $t(K + 'waits', 'You passed it on. Now a friend adds the next layer.')}</Text>{done > 3 && maker ? <Btn kind="ghost" icon="music" title={$t(K + 'to_maker', 'Open it in the beat maker')} onPress={() => navigation.navigate('BeatMaker', { ...(convId ? { convId } : {}), beat: beatToken(beat) })} /> : null}
        <Btn kind="ghost" title={$t(K + 'new_track', 'Start a new track')} onPress={() => navigation.push('Engines', { kind: 'beatRelay', ...(convId ? { convId } : {}) })} /></>}
    <Said>{said}</Said><Note>{$t(K + 'relay_why', 'The phone makes every sound itself. The track travels inside the message.')}</Note></View>;
}

// ---- duet line
const useMic: typeof useEar = canHear ? useEar : () => ({ on: false, start: async () => false, stop: () => {}, said: '' });      // the same one for as long as the app runs
/** Sings for twelve seconds; what stays is a list of heights. */
function SingLine({ onLine }: { onLine: (l: number[]) => void }) {
  const heard = useRef<{ at: number; hz: number }[]>([]), from = useRef(0), [left, setLeft] = useState(LINE_SEC), [said, setSaid] = useState(''), over = useRef(false);
  const end = () => { if (over.current) return; over.current = true; mic.stop(); const l = lineOf(heard.current); heard.current = []; if (l) onLine(l); else setSaid($t(K + 'too_little', 'Too little was heard. Come nearer to the phone and sing again.')); };
  const mic = useMic(1024, 1024, x => { const at = (Date.now() - from.current) / 1000; if (over.current) return; if (at >= LINE_SEC) return end(); const f = pitch(x); if (f && f.sure > 0.6) heard.current.push({ at, hz: f.f }); setLeft(Math.ceil(LINE_SEC - at)); });
  const start = async () => { setSaid(''); heard.current = []; over.current = false; from.current = Date.now(); setLeft(LINE_SEC); if (await mic.start()) from.current = Date.now(); };
  if (!canHear) return <Text style={T.small}>{cantHear()}</Text>;
  return <View style={{ gap: S.sm }}>{mic.on ? <Text accessibilityLiveRegion="polite" style={T.h3}>{$t(K + 'sing_now', 'Sing now: {n} s').replace('{n}', String(left))}</Text> : null}<Btn icon="mic" title={mic.on ? $t(K + 'sing_end', 'I am done') : $t(K + 'sing', 'Sing a line')} onPress={() => (mic.on ? end() : void start())} /><Said>{said || mic.said}</Said></View>;
}
export const DuetLine = withVault('DuetLine', DuetLineScreen);
function DuetLineScreen({ navigation, route }: any) {
  const p = route?.params ?? {}, convId = p.convId as string | undefined, got = useMemo(() => { const c = parseEngine(p.line); return c?.t === 'line' ? c.line : null; }, [p.line]), [mine, setMine] = useState<number[] | null>(null), [busy, setBusy] = useState(false), [said, setSaid] = useState(''), [pick, setPick] = useState(false), [again, setAgain] = useState(false);
  const line = mine ?? got, send = async () => { if (busy || !mine) return; if (!convId) return setPick(x => !x); setBusy(true); setSaid(''); try { await chat.sendWords(convId, lineToken(mine)); navigation.goBack(); } catch (e) { setSaid(words(e)); setBusy(false); } };
  return <View style={{ gap: S.md }}>
    {line ? <Follow key={line.join()} line={line} name={mine ? '' : String(p.from ?? '').trim().split(/\s+/)[0].slice(0, 40)} navigation={navigation} /> : <Text style={T.small}>{$t(K + 'duet_none', 'Sing for a few seconds. Only the line of your notes goes to your friend, who sings along with it.')}</Text>}
    {mine ? <><LineArt line={mine} color={C.violet} w={280} h={64} /><Btn icon="send" title={$t(K + 'duet_send', 'Send the line')} disabled={busy} onPress={() => void send()} />{pick ? <SendTo words={lineToken(mine)} onDone={to => { setPick(false); setSaid(to); }} /> : null}</> : null}
    {line && !again ? <Btn kind="ghost" icon="mic" title={mine ? $t(K + 'sing_again', 'Sing it again') : $t(K + 'sing_back', 'Sing a line back')} onPress={() => setAgain(true)} /> : <SingLine key={again ? 'again' : 'first'} onLine={l => { setMine(l); setAgain(false); setSaid(''); }} />}
    <Said>{said}</Said><Note>{$t(K + 'duet_why', 'Your voice is not recorded and not sent. The phone hears only how high you sing.')}</Note></View>;
}
/** Along the line with a finger, or with the voice: then the page is told where the voice stands. */
function Follow({ line, name, navigation }: { line: number[]; name: string; navigation: any }) {
  const [at, setAt] = useState<number | null>(null), [part, setPart] = useState<number | null>(null), from = useRef(0), quiet = useRef(0);
  const mic = useMic(1024, 1024, x => { const f = pitch(x), sec = (Date.now() - from.current) / 1000 - 1.2; if (f && f.sure > 0.6) { quiet.current = 0; setAt(Math.round(placeOf(line, f.f, sec) * 200) / 200); } else if (++quiet.current > 3) setAt(null); if (sec > LINE_SEC + 6) mic.stop(); });      // the page counts 1.2 s in
  useEffect(() => { if (mic.on) { from.current = Date.now(); setPart(null); } else setAt(null); }, [mic.on]);
  return <View style={{ gap: S.sm }}><LivePhoto engine="duetLine" navigation={navigation} at={at} real={{ look: true, data: { line, name, mic: mic.on } }} onAct={(n, v) => { if (n === 'done' && typeof v === 'number') { setPart(v); mic.stop(); } }} />
    {part === null ? null : <Said>{$t(K + 'duet_part', 'You were on the line for {n}% of the time.').replace('{n}', String(part))}</Said>}
    {canHear ? <Btn icon="mic" title={mic.on ? $t(K + 'mic_stop', 'Stop') : $t(K + 'mic_sing', 'Sing along')} onPress={() => (mic.on ? mic.stop() : void mic.start())} /> : <Note>{$t(K + 'duet_finger', 'Here you follow it with a finger.')}</Note>}<Said>{mic.said}</Said></View>;
}

export const beatPages = (): EnginePage[] => [
  { key: 'crowdChoir', title: $t(K + 'crowdChoir', 'Crowd choir'), sub: $t(K + 'crowdChoir_sub', 'The voices of a chat sing together'), icon: 'users', page: CrowdChoir },
  { key: 'danceTrail', title: $t(K + 'danceTrail', 'Dance trail'), sub: $t(K + 'danceTrail_sub', 'Hands and feet leave light behind'), icon: 'spark', page: DanceTrail },
  { key: 'beatRelay', title: $t(K + 'beatRelay', 'Beat relay'), sub: $t(K + 'beatRelay_sub', 'Add one layer and pass it on'), icon: 'music', page: BeatRelay },
  { key: 'scratchDeck', title: $t(K + 'scratchDeck', 'Scratch deck'), sub: $t(K + 'scratchDeck_sub', 'A record you hold, push and pull'), icon: 'music', page: ScratchDeck },
  { key: 'bassRoom', title: $t(K + 'bassRoom', 'Bass room'), sub: $t(K + 'bassRoom_sub', 'Metal that jumps to the low notes'), icon: 'spark', page: BassRoom },
  { key: 'duetLine', title: $t(K + 'duetLine', 'Duet line'), sub: $t(K + 'duetLine_sub', 'Follow a friend\'s singing'), icon: 'mic', page: DuetLine },
];
