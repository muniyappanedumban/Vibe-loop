// Live engines: RAJI, home help, film, stars and the feed (owner 26 Dec 2026, all OFF; backend app/live27/craft.py). Their pages and the doors to them.
// Each is another look at a part the app has: it reads that part's own address, and what a touch does goes the same way as that part's button, with all its checks. Every touch has a plain button too.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AppState, Platform, Text, View } from 'react-native';
import { useFocusEffect, useNavigation } from '@react-navigation/native';
import { call, online } from '../../../lib/api';
import { t as $t, useSwitch } from '../../../lib/config';
import { canDescribe, describePicture } from '../../../lib/describePicture';
import { useRemoved } from '../../../lib/flash';
import { bakeFrag, PLAIN } from '../../../lib/glBake';
import { doorOf, nightList, noDoor, pieceOf, racers, roomThings, shorter, wallOf, wallPath, type Kind, type OnWay, type Tag, type Way } from '../../../lib/live27/craftReal';
import type { LiveKey } from '../../../lib/liveEngines';
import { mediaUri } from '../../../lib/mediaUri';
import { pickMedia } from '../../../lib/media';
import { SLIDE_FRAG } from '../../../lib/photoLight';
import { feedList } from '../../../lib/postActions';
import { cost, left, yesBody, type Ask } from '../../../lib/rajiYes';
import { sayWith } from '../../../lib/sayWith';
import { aboutTime, type GoInfo } from '../../../lib/tripGo';
import { rupees } from '../../../lib/tripRoute';
import { useSocial } from '../../../store/useSocial';
import { C, S, T } from '../../../theme/tokens';
import { ListLoading } from '../../ListStates';
import { AskFacts } from '../../RajiYes';
import { Btn, Row } from '../../UI';
import { LivePhoto } from '../LivePhoto';
import { small } from '../LiveReal';
import { beatPages } from './beat';
import { nightNames, roomNames } from './craftWords';
import type { EnginePage } from './page';
const K = 'app.components.engines.live27.craft.';
const words = (e: any) => (typeof e?.message === 'string' && e.message ? e.message : $t(K + 'failed', 'That did not work. Try again.'));
const Note = ({ children }: { children: React.ReactNode }) => <Text style={[T.small, { color: C.inkSoft }]}>{children}</Text>;
const Failed = ({ text, again }: { text: string; again: () => void }) => <View style={{ gap: S.sm }}><Text style={T.small} accessibilityLiveRegion="polite">{text}</Text><Btn kind="ghost" title={$t(K + 'retry', 'Try again')} onPress={again} /></View>;
/** What is missing, and the way to where it starts. */
const Empty = ({ text, title, go }: { text: string; title?: string; go?: () => void }) => <View style={{ gap: S.sm }}><Text style={T.small}>{text}</Text>{title && go ? <Btn title={title} onPress={go} /> : null}</View>;
const useRaji = () => { const a = useSwitch('rji'), b = useSwitch('raji01'); return a && b; };

// ---- RAJI
/** The light in the talk with RAJI, in place of the plain circle (RajiTalk.tsx). It shows the talk's own state; a tap does what its button does. */
export function OrbLook({ state, line, tap }: { state: string; line: string; tap: () => void }) { return <LivePhoto engine="rajiOrb" navigation={null} bare wide={230} real={{ data: { state, line: line.slice(0, 220) }, look: true }} onAct={n => { if (n === 'tap') tap(); }} />; }
function RajiOrb({ navigation }: any) {
  const go = () => navigation.navigate('RajiTalk');
  return <View style={{ gap: S.md }}><LivePhoto engine="rajiOrb" navigation={null} real={{ data: { state: 'ended' }, look: true }} onAct={n => { if (n === 'tap') go(); }} /><Btn title={$t(K + 'orb_go', 'Talk to RAJI')} onPress={go} /><Note>{$t(K + 'orb_why', 'In the talk the light shows whether RAJI listens, thinks or answers.')}</Note></View>;
}

