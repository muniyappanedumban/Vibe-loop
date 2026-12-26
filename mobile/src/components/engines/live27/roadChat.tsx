// Live engines of the chat (owner 26 Dec 2026, all OFF; backend app/live27/road.py): other looks on what a chat, a call, a plan and the friends page show already.
// They open in place, under the lock of the part they stand in, read what is on the phone and make nothing of it.
import React, { useEffect, useRef, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { chat, useChat, type Conv } from '../../../chat/useChat';
import { useShown, useVaultForCounts } from '../../../chat/vault';
import { CallSound } from '../../../chat/CallMedia';
import { call, useSession } from '../../../lib/api';
import { t as $t, useSwitch } from '../../../lib/config';
import { hoursOf, mayLook, onlineNow, plainLines, spotOf, stepsOf, withSteps, clockOf, type Face, type Step } from '../../../lib/live27/roadReal';
import { isOpened } from '../../../lib/sendFxRule';
import { MoModal } from '../../../lib/motion';
import { onEvent, rtSend, useRealtime } from '../../../lib/realtime';
import { S, T } from '../../../theme/tokens';
import { Btn, Row } from '../../UI';
import { useCovered } from '../../VaultGate';
import { LivePhoto } from '../LivePhoto';
const K = 'app.components.engines.live27.road.';
const useMe = (): Face => { const a = useSession(s => s.accounts.find(x => x.id === s.activeId)); return { name: a?.name ?? $t(K + 'd_you', 'You'), hue: (a as any)?.hue ?? 200, me: true }; };
/** A dark page over the chat; it closes when the chat is covered by its lock. */
export function Over({ title, onClose, children }: { title: string; onClose: () => void; children: React.ReactNode }) {
  const covered = useCovered(); useEffect(() => { if (covered) onClose(); }, [covered]); if (covered) return null;
  return <MoModal visible transparent animationType="fade" onRequestClose={onClose}><View accessibilityViewIsModal style={{ flex: 1, justifyContent: 'center', padding: S.lg, gap: S.md, backgroundColor: 'rgba(4,4,9,.95)' }}><Text accessibilityRole="header" style={{ color: '#fff', fontWeight: '700', textAlign: 'center' }}>{title}</Text>{children}
    <Pressable accessibilityRole="button" onPress={onClose} style={{ minHeight: 44, justifyContent: 'center' }}><Text style={{ color: '#fff', fontWeight: '700', textAlign: 'center' }}>{$t(K + 'close', 'Close')}</Text></Pressable></View></MoModal>;
}
/** In the settings of a chat: play it as a film, see its last messages in other materials, touch together. */
export function ChatLooks({ c }: { c: Conv }) {
  const film = useSwitch('chatCinema'), stuff = useSwitch('bubbleStuff'), touch = useSwitch('touchSync'), live = useSwitch('realtime'); const [open, setOpen] = useState<'' | 'film' | 'stuff' | 'touch'>(''); const msgs = useChat(s => s.msgs[c.id]), me = useMe();
  if (c.request || !(film || stuff || touch)) return null; const close = () => setOpen(''), words = open === 'film' || open === 'stuff' ? plainLines(msgs ?? [], c, me, open === 'film' ? 16 : 6, isOpened) : [];
  return <>{film && mayLook(c) ? <Row icon="film" title={$t(K + 'film_door', 'Play as a film')} sub={$t(K + 'film_sub', 'The newest messages as a scene')} onPress={() => setOpen('film')} /> : null}
    {stuff && mayLook(c) ? <Row icon="layers" title={$t(K + 'stuff_door', 'Messages of glass and wood')} sub={$t(K + 'stuff_sub', 'The last six, each in its own material')} onPress={() => setOpen('stuff')} /> : null}
    {touch && live && !c.group && !c.self && c.members[0]?.id ? <Row icon="heart" title={$t(K + 'touch_door', 'Touch together')} sub={$t(K + 'touch_sub', 'Hold the same place on the glass, both of you')} onPress={() => setOpen('touch')} /> : null}
    {open === 'touch' ? <TouchPage c={c} onClose={close} /> : open ? <Over title={open === 'film' ? $t(K + 'film_door', 'Play as a film') : $t(K + 'stuff_door', 'Messages of glass and wood')} onClose={close}>
      {words.length >= (open === 'film' ? 2 : 1) ? <LivePhoto bare engine={open === 'film' ? 'chatCinema' : 'bubbleStuff'} navigation={null} real={{ data: { lines: words }, look: true }} /> : <Text style={{ color: '#fff', textAlign: 'center' }}>{$t(K + 'no_words', 'There are not enough written messages here yet.')}</Text>}</Over> : null}</>;
}
type At = { x: number; y: number; d: boolean; t: number };
const useTheirs = (cid: string, uid?: string) => {      // where the other finger is; without a word for three seconds they are gone
  const [at, setAt] = useState<At | null>(null); useEffect(() => { setAt(null); const off = onEvent('touch', e => { if (e.convId === cid && e.userId === uid) setAt({ x: Number(e.x), y: Number(e.y), d: e.on === true, t: Date.now() }); }); const t = setInterval(() => setAt(a => a && Date.now() - a.t > 3000 ? null : a), 1000); return () => { off(); clearInterval(t); }; }, [cid, uid]); return at;
};
function TouchPage({ c, onClose }: { c: Conv; onClose: () => void }) {
  const p = c.members[0], at = useTheirs(c.id, p?.id), [mine, setMine] = useState(false), [opened, setOpened] = useState(0); const spot = useRef({ x: 0.5, y: 0.625, on: false }), covered = useCovered();
  const tell = (s: { x: number; y: number; on: boolean }) => { spot.current = s; rtSend({ type: 'touch', convId: c.id, ...s }); };
  useEffect(() => { if (covered) return; tell(spot.current); const t = setInterval(() => tell(spot.current), 1200); return () => { clearInterval(t); }; }, [c.id, covered]);
  const hold = (on: boolean) => { setMine(on); tell({ x: at?.x ?? 0.5, y: at?.y ?? 0.625, on }); };      // the button holds where the friend is, so nobody has to aim
  useEffect(() => { if (mine && at && !covered) tell({ x: at.x, y: at.y, on: true }); }, [mine, covered, at?.x, at?.y]);      // and goes along when they move
  return <Over title={$t(K + 'touch_door', 'Touch together')} onClose={onClose}><LivePhoto bare engine="touchSync" navigation={null} real={{ data: { friend: { name: p.name, hue: p.hue }, there: at ? { x: at.x, y: at.y, d: at.d } : null, mine: mine ? { x: at?.x ?? 0.5, y: at?.y ?? 0.625, d: true } : null }, look: true }} onAct={(n, v) => { if (n === 'open') setOpened(x => x + 1); const s = n === 'touch' ? spotOf(v) : null; if (s) tell(s); }} />
    <Text accessibilityLiveRegion="polite" style={{ color: '#fff', textAlign: 'center' }}>{opened ? $t(K + 'touch_done', 'The light opened for both of you.') : at ? $t(K + 'touch_there', '{name} is here').replace('{name}', p.name) : $t(K + 'touch_wait', 'Waiting for {name}. They see it when this chat is open.').replace('{name}', p.name)}</Text>
    <Btn kind="ghost" title={mine ? $t(K + 'touch_off', 'Let go') : $t(K + 'touch_on', 'Hold for me')} onPress={() => hold(!mine)} /></Over>;
}
/** In the open chat: the other one is holding the glass. */
export function TouchInvite({ c }: { c: Conv }) { return useSwitch('touchSync') && !c.group && !c.request && !c.self && c.members[0]?.id ? <Invite c={c} /> : null; }
function Invite({ c }: { c: Conv }) {
  const at = useTheirs(c.id, c.members[0].id), [open, setOpen] = useState(false);
  return <>{at && !open ? <Btn small kind="ghost" icon="heart" title={$t(K + 'touch_invite', '{name} is holding the glass').replace('{name}', c.members[0].name)} onPress={() => setOpen(true)} /> : null}{open ? <TouchPage c={c} onClose={() => setOpen(false)} /> : null}</>;
}
/** The people of a group voice call around a table. The sound of everybody is played here as the tiles do. */
export function RoundTable({ people, me, by, sure, peers }: { people: { id: string; name: string; hue?: number }[]; me: string; by: string | null; /** false: my own microphone can't be measured here, so "nobody" isn't said */ sure: boolean; peers: React.MutableRefObject<Map<string, any>> }) {
  return <View style={{ width: '100%' }}>{people.filter(p => p.id !== me).map(p => <CallSound key={p.id} stream={peers.current.get(p.id)?.stream} />)}{people.length > 1 ? <LivePhoto bare wide={340} engine="roundTable" navigation={null} real={{ data: { people: people.slice(0, 9).map(p => ({ id: p.id, name: p.name, hue: p.hue ?? 190, me: p.id === me })), by: by ?? '', sure }, look: true }} /> : <Text style={{ color: '#fff', textAlign: 'center' }}>{$t(K + 'table_wait', 'The table fills when somebody joins.')}</Text>}</View>;
}
type Free = { who: { id: string; name: string; hue?: number } | null; start: number; end: number; me: boolean };
/** In a group's plan: everybody's free hours, and what fits into them. Each person gives only their own. */
export function NightOut({ cid, plan, members, busy, onPlan, put }: { cid: string; plan: { v: number; free?: Free[]; tasks: { id: string; text: string }[] }; members: number; busy: boolean; onPlan: (x: any) => void; put: (body: object) => void }) {
  const on = useSwitch('nightOut'), [fit, setFit] = useState<Step[]>([]), [err, setErr] = useState(''), me = useMe(); if (!on || !plan.free) return null;
  const mine = plan.free.find(f => f.me), rows = [...plan.free].sort((a, b) => Number(b.me) - Number(a.me)), word = (w: Step['what']) => w === 'dinner' ? $t(K + 'dinner', 'Dinner') : w === 'film' ? $t(K + 'film', 'Film') : $t(K + 'ride', 'Ride home');
  const save = (h: { start: number; end: number } | null) => { setErr(''); call('PUT', `/conv/${encodeURIComponent(cid)}/plan/free`, h ?? {}).then(onPlan).catch(e => setErr(e?.message ?? '')); };
  const move = (a: number, b: number) => { if (!mine) return; const h = { start: Math.max(960, mine.start + a), end: Math.min(1560, mine.end + b) }; if (h.end - h.start >= 30) save(h); }, small = (title: string, f: () => void) => <Btn key={title} small kind="ghost" title={title} onPress={f} />;
  return <View style={{ gap: S.sm }}><Text style={T.h3}>{$t(K + 'night_title', 'When is everybody free?')}</Text>
    {rows.length ? <LivePhoto bare engine="nightOut" navigation={null} real={{ data: { free: rows.map(f => ({ name: f.me ? me.name : f.who?.name ?? '', hue: f.who?.hue ?? 215, me: f.me, from: f.start, to: f.end })), wait: Math.max(0, members - rows.length) }, look: true }} onAct={(n, v) => { if (n === 'free') { const h = hoursOf(v); if (h) save(h); } if (n === 'fit') setFit(stepsOf(v)); }} /> : <Text style={T.small}>{$t(K + 'night_none', 'Nobody has given free hours for this day yet.')}</Text>}
    {rows.length > 8 ? <Text style={T.small}>{$t(K + 'night_more', 'The picture shows eight people. The hours of all {n} are counted.').replace('{n}', String(rows.length))}</Text> : null}
    {err ? <Text style={T.small} accessibilityLiveRegion="polite">{err}</Text> : null}
    {mine ? <><Text style={T.small}>{$t(K + 'night_mine', 'You are free from {a} to {b}').replace('{a}', clockOf(mine.start)).replace('{b}', clockOf(mine.end))}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{small($t(K + 'n_earlier', 'Start earlier'), () => move(-30, 0))}{small($t(K + 'n_later', 'Start later'), () => move(30, 0))}{small($t(K + 'n_end_earlier', 'End earlier'), () => move(0, -30))}{small($t(K + 'n_end_later', 'End later'), () => move(0, 30))}{small($t(K + 'n_back', 'Take my hours back'), () => save(null))}</View></>
      : <Btn small title={$t(K + 'night_give', 'Give my free hours')} onPress={() => save({ start: 1080, end: 1380 })} />}
    {fit.length && rows.length > 1 ? <><Text style={T.small}>{fit.map(s => `${word(s.what)} ${clockOf(s.at)}`).join(' · ')}</Text><Btn small kind="ghost" icon="check" title={$t(K + 'night_put', 'Put these times into the plan')} disabled={busy} onPress={() => put({ v: plan.v, tasks: withSteps(plan.tasks, fit, word) })} /><Text style={T.small}>{$t(K + 'night_note', 'After that everybody is asked again. Nothing is booked.')}</Text></> : null}</View>;
}
/** On the friends page: who is online, as lit windows. Only what each friend lets their friends see. */
export function LitWindows({ navigation }: any) { return useSwitch('litWindows') ? <Windows navigation={navigation} /> : null; }
function Windows({ navigation }: any) {
  const friends = useChat(s => s.friends), live = useRealtime(s => s.presence), vault = useVaultForCounts(), shown = useShown(), convs = useChat(s => s.convs), [open, setOpen] = useState(false), [, tick] = useState(0); useEffect(() => { if (!open) return; const t = setInterval(() => tick(n => n + 1), 30_000); return () => clearInterval(t); }, [open]);
  if (!friends.length || !vault) return null; const shut = new Set(convs.filter(c => !c.group && !shown(c.id)).map(c => c.members[0]?.id));      // a hidden chat's friend isn't named here
  const on = open ? onlineNow(friends.filter(f => !shut.has(f.id)), live, Date.now()) : [], go = (id: string) => { setOpen(false); chat.newConv([id]).then(c => navigation.navigate('ChatRoom', { id: c.id })).catch(() => {}); };
  return <View style={{ marginBottom: S.md }}><Row icon="home" title={$t(K + 'win_door', 'Lit windows')} sub={$t(K + 'win_sub', 'Friends who are online now')} onPress={() => setOpen(x => !x)} />{open ? <><LivePhoto bare engine="litWindows" navigation={null} real={{ data: { on: on.slice(0, 12).map(f => ({ id: f.id, name: f.name.split(' ')[0], hue: f.hue })), n: on.length }, look: true }} onAct={(n, v) => { if (n === 'open' && on.some(f => f.id === v)) go(String(v)); }} />
    {on.slice(0, 12).map(f => <Row key={f.id} icon="chat" title={f.name} sub={$t(K + 'open_chat', 'Open the chat')} onPress={() => go(f.id)} />)}</> : null}</View>;
}
