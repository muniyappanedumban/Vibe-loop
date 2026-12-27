// Live engines: the crowd and the talk (owner 26 Dec 2026, all OFF; backend app/live27/crowd.py). Their pages and the doors to them.
// Each is another look on a part the app has: the same list, the same votes, the same endpoints. What a chat or a group shows opens in place, under the lock of that page, and for looking only.
import React, { useEffect, useMemo, useState } from 'react';
import { Text, View } from 'react-native';
import { useInboxUnread } from '../../../chat/useInboxUnread';
import { absUrl } from '../../../chat/media';
import { useChat } from '../../../chat/useChat';
import { call, useSession } from '../../../lib/api';
import { t as $t, useSwitch } from '../../../lib/config';
import { beatsOf, floorOf, hintsOf, pollOf, roomsOf, starsOf, stationsOf, stormsOf, towersOf } from '../../../lib/live27/crowdReal';
import type { LiveKey } from '../../../lib/liveEngines';
import { date } from '../../../lib/locale';
import { pictureOf } from '../../../lib/uploads';
import { C, S, T } from '../../../theme/tokens';
import { ListLoading } from '../../ListStates';
import { Btn, Row } from '../../UI';
import { useCovered } from '../../VaultGate';
import { LivePhoto } from '../LivePhoto';
import { Failed, small, useOnce } from '../LiveReal';
import type { EnginePage } from './page';
import { playPages } from './play';
const K = 'app.components.engines.live27.crowd.';
const by = () => $t(K + 'by', 'with {name}'), Note = ({ s }: { s: string }) => <Text style={[T.small, { color: C.inkSoft }]}>{s}</Text>;

/** A door inside a screen: a button that shows the picture right there. Gone while its switch is OFF, shut when the lock comes down. */
function Door({ k, title, children }: { k: LiveKey; title: string; children: () => React.ReactNode }) {
  const on = useSwitch(k), covered = useCovered(); const [open, setOpen] = useState(false); useEffect(() => { if (covered) setOpen(false); }, [covered]);
  if (!on || covered) return null;
  return <View style={{ gap: S.sm, marginBottom: S.sm }}><Btn small kind="ghost" icon={open ? 'close' : 'spark'} title={open ? $t(K + 'shut', 'Close the picture') : title} onPress={() => setOpen(x => !x)} />{open ? children() : null}</View>;
}
/** Pictures as text for the page. A picture that can't be opened is left out, with its place in the list. */
function usePictures(urls: string[], side: number): { got: { i: number; s: string }[] | null; again: () => void } {
  const [got, setGot] = useState<{ key: string; list: { i: number; s: string }[] } | null>(null), [n, setN] = useState(0); const key = urls.join('\n');
  useEffect(() => { let on = true; setGot(null); (async () => { const all: { i: number; s: string }[] = []; for (let i = 0; i < urls.length && on; i += 4) (await Promise.allSettled(urls.slice(i, i + 4).map(u => small(u, side)))).forEach((q, k) => { if (q.status === 'fulfilled') all.push({ i: i + k, s: q.value }); }); if (on) setGot({ key, list: all }); })(); return () => { on = false; }; }, [key, side, n]);
  return { got: got && got.key === key ? got.list : null, again: () => setN(x => x + 1) };      // never the pictures of another list: the names would not fit them
}

