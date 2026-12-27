// Live engines: calls, street and the way home (owner 26 Dec 2026, all OFF; backend app/live27/city.py). Each is another look at a part the app has: the call, the live, the follower list, the stay.
// Nothing of a call is recorded, no place is shown in a live, no name without its person's yes. Walk me home is in cityWalk.tsx.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { usePageWindow } from '../../../lib/pageWidth';
import { AppState, BackHandler, Pressable, Text, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { call, useSession } from '../../../lib/api';
import { t as $t, useConfig, useSwitch } from '../../../lib/config';
import { CAMS, heart, keyFor, lineOf, showOf, TINT, type Point, type Show } from '../../../lib/live27/cityReal';
import { useReduceMotion } from '../../../lib/motion';
import { mediaUri } from '../../../lib/mediaUri';
import { onEvent, rtSend } from '../../../lib/realtime';
import { dayOf, dayShort } from '../../../lib/shopBookRules';
import { C, S, T } from '../../../theme/tokens';
import { ListLoading } from '../../ListStates';
import { Btn, Chip, Row, ToggleRow } from '../../UI';
import { LivePhoto } from '../LivePhoto';
import { Failed, small, useOnce } from '../LiveReal';
import { WalkPage } from './cityWalk';
import { camName } from './cityWords';
import type { EnginePage } from './page';
const K = 'app.components.engines.live27.city.';
const words = (e: any) => (typeof e?.message === 'string' && e.message ? e.message : $t(K + 'failed', 'That did not work. Try again.'));
const Note = ({ children }: { children: React.ReactNode }) => <Text style={[T.small, { color: C.inkSoft }]}>{children}</Text>;

// ---- inside a one-to-one call (chat/screens/Parity.tsx)
type Line = { id: string; me: boolean; p: Point[] };
/** The dark page over a running call; the call goes on under it. */
function OverCall({ title, onClose, children }: { title: string; onClose: () => void; children: React.ReactNode }) {
  const ins = useSafeAreaInsets(); useEffect(() => { const s = BackHandler.addEventListener('hardwareBackPress', () => { onClose(); return true; }); return () => s.remove(); }, [onClose]);
  return <View accessibilityViewIsModal style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, zIndex: 40, elevation: 40, backgroundColor: 'rgba(4,4,9,.97)', paddingTop: ins.top + S.sm, paddingBottom: ins.bottom + S.sm, paddingHorizontal: S.md, justifyContent: 'center', gap: S.sm }}>
    <Text accessibilityRole="header" style={{ color: '#fff', fontWeight: '700', textAlign: 'center' }}>{title}</Text>{children}
    <Pressable accessibilityRole="button" onPress={onClose} style={{ minHeight: 44, justifyContent: 'center' }}><Text style={{ color: '#fff', fontWeight: '700', textAlign: 'center' }}>{$t(K + 'to_call', 'Back to the call')}</Text></Pressable></View>;
}
/** The two looks of a call. window: both draw on one glass; the lines go only through the running call. film: only on this phone. */
export function useCallLooks({ callId, live, seen, name, hue }: { callId: string | null | undefined; live: boolean; /** the friend's camera picture is on */ seen: boolean; name: string; hue?: number }) {
  const mayWin = useSwitch('callWindow'), mayFilm = useSwitch('callStage'), sent = useConfig(c => (c.cfg.defaults as any)?.social), still = useReduceMotion(), mine = useSession(s => (s.accounts.find(a => a.id === s.activeId) as any)?.hue ?? 200);
  const [win, setWin] = useState(false), [film, setFilm] = useState(false), [cam, setCam] = useState(1), [lines, setLines] = useState<Line[]>([]), [ok, setOk] = useState(true), [asked, setAsked] = useState(false); const n = useRef(0), secs = Math.max(3, Number(sent?.stageSecs) || 6), { height, width } = usePageWindow();
  const add = (p: Point[], me: boolean, id: string) => setLines(l => [...l, { id, me, p }].slice(-60));
  useEffect(() => { setWin(false); setFilm(false); setLines([]); setAsked(false); setOk(true); }, [callId]); useEffect(() => { if (!live) { setWin(false); setFilm(false); } }, [live]);
  useEffect(() => { if (!mayWin || !callId) return; const a = onEvent('call.glass', (e: any) => { if (e.callId !== callId) return; setOk(true); setAsked(true); if (e.w === 'line' && Array.isArray(e.p)) add(e.p, false, `t${n.current++}`); }), b = onEvent('error', (e: any) => { if (e.ref === 'call.glass') setOk(false); }); return () => { a(); b(); }; }, [mayWin, callId]);
  useEffect(() => { if (!film || !seen || still) return; const t = setInterval(() => setCam(c => (c + 1) % 4), secs * 1000); return () => clearInterval(t); }, [film, seen, secs, cam, still]);
  const send = (p: Point[]) => { if (!rtSend({ type: 'call.glass', callId, w: 'line', id: String(n.current++), p })) setOk(false); };
  const openWin = useCallback(() => { setFilm(false); setWin(true); setAsked(false); if (!rtSend({ type: 'call.glass', callId, w: 'open' })) setOk(false); }, [callId]), closeWin = useCallback(() => setWin(false), []), closeFilm = useCallback(() => setFilm(false), []);
  const draw = () => { for (const p of heart()) { send(p); add(p, true, `m${n.current++}`); } }, wide = Math.min(width - 24, (height - 230) * 0.75), who = { name, hue: hue ?? 190 }, look = String(sent?.stageFilm ?? 'Night train'), c = CAMS[cam], on = film && seen && live;
  const veil = on ? <View pointerEvents="box-none" style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0 }}>
    <View pointerEvents="none" style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, backgroundColor: TINT[look] ?? 'transparent' }} /><View pointerEvents="none" style={{ position: 'absolute', top: 0, left: 0, right: 0, height: height * 0.07, backgroundColor: '#000' }} /><View pointerEvents="none" style={{ position: 'absolute', bottom: 0, left: 0, right: 0, height: height * 0.07, backgroundColor: '#000' }} />
    <Pressable accessibilityRole="button" accessibilityLabel={`${$t(K + 'film_next', 'Next camera')}. ${camName(c.k)}`} onPress={() => setCam((cam + 1) % 4)} style={{ position: 'absolute', top: '32%', bottom: '45%', left: '20%', right: '20%' }} /></View> : null;
  const layer = !live ? null : win && mayWin ? <OverCall title={$t(K + 'win_title', 'One window with {n}').replace('{n}', name)} onClose={closeWin}>
    <View style={{ alignItems: 'center' }}><LivePhoto bare wide={wide} engine="callWindow" navigation={null} real={{ look: true, data: { friend: who, ok, lines } }} onAct={(x, v) => { const p = x === 'line' ? lineOf(v) : null; if (p) send(p); }} /></View>
    <Btn small kind="ghost" title={$t(K + 'win_heart', 'Draw a heart')} onPress={draw} />{ok ? null : <Text accessibilityLiveRegion="polite" style={{ color: '#fff', textAlign: 'center' }}>{$t(K + 'win_alone', '{n} can not see it now: their app has no window, or the line is gone.').replace('{n}', name)}</Text>}
    <Text style={{ color: 'rgba(255,255,255,.75)', textAlign: 'center' }}>{$t(K + 'win_note', 'The figure is drawn. The lines are only in this call and are gone after it.')}</Text></OverCall>
    : film && mayFilm && !seen ? <OverCall title={$t(K + 'film_title', 'Call as a film')} onClose={closeFilm}><View style={{ alignItems: 'center' }}><LivePhoto bare wide={wide} engine="callStage" navigation={null} real={{ look: true, data: { friend: who, hue: mine } }} /></View>
      <Text style={{ color: 'rgba(255,255,255,.75)', textAlign: 'center' }}>{$t(K + 'film_note', 'Only you see this. Nothing is sent or recorded.')}</Text></OverCall>
    : asked && mayWin ? <View pointerEvents="box-none" style={{ position: 'absolute', left: 16, right: 16, top: '42%', alignItems: 'center' }}><Btn small title={$t(K + 'win_asked', '{n} opened the window. Draw together').replace('{n}', name)} onPress={openWin} /></View> : null;
  return { window: live && mayWin ? openWin : null, film: live && mayFilm ? () => setFilm(f => !f) : null, filming: film, layer, /** over the friend's picture, under the buttons */ veil, /** for the friend's picture: near and where to */ cam: on ? { transform: [{ translateX: c.x * width }, { translateY: c.y * height }, { scale: c.z }] } : null };
}