type InAsk = Ask & { convId?: string };
/** One request that waits for my yes. It goes out through the inbox's own address with the mark of what is shown here: the server checks everything again, as for the button. */
function HoldYes({ navigation, route }: any) {
  const [l, setL] = useState<InAsk[] | null>(null), [err, setErr] = useState(''), [said, setSaid] = useState<Record<string, 'busy' | 'done' | 'failed'>>({}), [result, setResult] = useState(''); const want = route?.params?.id, sending = useRef(false);
  const load = useCallback((keep?: unknown) => { if (keep !== true) setErr(''); call<{ items: InAsk[] }>('GET', '/rji/inbox').then(r => setL(r.items.filter(x => x.kind === 'ask' && x.status === 'waiting' && x.where))).catch(e => { if (keep !== true) setErr(words(e)); }); }, []);   // keep: the reason of a failed yes stays on the page
  useFocusEffect(useCallback(() => { load(); }, [load])); const [at, setAt] = useState<string | null>(want ?? null); const it = at ? l?.find(x => x.id === at) : l?.[0]; const next1 = (id: string) => { setErr(''); setResult(''); setAt(id); }, inbox = () => navigation.navigate('RjiInbox');
  if (err && !l) return <Failed text={err} again={load} />; if (!l) return <ListLoading />;
  // another request never takes the place of the one under the finger by itself
  if (!it && l.length) return <View style={{ gap: S.md }}><Text style={T.small} accessibilityLiveRegion="polite">{err || $t(K + 'yes_gone', 'This request does not wait any more.')}</Text><Btn title={$t(K + 'yes_next', 'The next one')} onPress={() => next1(l[0].id)} /><Btn kind="ghost" title={$t(K + 'yes_inbox', 'RAJI inbox')} onPress={inbox} /></View>;
  if (!it) return <Empty text={(err ? err + ' ' : '') + $t(K + 'yes_none', 'Nothing waits for your yes now. When RAJI wants to do something for you, it asks here first.')} title={$t(K + 'yes_inbox', 'RAJI inbox')} go={inbox} />;
  const mark = `${it.id}|${it.fp ?? ''}`, state = said[mark] ?? '', time = left(it.endsAt, Date.now());
  const yes = () => { if (sending.current || state === 'done') return; sending.current = true; setAt(it.id); setErr(''); setResult(''); setSaid(s => ({ ...s, [mark]: 'busy' }));
    call<{ status?: string; result?: string }>('POST', `/rji/inbox/${encodeURIComponent(it.id)}/send`, yesBody(it)).then(r => { setSaid(s => ({ ...s, [mark]: r?.status === 'failed' ? 'failed' : 'done' })); setResult(r?.result ?? ''); })
      .catch(e => { setSaid(s => ({ ...s, [mark]: 'failed' })); setErr(words(e)); load(true); }).finally(() => { sending.current = false; }); };
  const next = l.find(x => x.id !== it.id && !said[`${x.id}|${x.fp ?? ''}`]);
  return <View style={{ gap: S.md }}>
    <LivePhoto key={mark} engine="holdYes" navigation={null} real={{ look: true, data: { id: it.id, mark: it.fp ?? '', title: (it.title ?? '').slice(0, 80), words: it.draft.slice(0, 1000), where: it.where!.slice(0, 200), cost: cost(it.costPaise), ends: time ? time.unit === 'h' ? sayWith($t(K + 'left_h', '{x} h left'), time.n) : sayWith($t(K + 'left_min', '{x} min left'), time.n) : '', state } }} onAct={(n, v) => { if (n === 'yes' && v === mark) yes(); }} />
    <Text style={T.h3}>{it.title ?? ''}</Text><Text style={T.body} selectable>“{it.draft}”</Text><AskFacts it={it} ink={C.ink} soft={C.inkSoft} />
    {err || result ? <Text style={T.small} accessibilityLiveRegion="polite">{err || result}</Text> : null}
    {state === 'done' ? next ? <Btn title={$t(K + 'yes_next', 'The next one')} onPress={() => next1(next.id)} /> : null : <Btn title={$t(K + 'yes_btn', 'Yes, do this')} disabled={state === 'busy'} onPress={yes} />}
    <Btn kind="ghost" title={$t(K + 'yes_change', 'Change the words or say no')} onPress={inbox} />
  </View>;
}
/** The way from one request in the inbox to its page with the light. */
export function HoldDoor({ id, waiting }: { id: string; waiting: boolean }) { const on = useSwitch('holdYes'), nav = useNavigation<any>(); return on && waiting ? <Btn small kind="ghost" icon="bulb" style={{ marginTop: S.sm }} title={$t(K + 'yes_door', 'Hold to say yes')} onPress={() => nav.navigate('Engines', { kind: 'holdYes', id })} /> : null; }