// ---------------- pages ----------------
type LiveRow = { id: string; title: string; mode?: string; host?: { name?: string } | null; peakViewers?: number | null };
const goLive = (navigation: any, id: unknown) => navigation.navigate('LiveRoom', { id: String(id) });
/** What is live now, on a dial. The rows under it do the same as the button in the picture. */
function LiveDial({ navigation }: any) {
  const { d, err, again } = useOnce<LiveRow[]>('/live'); if (err) return <Failed text={err} again={again} />; if (!d) return <ListLoading />;
  const rooms = stationsOf(d, by()); if (!rooms.length) return <Nobody navigation={navigation} s={$t(K + 'no_live', 'Nobody is live right now. Start one, and it is the first station.')} />;
  return <View style={{ gap: S.md }}><LivePhoto engine="liveDial" navigation={navigation} real={{ data: { rooms }, look: true }} onAct={(a, v) => { if (a === 'open') goLive(navigation, v); }} />{rooms.map(r => <Row key={r.id} icon={r.voice ? 'mic' : 'live'} title={r.name} sub={r.line || undefined} onPress={() => goLive(navigation, r.id)} />)}</View>;
}
const Nobody = ({ navigation, s }: any) => <View style={{ gap: S.sm }}><Text style={T.small}>{s}</Text><Btn title={$t(K + 'go_live', 'Go live')} icon="live" onPress={() => navigation.navigate('Live')} /></View>;
function Radar({ rows, navigation }: { rows: LiveRow[]; navigation: any }) {
  const rooms = roomsOf(rows, by()); return <View style={{ gap: S.sm }}><LivePhoto engine="roomRadar" navigation={navigation} real={{ data: { rooms }, look: true }} onAct={(a, v) => { if (a === 'open') goLive(navigation, v); }} />{rooms.map(r => <Row key={r.id} icon="mic" title={r.name} sub={r.line || undefined} onPress={() => goLive(navigation, r.id)} />)}</View>;
}
function RoomRadar({ navigation }: any) {
  const { d, err, again } = useOnce<LiveRow[]>('/live'); if (err) return <Failed text={err} again={again} />; if (!d) return <ListLoading />;
  return roomsOf(d, '').length ? <Radar rows={d} navigation={navigation} /> : <Nobody navigation={navigation} s={$t(K + 'no_rooms', 'No voice room is open right now. Open one, and others can find it here.')} />;
}
/** The voice rooms of one local group, on that group's own page (needs hoodRooms): the server gives them to its members only. */
export function TownRadar({ tid, navigation }: { tid: string; navigation: any }) {
  const on = useSwitch('roomRadar'), rooms = useSwitch('hoodRooms'), live = useSwitch('live'); const { d } = useOnce<LiveRow[]>(on && rooms && live ? `/live?town=${encodeURIComponent(tid)}` : null);
  return d && roomsOf(d, '').length ? <Door k="roomRadar" title={$t(K + 'door_town', 'Voice rooms open now')}>{() => <Radar rows={d} navigation={navigation} />}</Door> : null;
}
/** Trends of the person's own state, as weather. */
function TrendStorm({ navigation }: any) {
  const { d, err, again } = useOnce<{ state?: string | null; tags?: { key: string; viewers?: number | null }[] }>('/trends/regional?hours=48'); if (err) return <Failed text={err} again={again} />; if (!d) return <ListLoading />;
  const tags = stormsOf(d.tags ?? []), open = (t: unknown) => navigation.navigate('Search', { q: String(t) });
  if (!tags.length) return <View style={{ gap: S.sm }}><Text style={T.small}>{d.state ? $t(K + 'no_trends', 'Nothing is big enough near you yet. Posts with a # can become the first storm.') : $t(K + 'no_trends_all', 'Nothing is big enough yet. Posts with a # can become the first storm.')}</Text><Btn title={$t(K + 'new_post', 'New post')} icon="plus" onPress={() => navigation.navigate('NewPost')} /></View>;
  return <View style={{ gap: S.md }}><LivePhoto engine="trendStorm" navigation={navigation} real={{ data: { tags }, look: true }} onAct={(a, v) => { if (a === 'open') open(v); }} /><Note s={d.state ? $t(K + 'trend_note', 'The size is how many people near you saw posts with it in the last two days.') : $t(K + 'trend_all', 'This is from all of LoopVib. Set your state in your profile to see what is big near you.')} />{tags.map(t => <Row key={t.name} icon="hash" title={t.name} sub={t.n === null ? undefined : $t(K + 'saw', '{n} people saw posts about it').replace('{n}', String(t.n))} onPress={() => open(t.name)} />)}</View>;
}
/** The day as moving words: unread messages as the badges count them, reminders of the day brief, trends. A part that is switched off is left out. */
function DayInSixty({ navigation }: any) {
  const glow = useInboxUnread('glow'), hush = useInboxUnread('hush'); const [f, setF] = useState<{ due: number; overdue: number; tags: string[]; near: boolean } | null>(null), [bad, setBad] = useState(''), [turn, setTurn] = useState(0);
  useEffect(() => { let on = true; Promise.allSettled([call<any>('GET', '/rji/brief'), call<any>('GET', '/trends/regional?hours=24')]).then(([a, b]) => { if (!on) return;
    // 403 and 404: that part is switched off. Anything else: it is not known, so nothing is said about the day
    const no = [a, b].find(q => q.status === 'rejected' && ![403, 404].includes((q as PromiseRejectedResult).reason?.status)) as PromiseRejectedResult | undefined; if (no) { setBad(no.reason?.message || $t(K + 'no_read', 'Your day could not be read. Check your connection.')); return; }
    const x = a.status === 'fulfilled' ? a.value : null, late = Number(x?.tasksOverdue) || 0; setF({ overdue: late, due: Math.max(0, (Number(x?.tasksDueToday) || 0) - late), tags: b.status === 'fulfilled' ? stormsOf(b.value?.tags ?? []).map(t => t.name) : [], near: b.status === 'fulfilled' && !!b.value?.state }); }); return () => { on = false; }; }, [turn]);
  if (bad) return <Failed text={bad} again={() => { setBad(''); setTurn(n => n + 1); }} />;
  if (!f) return <ListLoading />;
  const beats = beatsOf({ day: date(Date.now()), unread: glow + hush, ...f }, { today: $t(K + 'b_today', 'TODAY'), unread: $t(K + 'b_unread', '{n} messages you have not read'), due: $t(K + 'b_due', '{n} reminders still to come today'), overdue: $t(K + 'b_late', '{n} reminders are late'), near: f.near ? $t(K + 'b_near', 'What people near you look at') : $t(K + 'b_all', 'What people look at now'), bye: $t(K + 'b_bye', 'THAT IS ALL') });
  return beats ? <LivePhoto engine="dayInSixty" navigation={navigation} real={{ data: { beats }, look: true }} /> : <View style={{ gap: S.sm }}><Text style={T.small}>{f.near ? $t(K + 'no_day', 'Nothing waits for you today, and nothing is big near you. Enjoy the quiet.') : $t(K + 'no_day_all', 'Nothing waits for you today. Enjoy the quiet.')}</Text><Btn title={$t(K + 'explore', 'Look around')} icon="search" onPress={() => navigation.navigate('Search')} /></View>;
}
const words = (engine: LiveKey) => ({ navigation }: any) => <LivePhoto engine={engine} navigation={navigation} />;
const CrowdLights = words('crowdLights'), ThirdUmpire = words('thirdUmpire'), NextBall = words('nextBall');
export const crowdPages = (): EnginePage[] => [
  { key: 'crowdLights', title: $t(K + 'lights', 'Your word in crowd lights'), sub: $t(K + 'lights_sub', 'A stadium writes it'), icon: 'bulb', page: CrowdLights },
  { key: 'liveDial', title: $t(K + 'dial', 'Radio dial for live'), sub: $t(K + 'dial_sub', 'Turn to who is live now'), icon: 'live', page: LiveDial },
  { key: 'roomRadar', title: $t(K + 'radar', 'Voice rooms on a radar'), sub: $t(K + 'radar_sub', 'Wander between open rooms'), icon: 'mic', page: RoomRadar },
  { key: 'trendStorm', title: $t(K + 'storm', 'Trends as weather'), sub: $t(K + 'storm_sub', 'The biggest talk is a storm'), icon: 'hash', page: TrendStorm },
  { key: 'thirdUmpire', title: $t(K + 'umpire', 'Third umpire'), sub: $t(K + 'umpire_sub', 'A game: out or not out'), icon: 'play', page: ThirdUmpire },
  { key: 'nextBall', title: $t(K + 'ball', 'Next ball'), sub: $t(K + 'ball_sub', 'A game: call it and build a streak'), icon: 'play', page: NextBall },
  { key: 'dayInSixty', title: $t(K + 'day', 'The day in sixty seconds'), sub: $t(K + 'day_sub', 'What waits, as moving words'), icon: 'clock', page: DayInSixty },
  ...playPages(),
];
/** A line in another screen that opens one of these pages. */
export function EngineDoor({ k, title, sub, icon, navigation }: { k: LiveKey; title: string; sub?: string; icon: any; navigation: any }) { return useSwitch(k) ? <Row icon={icon} title={title} sub={sub} onPress={() => navigation.navigate('Engines', { kind: k })} /> : null; }
export const DialDoor = ({ navigation }: any) => <><EngineDoor k="liveDial" icon="live" title={$t(K + 'dial', 'Radio dial for live')} sub={$t(K + 'dial_sub', 'Turn to who is live now')} navigation={navigation} /><EngineDoor k="roomRadar" icon="mic" title={$t(K + 'radar', 'Voice rooms on a radar')} sub={$t(K + 'radar_sub', 'Wander between open rooms')} navigation={navigation} /></>;
export const StormDoor = ({ navigation }: any) => <EngineDoor k="trendStorm" icon="hash" title={$t(K + 'storm', 'Trends as weather')} sub={$t(K + 'storm_sub', 'The biggest talk is a storm')} navigation={navigation} />;

