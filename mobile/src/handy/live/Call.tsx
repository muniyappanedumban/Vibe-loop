// Help on a call (owner's yes, 26 Dec 2026; every one OFF). Everything is measured on this phone from the call's own numbers; no sound is kept or sent. The other phone is
// told only two small things, and only while the answer is on: "still here" and "I have so many minutes".
import React, { useEffect, useRef, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { createAudioPlayer } from 'expo-audio';
import { SPEAKING } from '../../chat/speakerRule';
import { onEvent } from '../../lib/realtime';
import { t as $t } from '../../lib/config';
import { flash } from '../../lib/flash';
import { S, T } from '../../theme/tokens';
import { goodbyeAt, lineScore, lineStep, stillThere, talkShare } from '../lib/core';
import { handyNum, useHandy } from '../store';
import { Strip } from './Strip';

const K = 'app.handy.live.', STEP = 800, ASK = 60;
const fill = (s: string, v: Record<string, string | number>) => s.replace(/\{(\w+)\}/g, (_, k: string) => String(v[k] ?? ''));
const soft = () => { try { const p = createAudioPlayer(require('../../../assets/sounds/point.wav')); p.volume = 0.35; p.play(); setTimeout(() => { try { p.remove(); } catch {} }, 4000); } catch { /* a sound never stops a call */ } };
const Place = ({ bottom, children }: { bottom: number; children: React.ReactNode }) => <View pointerEvents="box-none" style={{ position: 'absolute', left: S.md, right: S.md, bottom, zIndex: 4 }}>{children}</View>;

/** Everybody on mute for so many minutes: is the call still wanted? Nobody answers for a minute: the call ends. */
function useStill(live: boolean, muted: number, people: number, busy: boolean, onEnd: () => void) {
  const on = useHandy('call-both-on-mute'); const quiet = useRef(0), out = useRef(onEnd); out.current = onEnd; const [left, setLeft] = useState<number | null>(null); const all = live && on && !busy && people > 1 && muted >= people;
  useEffect(() => { quiet.current = 0; setLeft(null); if (!all) return; const need = handyNum('call-both-on-mute', 3) * 60, t = setInterval(() => { quiet.current++; if (stillThere(quiet.current, muted, people, need)) setLeft(x => (x === null ? ASK : Math.max(0, x - 1))); }, 1000); return () => clearInterval(t); }, [all, muted, people]);
  useEffect(() => { if (left === 0) out.current(); }, [left]); return { left, here: () => { quiet.current = 0; setLeft(null); } };
}
const Still = ({ left, here, end, navigation }: { left: number; here: () => void; end: () => void; navigation?: any }) => <Strip dark id="call-both-on-mute" icon="wave" navigation={navigation} onClose={here} big={$t(K + 'still', 'Everybody is on mute')} sub={fill($t(K + 'still_words', 'Is the call still wanted? Without an answer it ends in {n} seconds.'), { n: left })}
  acts={[{ label: $t(K + 'still_here', 'Still here'), main: true, on: here }, { label: $t(K + 'end_call', 'End the call'), on: end }]} />;
/** After the call, for a few seconds: who spoke how much. Only this person sees it, and it is not kept. */
function tellShares(q: [string, number][], seconds: number) { const r = talkShare(q); if (seconds < 60 || r.all < 20) return; const list = r.list.map(x => `${x[0]} ${Math.round(x[1] * 100)}%`).join(', '); flash(`${$t(K + 'spoke', 'Who spoke')}: ${list}.${r.least ? ` ${fill($t(K + 'ask_next', 'Next time, ask {name} a question.'), { name: r.least })}` : ''}`, 'ok', () => {}, $t(K + 'ok', 'OK')); }

/** Seconds spoken in the call that is on. Kept outside the page, because the page is drawn anew when the call is made small; told once, when the call is over. */
let spoken: { id: string; of: Record<string, number> } = { id: '', of: {} };
const spoke = (call: string | null, who: string) => { if (!call) return; if (spoken.id !== call) spoken = { id: call, of: {} }; spoken.of[who] = (spoken.of[who] ?? 0) + STEP / 1000; };
function useShares(on: boolean, over: boolean, call: string | null, name: (id: string) => string, all: string[], secs: number) { const was = useRef({ name, all, secs }); if (!over) was.current = { name, all, secs }; useEffect(() => { if (!over || !on || !call || spoken.id !== call) return; const { of } = spoken; spoken = { id: '', of: {} }; tellShares(was.current.all.map(id => [was.current.name(id), of[id] ?? 0]), was.current.secs); }, [over]); }

type Pc = React.RefObject<any>;
/** hide: the call is small, or its buttons are away: nothing is drawn and nothing is asked, but the measuring goes on. */
type P = { hide: boolean; over: boolean; callId: string | null; pc: Pc; live: boolean; muted: boolean; theirMuted: boolean; busy: boolean; video: boolean; camOff: boolean; name: string; secs: number; toVoice: () => void; end: () => void; tell: (s: any) => void; bottom: number };
/** One to one. */
export function CallHelp({ hide, over, callId, pc, live, muted, theirMuted, busy, video, camOff, name, secs, toVoice, end, tell, bottom }: P) {
  const balance = useHandy('call-talk-balance'), health = useHandy('call-call-health'), polite = useHandy('call-polite-ending'); const now = useRef({ muted, secs }); now.current = { muted, secs };
  const still = useStill(live && !hide, (muted ? 1 : 0) + (theirMuted ? 1 : 0), 2, busy, end); const here = () => { still.here(); tell({ here: true }); };
  useShares(balance, over, callId, id => (id === 'me' ? $t(K + 'you', 'You') : name), ['me', 'they'], secs); const last = useRef<{ lost: number; got: number; at: number; q: number[] }>({ lost: 0, got: 0, at: 0, q: [] }); const [weak, setWeak] = useState(0); const small = useRef(false); const [told, setTold] = useState(false);
  const [mine, setMine] = useState<number | null>(null), [theirs, setTheirs] = useState<number | null>(null), [bye, setBye] = useState(false), [asked, setAsked] = useState(false); const rung = useRef(false);
  useEffect(() => { const off = onEvent('call.state', (ev: any) => { if (ev.callId !== callId) return; if (ev.state?.here) still.here(); const n = ev.state?.mins; if (typeof n === 'number') setTheirs(n ? now.current.secs / 60 + n : null); }); return () => { off(); }; }, [callId]);
  useEffect(() => {
    if (!live || !(balance || health)) return; const t = setInterval(async () => {
      try {
        const st = await pc.current?.getStats?.(); if (!st) return; let me = 0, they = 0, rtt = 0, jit = 0, lost = 0, got = 0;
        st.forEach((r: any) => {
          if (r.type === 'media-source' && r.kind === 'audio' && typeof r.audioLevel === 'number') me = Math.max(me, r.audioLevel);
          if (r.type === 'inbound-rtp' && !r.isRemote) { if (r.kind === 'audio' && typeof r.audioLevel === 'number') they = Math.max(they, r.audioLevel); lost += r.packetsLost ?? 0; got += r.packetsReceived ?? 0; if (typeof r.jitter === 'number') jit = Math.max(jit, r.jitter * 1000); }
          if (r.type === 'candidate-pair' && (r.nominated || r.state === 'succeeded') && typeof r.currentRoundTripTime === 'number') rtt = r.currentRoundTripTime * 1000;
        });
        if (balance && me >= SPEAKING && !now.current.muted) spoke(callId, 'me'); if (balance && they >= SPEAKING) spoke(callId, 'they');
        const p = last.current; if (!health || Date.now() - p.at < 4000) return; const dl = Math.max(0, lost - p.lost), dg = Math.max(0, got - p.got), score = lineScore(rtt, jit, dl + dg ? (100 * dl) / (dl + dg) : 0); const q = p.at ? [...p.q, score].slice(-3) : [];
        last.current = { lost, got, at: Date.now(), q }; if (q.length === 3) setWeak(lineStep([...q].sort((a, b) => a - b)[1]));      // the middle one of three: a single bad moment changes nothing
      } catch { /* this phone doesn't tell */ }
    }, STEP); return () => clearInterval(t);
  }, [live, balance, health, callId]);
  // A weak line gets a smaller picture by itself; good again: the full one.
  useEffect(() => { const want = weak > 0; if (!live || !video || camOff || want === small.current) return; small.current = want; for (const s of pc.current?.getSenders?.() ?? []) try { if (s.track?.kind !== 'video') continue; const p = s.getParameters(); if (!p.encodings?.length) continue; p.encodings[0].scaleResolutionDownBy = want ? 2 : 1; Promise.resolve(s.setParameters(p)).catch(() => {}); } catch {} if (!want) setTold(false); }, [weak, live, video, camOff]);
  const until = mine === null && theirs === null ? null : Math.min(mine ?? 1e9, theirs ?? 1e9), at = until === null ? null : goodbyeAt(mine ?? 1e9, theirs ?? 1e9);
  useEffect(() => { if (polite && at !== null && secs / 60 >= at && !rung.current) { rung.current = true; soft(); setBye(true); } }, [secs, at, polite]);
  if (!live || hide) return null; const pick = (n: number) => { setAsked(true); setMine(n ? secs / 60 + n : null); tell({ mins: n }); };
  if (still.left !== null) return <Place bottom={bottom}><Still left={still.left} here={here} end={end} /></Place>;
  if (weak === 2 && video && !camOff && !told) return <Place bottom={bottom}><Strip dark id="call-call-health" icon="wave" onClose={() => setTold(true)} big={$t(K + 'weak', 'The line is weak')} sub={$t(K + 'weak_words', 'Without the picture the call holds. You can switch it on again.')} acts={[{ label: $t(K + 'voice_only', 'Voice only'), main: true, on: () => { setTold(true); toVoice(); } }]} /></Place>;
  if (bye && until !== null) return <Place bottom={bottom}><Strip dark id="call-polite-ending" icon="clock" onClose={() => setBye(false)} big={$t(K + 'bye', 'A good moment to say goodbye')} sub={(theirs ?? 1e9) < (mine ?? 1e9) ? fill($t(K + 'bye_they', '{name} has about {n} minutes left. The call goes on as long as you like.'), { name, n: Math.max(1, Math.round(until - secs / 60)) }) : fill($t(K + 'bye_you', 'You have about {n} minutes left. The call goes on as long as you like.'), { n: Math.max(1, Math.round(until - secs / 60)) })} /></Place>;
  if (polite && !asked && secs >= 5 && secs < 60) return <Place bottom={bottom}><Strip dark id="call-polite-ending" icon="clock" onClose={() => setAsked(true)} big={$t(K + 'how_long', 'How long do you have?')} sub={$t(K + 'how_long_words', 'A soft sound helps you both to say goodbye in time.')}>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{[5, 10, 20, 30].map(n => <Pressable key={n} accessibilityRole="button" onPress={() => pick(n)} style={({ pressed }) => ({ minHeight: 44, minWidth: 56, alignItems: 'center', justifyContent: 'center', paddingHorizontal: S.md, borderRadius: 22, borderWidth: 1, borderColor: '#CFE0FF', opacity: pressed ? 0.6 : 1 })}><Text style={[T.small, { color: '#fff', fontWeight: '700' }]}>{fill($t(K + 'n_min', '{n} min'), { n })}</Text></Pressable>)}</View></Strip></Place>;
  return null;
}

type G = { hide: boolean; over: boolean; callId: string | null; live: boolean; muted: boolean; seats: { id: string; name: string; muted: boolean }[]; me: string; peers: React.RefObject<Map<string, { pc: any }>>; direct: boolean; busy: boolean; secs: number; leave: () => void; bottom: number };
/** A group call: everybody on mute (only I leave), and who spoke how much (in calls where the phones talk to each other directly). */
export function GroupCallHelp({ hide, over, callId, live, muted, seats, me, peers, direct, busy, secs, leave, bottom }: G) {
  const balance = useHandy('call-talk-balance'); const still = useStill(live && !hide, seats.filter(s => s.muted).length, seats.length, busy, leave); const mute = useRef(muted); mute.current = muted; const names = useRef<Record<string, string>>({}); seats.forEach(s => { names.current[s.id] = s.name; });
  useShares(balance && direct, over, callId, id => names.current[id] ?? '', Object.keys(names.current), secs);
  useEffect(() => {
    if (!live || !balance || !direct) return; const t = setInterval(async () => { let mine = 0; for (const [id, x] of peers.current ?? []) try { const st = await x.pc.getStats(); let lv = 0; st.forEach((r: any) => { if (r.kind !== 'audio' || typeof r.audioLevel !== 'number') return; if (r.type === 'inbound-rtp') lv = Math.max(lv, r.audioLevel); if (r.type === 'media-source') mine = Math.max(mine, r.audioLevel); }); if (lv >= SPEAKING) spoke(callId, id); } catch {}
      if (mine >= SPEAKING && !mute.current) spoke(callId, me); }, STEP); return () => clearInterval(t);
  }, [live, balance, direct, callId, me]);
  return live && !hide && still.left !== null ? <Place bottom={bottom}><Still left={still.left} here={still.here} end={leave} /></Place> : null;
}