async function asData(uri: string, w: number, h: number): Promise<{ data: string; uri: string; w: number; h: number }> {
  const p = await bakeFrag(uri, w, h, PLAIN, {}, 1200); if (p.uri.startsWith('data:')) return { data: p.uri, ...p };
  const F: any = await import('expo-file-system/legacy'); return { data: `data:image/jpeg;base64,${await F.readAsStringAsync(p.uri, { encoding: 'base64' })}`, ...p };
}
/** A circle on my own photo: only that piece goes to the picture reader RAJI has already (lib/describePicture). It says colours, words and how many faces, never who or what. */
function CircleAsk({ navigation }: any) {
  const [p, setP] = useState<{ data: string; uri: string; w: number; h: number } | null>(null), [busy, setBusy] = useState(false), [err, setErr] = useState(''), [a, setA] = useState<{ state: string; line: string }>({ state: '', line: '' }); const n = useRef(0), raji = useRaji(), [can, setCan] = useState<boolean | null>(null); useEffect(() => { void canDescribe().then(x => { if (n.current >= 0) setCan(x); }); return () => { n.current = -1; }; }, []);
  const pick = async (from: 'gallery' | 'camera') => { try { const f = await pickMedia(from, 'images'); if (!f || n.current < 0) return; n.current++; setBusy(true); setErr(''); setA({ state: '', line: '' }); const d = await asData(f.uri, f.width ?? 0, f.height ?? 0); if (n.current >= 0) setP(d); } catch (e) { if (n.current >= 0) setErr(words(e)); } finally { if (n.current >= 0) setBusy(false); } };
  const ask = async (val: unknown) => {
    const at = p && (val === 'all' ? { sx: 0, sy: 0, sw: 1, sh: 1 } : pieceOf(val, p.w, p.h)); if (!p || !at) return; const me = ++n.current; setA({ state: 'busy', line: '' });
    try { const k = Math.min(3, 1200 / Math.max(at.sw * p.w, at.sh * p.h)), cut = await bakeFrag(p.uri, p.w, p.h, SLIDE_FRAG, at, undefined, undefined, { w: Math.max(16, Math.round(at.sw * p.w * k)), h: Math.max(16, Math.round(at.sh * p.h * k)) }); const line = await describePicture(cut.uri);
      if (me === n.current) setA({ state: 'said', line: line || $t(K + 'ask_nothing', 'Nothing to read in this part.') }); } catch (e) { if (me === n.current) setA({ state: 'no', line: words(e) }); } };
  if (can === null) return <ListLoading />;      // the admin's row for reading pictures can be off while this page is on: said here, before a photo is chosen
  if (!can) return <Text style={T.small}>{$t(K + 'ask_closed', 'RAJI can’t look at pictures right now. Try again later.')}</Text>;
  return <View style={{ gap: S.md }}>
    {p ? <LivePhoto key={p.uri.slice(-60) + p.data.length} engine="circleAsk" navigation={null} real={{ look: true, data: { photo: p.data, ...a, line: a.line.slice(0, 300) } }} onAct={(x, v) => { if (x === 'circle') void ask(v); }} /> : <Text style={T.small}>{$t(K + 'ask_start', 'Choose a photo, then draw a circle around the part you want to know about: a sign, a label, a colour.')}</Text>}
    {a.line ? <Text style={T.body} selectable accessibilityLiveRegion="polite">{a.line}</Text> : null}{err ? <Text style={T.small} accessibilityLiveRegion="polite">{err}</Text> : null}
    {a.state === 'said' && raji ? <Btn title={$t(K + 'ask_more', 'Ask RAJI about this')} onPress={() => navigation.navigate('RajiAsk', { text: a.line })} /> : null}
    {p ? <Btn kind="ghost" title={$t(K + 'ask_all', 'Ask about the whole photo')} disabled={a.state === 'busy'} onPress={() => ask('all')} /> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn style={{ flexGrow: 1 }} kind={p ? 'ghost' : undefined} icon="image" title={p ? $t(K + 'other', 'Another photo') : $t(K + 'choose', 'Choose a photo')} disabled={busy} onPress={() => pick('gallery')} />{Platform.OS === 'web' ? null : <Btn style={{ flexGrow: 1 }} kind="ghost" icon="camera" title={$t(K + 'camera', 'Camera')} disabled={busy} onPress={() => pick('camera')} />}</View>
    <Note>{$t(K + 'ask_private', 'Only the part you circle goes to LoopVib to be read, and it is not kept as a post. RAJI never says who is in a picture.')}</Note>
  </View>;
}

const tagName = (t: Tag) => (t === 'fast' ? $t(K + 'p_quickest', 'Quickest') : t === 'cheap' ? $t(K + 'p_cheapest', 'Cheapest') : $t(K + 'p_shortest', 'Shortest'));
const wayName = (w: { by: string; name: string }) => $t(`app.screens.WaysToGo.by.${w.by}`, w.name);
/** The ways the trip page has just worked out, side by side. */
function WayRace({ navigation, route }: any) {
  const p = route?.params ?? {}, info: GoInfo | undefined = p.info, r = racers((info?.ways ?? []) as (Way & GoInfo['ways'][number])[]), [k, setK] = useState(-1);
  if (r.length < 2) return <Empty text={$t(K + 'race_none', 'Choose where from and where to in Ways to go. When there is more than one way, they can run here.')} title={$t(K + 'race_open', 'Ways to go')} go={() => navigation.navigate('WaysToGo', { side: p.side })} />;
  const lines = (w: GoInfo['ways'][number]) => [`${$t(K + 'about', 'About')} ${aboutTime(w.minutes)}`, `${Math.round(w.km)} km`, ...(w.fare ? [`${rupees(w.fare.low)} – ${rupees(w.fare.high)}`] : [])], one = r[k]?.way;
  return <View style={{ gap: S.md }}><LivePhoto engine="wayRace" navigation={navigation} real={{ look: true, data: { from: String(p.from ?? '').slice(0, 60), to: String(p.to ?? '').slice(0, 60), ways: r.map(x => ({ tag: x.tag, name: wayName(x.way).slice(0, 40), lines: lines(x.way), part: x.part })), pick: k } }} onAct={(n, v) => { if (n === 'way' && typeof v === 'number' && r[v]) setK(v); }} />
    <View>{r.map((x, i) => <Row key={x.tag} icon={k === i ? 'check' : 'compass'} title={`${tagName(x.tag)}: ${wayName(x.way)}`} sub={lines(x.way).join(' · ')} onPress={() => setK(i)} />)}</View>
    {one ? <Btn title={$t(K + 'race_back', 'Back to Ways to go')} onPress={() => (navigation.canGoBack?.() ? navigation.goBack() : navigation.navigate('WaysToGo', { side: p.side }))} /> : null}
    <Note>{$t(K + 'race_note', 'Worked out from the distance, not live. Fares are the usual ones our team entered.')}</Note></View>;
}
/** The race of the ways that stand on the page (WaysToGo.tsx). */
export function RaceDoor({ info, from, to, side }: { info: GoInfo; from: string; to: string; side: string }) { const on = useSwitch('wayRace'), nav = useNavigation<any>(); return on && racers(info.ways).length > 1 ? <Btn small kind="ghost" icon="spark" style={{ alignSelf: 'flex-start', marginBottom: S.sm }} title={$t(K + 'race_door', 'Let them race')} onPress={() => nav.navigate('Engines', { kind: 'wayRace', info, from, to, side })} /> : null; }

function NightCurve({ navigation }: any) {
  const [l, setL] = useState<number[]>([]), raji = useRaji(), n = nightNames(), said = l.map(i => n[i]).filter(Boolean).join(', ');
  return <View style={{ gap: S.md }}><LivePhoto engine="nightCurve" navigation={navigation} real={undefined} onAct={(x, v) => { if (x === 'night') setL(nightList(v)); }} />
    {said ? <><Text style={T.body} accessibilityLiveRegion="polite">{said}</Text>{raji ? <Btn title={$t(K + 'night_ask', 'Ask RAJI to plan it')} onPress={() => navigation.navigate('RajiAsk', { text: $t(K + 'night_text', 'Plan my evening in this order: {list}').replace('{list}', said) })} /> : null}</> : null}
    <Note>{$t(K + 'night_why', 'These are only ideas. No place is chosen and nothing is booked.')}</Note></View>;
}

// ---- help at home
const useHome = () => { const a = useSwitch('shop'), b = useSwitch('shopHome'); return a && b; };
function WashFloor(p: any) { const home = useHome(); return <View style={{ gap: S.md }}><LivePhoto engine="washFloor" navigation={p.navigation} />{home ? <Btn kind="ghost" icon="home" title={$t(K + 'wash_help', 'Find help with cleaning')} onPress={() => p.navigation.navigate('HomeServices', { kind: 'cleaning' })} /> : null}</View>; }
function PointRoom({ navigation }: any) {
  const [d, setD] = useState<Kind[] | null>(null), [err, setErr] = useState(''); const load = useCallback(() => { setErr(''); call<{ kinds: Kind[] }>('GET', '/home/start').then(r => setD(r.kinds ?? [])).catch(e => setErr(words(e))); }, []); useEffect(load, [load]);
  if (err) return <Failed text={err} again={load} />; if (!d) return <ListLoading />; const l = roomThings(d), names = roomNames(), go = (kind?: string) => navigation.navigate('HomeServices', kind ? { kind } : undefined);
  if (!l.length) return <Empty text={$t(K + 'room_none', 'There is no home help yet for the things in this room.')} title={$t(K + 'room_open', 'Home services')} go={() => go()} />;
  return <View style={{ gap: S.md }}><LivePhoto engine="pointRoom" navigation={null} real={{ look: true, data: { things: l.map(({ id, name }) => ({ id, name })) } }} onAct={(n, v) => { if (n === 'help') { const k = l.find(x => x.id === v); if (k) go(k.kind); } }} />
    <View>{l.map(x => <Row key={x.id} icon="home" title={names[x.id]} sub={x.name} onPress={() => go(x.kind)} />)}</View></View>;
}

type Visit = OnWay & { id: string; side: string; picture: string | null };
/** The helper who is on the way to me, from the visit itself. Asked again while the page is open; "at the door" is only the helper's own button. */
function DoorEye({ navigation, route }: any) {
  const id = route?.params?.id as string | undefined, [v, setV] = useState<Visit | null | undefined>(undefined), [err, setErr] = useState(''), [now, setNow] = useState(Date.now), [face, setFace] = useState<string | undefined>();
  const load = useCallback(async () => { try { let use = id; if (!use) { const l = await call<{ items: { id: string; home?: boolean; side: string; state: string; at: number }[] }>('GET', '/shop/bookings?past=false'); use = l.items.filter(x => x.home && x.side === 'mine' && x.state === 'yes').sort((a, b) => a.at - b.at)[0]?.id; }
    setV(use ? await call<Visit>('GET', `/home/bookings/${encodeURIComponent(use)}`) : null); setNow(Date.now()); setErr(''); } catch (e) { setErr(words(e)); } }, [id]);
  useFocusEffect(useCallback(() => { void load(); const t = setInterval(() => { if (AppState.currentState !== 'background') void load(); }, 20_000); return () => clearInterval(t); }, [load]));
  const pic = v?.side === 'mine' && v.step === 'here' ? v.picture : null; useEffect(() => { if (!pic) return; let on = true; small(mediaUri(pic)!, 200).then(x => { if (on) setFace(x); }).catch(() => {}); return () => { on = false; }; }, [pic]);
  if (err && !v) return <Failed text={err} again={load} />; if (v === undefined) return <ListLoading />; const d = v && v.side === 'mine' ? doorOf(v, now) : null;
  const why = !v ? '' : { wait: $t(K + 'door_wait', 'Your helper has not set out yet. When they are on the way, you see them here.'), working: $t(K + 'door_working', 'Your helper is with you and working now.'), finished: $t(K + 'door_finished', 'This visit is finished.'), asked: $t(K + 'door_asked', 'No helper has said yes to this visit yet.'), off: $t(K + 'door_off', 'This visit does not take place.') }[noDoor(v)];
  if (!d) return <Empty text={v ? why : $t(K + 'door_none', 'You have no helper booked now. Book one, and on the day you see them come here.')} title={v ? $t(K + 'door_visit', 'Open the visit') : $t(K + 'room_open', 'Home services')} go={() => (v ? navigation.navigate('HomeBooking', { id: v.id }) : navigation.navigate('HomeServices'))} />;
  return <View style={{ gap: S.md }}><LivePhoto engine="doorEye" navigation={null} real={{ look: true, data: { ...d, name: d.name.slice(0, 60), ...(face && pic ? { photo: face } : {}) } }} />
    <Btn title={$t(K + 'door_visit', 'Open the visit')} onPress={() => navigation.navigate('HomeBooking', { id: v!.id })} /><Note>{$t(K + 'door_why', 'This is a drawing, not a camera. The time is what the helper said when setting out.')}</Note></View>;
}
/** From a visit to its door eye, only for the customer and only while the helper comes. */
export function DoorDoor({ v }: { v: { id: string; side: string; state: string; step: string | null } }) { const on = useSwitch('doorEye'), nav = useNavigation<any>(); return on && v.side === 'mine' && v.state === 'yes' && (v.step === 'way' || v.step === 'here') ? <Btn small kind="ghost" icon="eye" title={$t(K + 'door_door', 'Look through the door')} onPress={() => nav.navigate('Engines', { kind: 'doorEye', id: v.id })} /> : null; }

const noted = (engine: LiveKey, note: () => string) => function Noted({ navigation }: any) { return <View style={{ gap: S.md }}><LivePhoto engine={engine} navigation={navigation} /><Note>{note()}</Note></View>; };
const LampMood = noted('lampMood', () => $t(K + 'lamp_why', 'Only the picture changes. LoopVib does not switch the lamps in your home.'));
const HallSeat = noted('hallSeat', () => $t(K + 'seat_why', 'A drawn hall, not the hall of your cinema. It shows how a seat changes the view.'));

// ---- film
type Choice = { words: string; postId: string };
/** The choices under a post like a stopped film. The tap goes the same way as the buttons under the post (PostPaths.tsx). */
function FilmChoices({ navigation, route }: any) {
  const id = route?.params?.id as string | undefined, [p, setP] = useState<any>(null), [pic, setPic] = useState<string | null>(null), [lost, setLost] = useState(false), [err, setErr] = useState(''), counts = useSwitch('pathStats');
  const load = useCallback(() => { if (!id) return; setErr(''); call<any>('GET', `/posts/${encodeURIComponent(id)}`).then(async x => { const m = x.media?.[0] ?? (x.mediaUrl ? { url: x.mediaUrl, kind: x.mediaKind } : null); if (m?.url && m.kind !== 'video' && !x.earlyAccess?.locked) await small(mediaUri(m.url)!, 540).then(q => { setPic(q); setLost(false); }).catch(() => setLost(true)); setP(x); }).catch(e => setErr(words(e))); }, [id]); useEffect(load, [load]);
  if (!id) return <Empty text={$t(K + 'film_none', 'Open a post that asks what happens next. Its choices can be shown here like a film.')} title={$t(K + 'film_feed', 'Explore')} go={() => navigation.navigate('Main', { screen: 'Explore' })} />;
  if (err) return <Failed text={err} again={load} />; if (!p) return <ListLoading />; const l: Choice[] = Array.isArray(p.paths) ? p.paths : []; if (!l.length) return <Empty text={$t(K + 'film_gone', 'This post has no choices now.')} />;
  const go = (c: Choice) => { if (counts && online()) call('POST', `/posts/${encodeURIComponent(p.id)}/choices/pick`, { postId: c.postId }).catch(() => {}); navigation.push('PostDetail', { id: c.postId }); };
  return <View style={{ gap: S.md }}><LivePhoto engine="filmChoices" navigation={null} real={{ look: true, data: { ask: String(p.text ?? '').slice(0, 140), choices: l.slice(0, 4).map(c => c.words.slice(0, 40)), ...(pic ? { photo: pic } : {}) } }} onAct={(n, v) => { if (n === 'way' && typeof v === 'number' && l[v]) go(l[v]); }} />
    {lost ? <Note>{$t(K + 'film_lost', 'The photo of this post could not be opened. The street here is only a drawing.')}</Note> : null}{l.length > 4 ? <Note>{$t(K + 'film_more', 'The picture shows four of the choices. All of them are here.')}</Note> : null}
    <View>{l.map(c => <Row key={c.postId} icon="film" title={c.words} onPress={() => go(c)} />)}</View></View>;
}
/** From the choices under a post to the film look of the same choices. */
export function FilmDoor({ id }: { id?: string }) { const on = useSwitch('filmChoices'), nav = useNavigation<any>(); return on && id ? <Btn small kind="ghost" icon="film" title={$t(K + 'film_door', 'Like a film')} onPress={() => nav.navigate('Engines', { kind: 'filmChoices', id })} /> : null; }

// ---- stars and the feed
/** The lights of a live, from the counts the live page has already; a tap is one of its five reactions (LiveRoom.tsx). Opened by hand, so nobody pays for the drawing who doesn't want it. */
export function CrowdLights({ sent, react }: { sent: Record<string, number>; react: (k: string) => void }) {
  const on = useSwitch('stageLights'), [open, setOpen] = useState(false); if (!on) return null;
  return <View style={{ gap: S.sm, marginBottom: 8 }}><Btn small kind="ghost" icon="bulb" style={{ alignSelf: 'flex-start' }} title={open ? $t(K + 'cue_close', 'Close the lights') : $t(K + 'cue_open', 'Lights of the crowd')} onPress={() => setOpen(!open)} />
    {open ? <LivePhoto engine="stageLights" navigation={null} bare wide={300} real={{ look: true, data: { sent } }} onAct={(n, v) => { if (n === 'react' && typeof v === 'string' && ['heart', 'fire', 'laugh', 'clap', 'wow'].includes(v)) react(v); }} /> : null}</View>;
}
/** The energy line and the clip picks of my own video as a ribbon; a clip is marked by the same button as before (TimelineSync.tsx). */
export function PeakRibbon({ energy, clips, mark }: { energy: number[]; clips: { at: number; until: number }[]; mark: (c: { at: number; until: number }) => void }) {
  const on = useSwitch('peakRibbon'), [open, setOpen] = useState(false); if (!on || energy.length < 8) return null; const l = clips.slice(0, 3);
  return <View style={{ gap: S.sm }}><Btn small kind="ghost" icon="film" style={{ alignSelf: 'flex-start' }} title={open ? $t(K + 'peak_close', 'Close the ribbon') : $t(K + 'peak_open', 'Ribbon of best parts')} onPress={() => setOpen(!open)} />
    {open ? <LivePhoto engine="peakRibbon" navigation={null} real={{ look: true, data: { energy: shorter(energy), sec: energy.length, clips: l.map(c => [c.at, c.until]) } }} onAct={(n, v) => { if (n === 'clip' && typeof v === 'number' && l[v]) mark(l[v]); }} /> : null}</View>;
}
/** The newest photos of my own feed, with the feed's own filters. */
function PhotoWall({ navigation }: any) {
  const blocked = useSocial(s => s.blocked), [l, setL] = useState<{ id: string; say: string; pic: string }[] | null>(null), [err, setErr] = useState(''), [n, setN] = useState(0);
  useEffect(() => { let on = true; setErr(''); setL(null); (async () => { try {
    let next: string | null = null, all: any[] = []; const s = useSocial.getState(), gone = useRemoved.getState().map;
    for (let i = 0; i < 4; i++) { const r: { items: any[]; next?: string | null } = await call('GET', wallPath(next)); if (!on) return; all = [...all, ...r.items]; next = r.next ?? null; if (!next || wallOf(all, x => x).length >= 16) break; }
    const w = wallOf(feedList(all, [], gone, s.blocked ?? []), x => mediaUri(x)!), got: { id: string; say: string; pic: string }[] = [];
    for (let i = 0; i < w.length && on; i += 4) { const four = w.slice(i, i + 4), r = await Promise.allSettled(four.map(x => small(x.url, 200))); r.forEach((x, k) => { if (x.status === 'fulfilled') got.push({ id: four[k].id, say: four[k].say, pic: x.value }); }); }
    if (on) setL(got); } catch (e) { if (on) setErr(words(e)); } })(); return () => { on = false; }; }, [n, blocked?.length]);
  if (err) return <Failed text={err} again={() => setN(x => x + 1)} />; if (!l) return <ListLoading />;
  if (l.length < 2) return <Empty text={$t(K + 'wall_none', 'There are not enough photos in your feed yet. Follow a few people, and their photos hang here.')} title={$t(K + 'wall_find', 'Find people')} go={() => navigation.navigate('Main', { screen: 'Explore' })} />;
  const open = (i: number) => { if (l[i]) navigation.push('PostDetail', { id: l[i].id }); };
  return <View style={{ gap: S.md }}><LivePhoto key={n} engine="photoWall" navigation={null} real={{ look: true, album: l.map(x => x.pic), data: { say: l.map(x => x.say) } }} onAct={(a, v) => { if (a === 'open' && typeof v === 'number') open(v); }} />
    <View>{l.slice(0, 6).map((x, i) => <Row key={x.id} icon="image" title={x.say || $t(K + 'wall_photo', 'Photo {n}').replace('{n}', String(i + 1))} onPress={() => open(i)} />)}</View><Btn kind="ghost" title={$t(K + 'wall_new', 'New photos')} onPress={() => setN(x => x + 1)} /></View>;
}

const live = (key: LiveKey, title: string, sub: string, icon: any): EnginePage => ({ key, title, sub, icon, page: LivePhoto });
export const craftPages = (): EnginePage[] => [
  { key: 'rajiOrb', title: $t(K + 'rajiOrb', 'RAJI as a light'), sub: $t(K + 'rajiOrb_sub', 'It shows when RAJI listens or answers'), icon: 'bulb', page: RajiOrb },
  { key: 'holdYes', title: $t(K + 'holdYes', 'Hold to say yes'), sub: $t(K + 'holdYes_sub', 'A request of RAJI that waits for you'), icon: 'check', page: HoldYes },
  { key: 'circleAsk', title: $t(K + 'circleAsk', 'Circle and ask'), sub: $t(K + 'circleAsk_sub', 'RAJI reads a part of your photo'), icon: 'image', page: CircleAsk },
  { key: 'wayRace', title: $t(K + 'wayRace', 'Race of the ways'), sub: $t(K + 'wayRace_sub', 'Quickest, cheapest, shortest'), icon: 'compass', page: WayRace },
  { key: 'nightCurve', title: $t(K + 'nightCurve', 'Draw your evening'), sub: $t(K + 'nightCurve_sub', 'One line, and it fills with ideas'), icon: 'spark', page: NightCurve },
  { key: 'washFloor', title: $t(K + 'washFloor', 'Clean with a finger'), sub: $t(K + 'washFloor_sub', 'Wash the dirt off a floor or a photo'), icon: 'spark', page: WashFloor },
  { key: 'pointRoom', title: $t(K + 'pointRoom', 'Point at the trouble'), sub: $t(K + 'pointRoom_sub', 'See which home help there is for it'), icon: 'home', page: PointRoom },
  live('stickyMarks', $t(K + 'stickyMarks', 'Marks that stick'), $t(K + 'stickyMarks_sub', 'Draw on the thing in your photo'), 'text'),
  { key: 'doorEye', title: $t(K + 'doorEye', 'Look through the door'), sub: $t(K + 'doorEye_sub', 'Your booked helper on the way'), icon: 'eye', page: DoorEye },
  { key: 'lampMood', title: $t(K + 'lampMood', 'Room in another light'), sub: $t(K + 'lampMood_sub', 'Film night, party, calm morning'), icon: 'bulb', page: LampMood },
  { key: 'hallSeat', title: $t(K + 'hallSeat', 'Try a cinema seat'), sub: $t(K + 'hallSeat_sub', 'See the screen from any seat'), icon: 'film', page: HallSeat },
  { key: 'filmChoices', title: $t(K + 'filmChoices', 'You direct the film'), sub: $t(K + 'filmChoices_sub', 'Choose what happens next in a post'), icon: 'film', page: FilmChoices },
  live('scoreScene', $t(K + 'scoreScene', 'Music for a scene'), $t(K + 'scoreScene_sub', 'Calm, uneasy or a storm, by finger'), 'film'),
  live('cameraRail', $t(K + 'cameraRail', 'Camera on rails'), $t(K + 'cameraRail_sub', 'Draw a path and the camera rides it'), 'film'),
  live('foleyPads', $t(K + 'foleyPads', 'Make the sounds'), $t(K + 'foleyPads_sub', 'A silent film waits for your steps'), 'film'),
  live('frontRow', $t(K + 'frontRow', 'Stand in the front row'), $t(K + 'frontRow_sub', 'Walk through a hall with your finger'), 'star'),
  live('endlessDive', $t(K + 'endlessDive', 'Endless dive'), $t(K + 'endlessDive_sub', 'From one photo into the next'), 'layers'),
  { key: 'photoWall', title: $t(K + 'photoWall', 'Wall of photos'), sub: $t(K + 'photoWall_sub', 'Your feed on a curved wall'), icon: 'layers', page: PhotoWall },
  ...beatPages(),
];