// ---------------- in place ----------------
/** A poll of any place as tanks. The poll itself stays above it with its own buttons; a tap here is the same vote. */
export function LiquidDoor({ q, options, mine, open, shown, vote }: { q: string; options: { text: string; votes?: number }[]; mine?: number | null; open: boolean; shown: boolean; vote: (i: number) => unknown }) {
  const p = pollOf(q, options, mine, open, shown); return p ? <Door k="liquidVote" title={$t(K + 'door_liquid', 'See the votes as liquid')}>{() => <LivePhoto engine="liquidVote" navigation={null} real={{ data: p, look: true }} onAct={(a, v) => { if (a === 'vote' && open) vote(Number(v)); }} />}</Door> : null;
}
/** Live reactions in one core; a tap is one ordinary heart. */
export function ChargeDoor({ totals, heart }: { totals: Record<string, number>; heart: () => void }) {
  const total = Object.values(totals).reduce((a, n) => a + (Number(n) || 0), 0); return <Door k="crowdCharge" title={$t(K + 'door_charge', 'Charge the live together')}>{() => <LivePhoto engine="crowdCharge" navigation={null} real={{ data: { total }, look: true }} onAct={a => { if (a === 'heart') heart(); }} />}</Door>;
}
type Ask = { id: string; text: string; votes: number; mine: boolean; upvoted: boolean; answered: boolean };
/** Questions of a live. The host's catch stands in the light on this phone; "Answered" is the ordinary button. A viewer's tap is an ordinary upvote. */
export function HotSeatDoor({ qs, host, act }: { qs: Ask[]; host: boolean; act: (path: string, body?: any) => unknown }) {
  const [now, setNow] = useState<string | null>(null); const left = qs.filter(q => !q.answered), cur = left.find(q => q.id === now) ?? null; if (!left.length) return null;
  const say = (q: Ask) => ({ id: q.id, text: q.text, up: q.votes }); const up = (q?: Ask) => { if (q && !q.mine && !q.upvoted) act(`questions/${q.id}/upvote`); };
  return <Door k="hotSeat" title={$t(K + 'door_seat', 'Hot seat')}>{() => <View style={{ gap: S.sm }}>
    <LivePhoto engine="hotSeat" navigation={null} real={{ data: { qs: left.slice(0, 30).map(say), now: cur ? say(cur) : null, host }, look: true }} onAct={(a, v) => { if (a === 'pick') host ? setNow(String(v)) : up(left.find(q => q.id === v)); }} />
    {host ? cur ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small style={{ flexGrow: 1 }} title={$t(K + 'answered', 'Answered')} icon="check" onPress={() => { setNow(null); act(`questions/${cur.id}`, { action: 'answered' }); }} /><Btn small kind="ghost" style={{ flexGrow: 1 }} title={$t(K + 'later', 'Not now')} onPress={() => setNow(null)} /></View> : <Btn small title={$t(K + 'next_q', 'Take the most wanted one')} onPress={() => setNow([...left].sort((a, b) => b.votes - a.votes)[0].id)} /> : null}</View>}</Door>;
}
type Seen = { id: string; title: string; kind: string; votes: number; voted: boolean };
/** The watch list behind curtains: the first ones of the list, three hints each. The votes are the list's. */
export function BlindDoor({ queue, vote }: { queue: Seen[]; vote: (id: string) => unknown }) {
  const w = { movie: $t(K + 'h_movie', 'a movie'), show: $t(K + 'h_show', 'a show'), one: $t(K + 'h_one', 'one word'), many: $t(K + 'h_many', '{n} words'), starts: $t(K + 'h_starts', 'starts with {x}') };
  if (queue.length < 2) return null; const items = queue.slice(0, 3).map(q => ({ id: q.id, title: q.title, words: hintsOf(q.title, q.kind, w), votes: q.votes, voted: q.voted }));
  return <Door k="blindPick" title={$t(K + 'door_blind', 'Pick without looking')}>{() => <LivePhoto engine="blindPick" navigation={null} real={{ data: { items }, look: true }} onAct={(a, v) => { if (a === 'vote') vote(String(v)); }} />}</Door>;
}
export function FloorDoor({ duel }: { duel: Parameters<typeof floorOf>[0] }) { return <Door k="mindFloor" title={$t(K + 'door_floor', 'See it on the floor')}>{() => <LivePhoto engine="mindFloor" navigation={null} real={{ data: floorOf(duel), look: true }} />}</Door>; }
export function GalaxyDoor({ items, author, words }: { items: Parameters<typeof starsOf>[0]; author?: string; /** what the list itself shows of a comment: a folded one stays folded */ words: (c: any) => string }) {
  return items.length < 2 ? null : <Door k="replyGalaxy" title={$t(K + 'door_galaxy', 'See the comments as a galaxy')}>{() => <LivePhoto engine="replyGalaxy" navigation={null} real={{ data: { by: author ?? '', replies: starsOf(items.map(c => ({ ...c, text: words(c) })), $t(K + 'someone', 'Someone')) }, look: true }} />}</Door>;
}