// ---- the street stage (screens/LiveRoom.tsx)
type Street = { shows: Show[]; hoods: { id: string; name: string }[]; mine: { id: string; townId: string | null } | null };
/** Lives of my own Hoods whose host said so. A tap is a real reaction. */
export function StreetDoor({ navigation }: { navigation: any }) {
  const on = useSwitch('streetStage'), [d, setD] = useState<Street | null>(null), [k, setK] = useState<Show | null>(null), [err, setErr] = useState(''), wait = useRef(0), wide = usePageWindow().width - 60;
  const load = useCallback(() => { if (AppState.currentState !== 'background') call<Street>('GET', '/live/street').then(setD).catch(() => {}); }, []);
  useEffect(() => { if (!on) return; load(); const t = setInterval(load, k ? 6000 : 20_000); return () => clearInterval(t); }, [on, load, !!k]);   // eslint-disable-line react-hooks/exhaustive-deps
  if (!on || !(d?.shows.length || k)) return null; const now = k && d?.shows.find(s => s.id === k.id), s = now || k;
  const light = () => { if (!s || s.mine || Date.now() < wait.current) return; call('POST', `/live/${encodeURIComponent(s.id)}/reactions`, { key: 'heart' }).then(() => setErr('')).catch(e => { if (e?.status === 429) wait.current = Date.now() + 3000; setErr(e?.status === 429 ? $t('app.screens.LiveRoom.slow_down', 'Slow down a little') : words(e)); }); };
  return <View style={{ gap: S.sm, marginBottom: S.sm }}><Text style={T.h3}>{$t(K + 'street', 'On the street stage')}</Text>
    {s ? <View style={{ alignItems: 'center', gap: S.sm }}><LivePhoto key={s.id} bare wide={Math.min(wide, 340)} engine="streetStage" navigation={null} real={{ look: true, data: { show: showOf(s, !now) } }} onAct={n => { if (n === 'light') light(); }} />{err ? <Text style={T.small} accessibilityLiveRegion="polite">{err}</Text> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{now ? <Btn small icon="live" title={$t(K + 'street_in', 'Go in')} onPress={() => navigation.navigate('LiveRoom', { id: s.id })} /> : null}{now && !s.mine ? <Btn small kind="ghost" icon="heart" title={$t(K + 'street_light', 'Send a light')} onPress={light} /> : null}<Btn small kind="ghost" title={$t(K + 'close', 'Close')} onPress={() => setK(null)} /></View></View> : null}
    {(d?.shows ?? []).filter(x => x.id !== s?.id).map(x => <Row key={x.id} icon="live" title={x.host} sub={[x.title, x.hood].join(' · ')} onPress={() => { setErr(''); setK(x); }} />)}</View>;
}
/** The host's own yes: this live is for one of my Hoods. */
export function StreetHost({ id }: { id: string }) {
  const on = useSwitch('streetStage'), [d, setD] = useState<Street | null>(null), [err, setErr] = useState(''); const load = useCallback(() => { call<Street>('GET', '/live/street').then(setD).catch(() => {}); }, []); useEffect(() => { if (on) load(); }, [on, load, id]);
  if (!on || !d?.hoods.length || d.mine?.id !== id) return null; const at = d.mine.townId, put = (townId: string | null) => { setErr(''); call('POST', `/live/${encodeURIComponent(id)}/street`, { townId }).then(load).catch(e => setErr(words(e))); };
  return <View style={{ gap: S.sm, marginBottom: S.sm }}><Text style={T.h3}>{$t(K + 'street_host', 'Show this live to one of your Hoods')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{d.hoods.slice(0, 12).map(h => <Chip key={h.id} label={h.name} active={h.id === at} onPress={() => put(h.id === at ? null : h.id)} />)}</View>
    <Note>{$t(K + 'street_note', 'Its members see your name, the title and the name of the Hood, never your place. Tap again to take it back.')}</Note>{err ? <Text style={T.small} accessibilityLiveRegion="polite">{err}</Text> : null}</View>;
}

// ---- fans
function FanRiver({ navigation }: any) {
  const { d, err, again } = useOnce<{ fans: number; names: string[] }>('/me/fans-river'); if (err) return <Failed text={err} again={again} />; if (!d) return <ListLoading />;
  if (!d.fans) return <View style={{ gap: S.sm }}><Text style={T.small}>{$t(K + 'river_none', 'Nobody follows you yet. With your first follower the river gets its first light.')}</Text><Btn title={$t(K + 'river_make', 'Make a post')} onPress={() => navigation.navigate('Create')} /></View>;
  return <View style={{ gap: S.md }}><LivePhoto engine="fanRiver" navigation={navigation} real={{ look: true, data: d }} />{d.names.length ? <Text style={T.small}>{$t(K + 'river_names', 'Said yes to being named: {l}').replace('{l}', d.names.join(', '))}</Text> : null}
    <Note>{$t(K + 'river_note', 'One light for each follower, the real number. A name shows only when that person allowed it on your profile.')}</Note></View>;
}
/** On the page of somebody I follow: may I be named in their river? Off until I say yes. */
export function FanNameRow({ uid }: { uid: string }) {
  const on = useSwitch('fanRiver'), [d, setD] = useState<{ available: boolean; yes: boolean } | null>(null); useEffect(() => { let live = true; setD(null); if (on && uid) call<any>('GET', `/fans/${encodeURIComponent(uid)}/name`).then(r => { if (live) setD(r); }).catch(() => {}); return () => { live = false; }; }, [on, uid]);
  if (!on || !(d?.available || d?.yes)) return null; const put = (yes: boolean) => { const was = d; setD({ ...d, yes }); call('PUT', `/fans/${encodeURIComponent(uid)}/name`, { yes }).catch(() => setD(was)); };
  return <ToggleRow label={$t(K + 'fan_name', 'Show my name in their fan river')} value={d.yes} onChange={put} />;
}

// ---- a stay (screens/TravelRequests.tsx)
/** The key of a stay the owner said yes to, over the first real photo of it. */
export function RoomKeyDoor({ r }: { r: { side: string; kind: string; state: string; item: string; what: string; from: number; until: number } }) {
  const on = useSwitch('roomKey'), nav = useNavigation<any>(), [open, setOpen] = useState(false), [d, setD] = useState<{ album?: string[] } | null>(null), may = on && keyFor(r, Date.now());
  useEffect(() => { if (!open || !may) return; let live = true; setD(null); call<{ item: { pictures?: string[] } }>('GET', `/travel/listings/stay/${encodeURIComponent(r.item)}`).then(x => x.item.pictures?.[0]).then(p => (p ? small(mediaUri(p) ?? p, 540) : null)).catch(() => null).then(p => { if (live) setD(p ? { album: [p, p] } : {}); }); return () => { live = false; }; }, [open, may, r.item]);
  if (!may) return null;
  return <View style={{ gap: S.sm, marginBottom: S.md }}><Btn small kind="ghost" icon="lock" style={{ alignSelf: 'flex-start' }} title={open ? $t(K + 'close', 'Close') : $t(K + 'key_door', 'Turn the key of your stay')} onPress={() => setOpen(!open)} />
    {open ? d ? <><LivePhoto engine="roomKey" navigation={nav} real={{ look: true, data: { stay: r.what.slice(0, 60), day: dayShort(dayOf(r.from)) }, ...d }} /><Note>{$t(K + 'key_note', 'A picture only: no lock is connected to LoopVib. At the stay you show your code, and they let you in.')}</Note></> : <ListLoading /> : null}</View>;
}

/** The person's own photos, their name and their craft. LivePhoto asks for them, and the result goes to Create. */
function SkillFilm(p: any) { return <View style={{ gap: S.md }}><LivePhoto {...p} /><Note>{$t(K + 'skill_note', 'Use photos of work you did yourself. LoopVib adds no promise, price or place to it.')}</Note></View>; }
export const cityPages = (): EnginePage[] => [
  { key: 'walkHome', title: $t(K + 't_walkHome', 'Walk me home'), sub: $t(K + 's_walkHome', 'Friends you choose stay with you on the way'), icon: 'pin', page: WalkPage, own: true },
  { key: 'fanRiver', title: $t(K + 't_fanRiver', 'Fan river'), sub: $t(K + 's_fanRiver', 'Your followers as lights in a river'), icon: 'users', page: FanRiver },
  { key: 'skillReel', title: $t(K + 't_skillReel', 'Film of my work'), sub: $t(K + 's_skillReel', 'Photos of your work, like the start of a film'), icon: 'film', page: SkillFilm },
];