type P = any;
/** What a post says about itself. Only what the server gave with it; nothing is guessed and nothing missing is said to be false. */
function factsOf(p: P): { k: string; v: string }[] {
  const f = [{ k: $t(K + 'f_posted', 'Posted'), v: p.at ? date(p.at) : '' }, { k: $t(K + 'f_place', 'Place'), v: p.place || '' }, { k: $t(K + 'f_media', 'Photos or videos'), v: (p.canvas?.mediaVersion?.n ?? 1) > 1 ? $t(K + 'f_media_new', 'changed after it was posted') : '' },
    { k: $t(K + 'f_paid', 'Made for a brand'), v: p.sponsored ? p.sponsoredBy?.name ?? (typeof p.sponsoredBy === 'string' && p.sponsoredBy ? p.sponsoredBy : $t(K + 'f_yes', 'yes')) : '' }, { k: $t(K + 'f_made', 'How it was made'), v: p.aiMade ? $t(K + 'f_made_ai', 'marked as made with the help of a computer') : '' },
    { k: $t(K + 'f_who', 'Who can see it'), v: p.audience === 'public' ? $t(K + 'f_all', 'everyone') : p.audience === 'followers' ? $t(K + 'f_followers', 'followers') : p.audience ? $t(K + 'f_some', 'only some people') : '' }];
  return f.filter(x => x.v).slice(0, 5).map(x => ({ k: x.k.slice(0, 30), v: String(x.v).slice(0, 120) }));
}
function WithPicture({ p, side = 540, children }: { p: P; side?: number; children: (album?: string[]) => React.ReactNode }) {
  const url = pictureOf(p), urls = useMemo(() => (url ? [url] : []), [url]); const { got } = usePictures(urls, side); if (url && !got) return <ListLoading />;
  return <>{children(got?.length ? [got[0].s, got[0].s] : undefined)}</>;      // the page takes albums of two or more; the second one is never shown
}
/** On the page of one post, under its poll: the lens, the two captions, the tanks. */
export function PostDoors({ p, author, vote }: { p: P; author?: string; vote: (i: number) => void }) {
  const clash = useSwitch('captionClash'), liquid = useSwitch('liquidVote'), lens = useSwitch('contextLens'), q = p.poll;
  const seen = !!q && !(q.quiz && q.right === undefined) && !(p.audience === 'chosen' && !p.mine);      // a quiz before my answer, and a post for chosen people: the server keeps the counts back
  const open = !!q && (q.myVote === null || q.myVote === undefined) && !p.scheduled, two = !!q && q.options?.length === 2 && !!pictureOf(p), d = q ? pollOf(q.q, q.options, q.myVote, open, seen) : null, facts = factsOf(p);
  if (!((two && clash && d) || (liquid && d) || (lens && facts.length > 1))) return null;      // all OFF: not even a gap
  return <View style={{ marginHorizontal: S.md, marginTop: S.sm }}>
    {two && clash && d ? <Door k="captionClash" title={$t(K + 'door_clash', 'Throw light at one of the two')}>{() => <WithPicture p={p}>{album => <LivePhoto engine="captionClash" navigation={null} real={{ data: d, album, look: true }} onAct={(a, v) => { if (a === 'vote' && open) vote(Number(v)); }} />}</WithPicture>}</Door> : null}
    {q ? <LiquidDoor q={q.q} options={q.options} mine={q.myVote} open={open} shown={seen} vote={vote} /> : null}
    {facts.length > 1 ? <Door k="contextLens" title={$t(K + 'door_lens', 'Look closer at this post')}>{() => <View style={{ gap: S.sm }}><WithPicture p={p}>{album => <LivePhoto engine="contextLens" navigation={null} real={{ data: { by: author ?? '', cap: String(p.text ?? '').slice(0, 200), facts }, album, look: true }} />}</WithPicture>{facts.map(f => <Text key={f.k} style={T.small}>{f.k}: {f.v}</Text>)}</View>}</Door> : null}
  </View>;
}

type Person = { id: string; name: string; avatar?: string | null };
/** A group's own page: the city of its messages on this phone, and the one picture made of its members' profile pictures. */
export function GroupDoors({ cid, members }: { cid: string; members: Person[] }) {
  const sky = useSwitch('groupSkyline'), me = useSession(s => s.accounts.find(a => a.id === s.activeId)), pr = useChat(s => s.profile);
  // the server lists the others only: the person who looks belongs to the group too
  const all = useMemo(() => (me && !members.some(m => m.id === me.id) ? [{ id: me.id, name: pr?.name || me.name, avatar: pr?.avatar_chat || pr?.avatar_social || null }, ...members] : members), [members, me, pr]);
  return <>{sky ? <Skyline cid={cid} members={all} /> : null}<Door k="groupMosaic" title={$t(K + 'door_mosaic', 'The group as one picture')}>{() => <Mosaic members={all} />}</Door></>;
}
function Skyline({ cid, members }: { cid: string; members: Person[] }) {
  const msgs = useChat(s => s.msgs[cid]), me = useSession(s => s.activeId); const people = useMemo(() => towersOf(members, (msgs ?? []) as any, me, Date.now()), [members, msgs, me]);
  if (people.length < 2) return null;
  return <Door k="groupSkyline" title={$t(K + 'door_sky', 'The group as a city')}>{() => people.some(p => p.n[2]) ? <View style={{ gap: S.sm }}><LivePhoto engine="groupSkyline" navigation={null} real={{ data: { people }, look: true }} /><Note s={$t(K + 'sky_note', 'Counted from the messages that are on this phone. Nobody else sees it.')} /></View> : <Note s={$t(K + 'no_msgs', 'No messages of this group are on this phone yet. Open the chat first.')} />}</Door>;
}
function Mosaic({ members }: { members: Person[] }) {
  const L = useMemo(() => members.filter(m => m.avatar).slice(0, 36), [members]), urls = useMemo(() => L.map(m => absUrl(m.avatar)), [L]); const { got, again } = usePictures(urls, 270); const [big, setBig] = useState(0);
  if (L.length < 2) return <Note s={$t(K + 'no_faces', 'At least two members need a profile picture for this.')} />; if (!got) return <ListLoading />; if (got.length < 2) return <Failed text={$t(K + 'no_pictures', 'The pictures could not be opened. Check your connection.')} again={again} />;
  const names = got.map(g => L[g.i].name), next = (big + 1) % got.length;
  return <View style={{ gap: S.sm }}><LivePhoto engine="groupMosaic" navigation={null} real={{ data: { names, big }, album: got.map(g => g.s), look: true }} /><Btn small kind="ghost" title={$t(K + 'other_big', 'Make it a picture of {name}').replace('{name}', names[next])} onPress={() => setBig(next)} /></View>;
}
