// Live location in a chat (server live_location.py; switch liveLocation, OFF). One chat the person picks, for a time they pick; it ends by itself.
// The phone sends its place only while LoopVib is open, and a bar says so all the time. Only the newest place is kept on the server, and it goes at the end.
import { vfs, vsp } from '../theme/tokens';
import React, { useCallback, useEffect, useState } from 'react';
import { setBarRoom } from '../lib/barRoom';
import { AppState, Image, Pressable, Text, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { create } from 'zustand';
import { CBtn, CCard, CChip, ct } from './ui';
import { CC } from './theme';
import { S } from '../theme/tokens';
import { call, useSession } from '../lib/api';
import { pinAt, TILE, tilesFor, tileUrl } from '../lib/cityMap';
import { t as $t, useConfig } from '../lib/config';
import { LocationPicker, type PickedPlace } from '../components/LocationPicker';
import { aboutMin, ageOf, choices, kmBetween, LOOK_MS, minutesLeft, running, SEND_MS, type Look, type Share } from '../lib/liveLocation';
import { askPlace } from '../lib/placePerm';
import { MapMark, useMapLook } from '../components/MapLook';
import { FindEachOther } from '../components/engines/live27/roadRide';
import { useTravelOn } from '../lib/travel';
import { clockTime } from '../lib/locale';
import { loopWorn, mainOf, skyColors } from '../theme/skyline';
import { useChat } from './useChat'; import { useShown } from './vault';

type Show = (m: string, err?: boolean) => void;
type Mine = { available: boolean; longest: number; groups: boolean; way?: boolean; seen?: boolean; sharing: Share[] };
const K = 'app.chat.LiveLocation.';
const useSwitch = () => useConfig(x => (x.cfg.features as any).liveLocation === true);
/** What this account shares now, for the bar, the card and the sheet. null = not asked yet. */
const useMine = create<{ of: string | null; d: Mine | null; last: { lat: number; lng: number } | null }>(() => ({ of: null, d: null, last: null }));
const load = async () => { const of = useSession.getState().activeId; if (!of) return; const d = await call<Mine>('GET', '/me/live-location').catch(() => null); if (d && useSession.getState().activeId === of) useMine.setState({ of, d }); };
/** Coordinates only: the phone maker's service isn't asked for the place's name. */
async function point(): Promise<{ lat: number; lng: number } | null> {
  const L = require('expo-location'); let t: any;
  const p = await Promise.race([L.getCurrentPositionAsync({ accuracy: L.Accuracy.High }).catch(() => null), new Promise(r => { t = setTimeout(() => r(null), 12_000); })]).finally(() => clearTimeout(t)) as any;
  if (!p) return null; const at = { lat: p.coords.latitude, lng: p.coords.longitude }; useMine.setState({ last: at }); return at;
}
const clock = (ms: number) => clockTime(new Date(ms));
const timeName = (m: number) => (m < 60 ? $t(K + 'minutes', '{n} minutes').replace('{n}', String(m)) : m === 60 ? $t(K + 'hour', '1 hour') : $t(K + 'hours', '{n} hours').replace('{n}', String(m / 60)));

/** May this chat show "Live location"? The server decides who; one switch off and nothing is asked. */
export function useLiveHere(group: boolean): boolean {
  const on = useSwitch(), of = useSession(s => s.activeId), m = useMine(); useEffect(() => { if (on && of !== useMine.getState().of) load(); }, [on, of]);
  return on && m.of === of && m.d?.available === true && (!group || m.d.groups);
}

/** Who sees me now, for the map page: the running shares and the way to end them. null = the part is off for this person. */
export function useSharing(): { list: Share[]; stop: (id?: string) => Promise<void> } | null {
  const on = useLiveHere(false), d = useMine(s => s.d); const [, tick] = useState(0); useEffect(() => { if (!on) return; void load(); const id = setInterval(() => tick(x => x + 1), 30_000); return () => clearInterval(id); }, [on]);
  if (!on || !d) return null;
  return { list: running(d.sharing, Date.now()), stop: async id => { await call('POST', id ? `/live-location/${encodeURIComponent(id)}/stop` : '/me/live-location/stop'); await load(); } };
}

/** The way to a visit at home: the same share, from the visit's page. The server ends it at the door. */
export async function shareWith(cid: string, minutes: number): Promise<void> {
  if (!(await askPlace(require('expo-location'))).granted) throw new Error($t(K + 'no_perm', 'Location is off for LoopVib. Switch it on in your phone settings.'));
  const at = await point(); if (!at) throw new Error($t(K + 'no_fix', "Couldn't find your place. Try again near a window or outside."));
  await call('POST', `/conv/${cid}/live-location`, { ...at, minutes }); await load();
}

export function LiveAsk({ cid, onClose, show, coded }: { coded?: boolean; cid: string; onClose: () => void; show: Show }) {
  const d = useMine(s => s.d), can = choices(d?.longest ?? 480); const [min, setMin] = useState(can.includes(60) ? 60 : can[0] ?? 15); const [busy, setBusy] = useState(false), [goal, setGoal] = useState<PickedPlace | null>(null), [pick, setPick] = useState(false), [tell, setTell] = useState(true);
  const go = async () => {
    if (busy) return; setBusy(true);
    try {
      if (!(await askPlace(require('expo-location'))).granted) return show($t(K + 'no_perm', 'Location is off for LoopVib. Switch it on in your phone settings.'), true);
      const at = await point(); if (!at) return show($t(K + 'no_fix', "Couldn't find your place. Try again near a window or outside."), true);
      await call('POST', `/conv/${cid}/live-location`, { ...at, minutes: min, ...(goal && goal.lat != null && goal.lng != null ? { goal: { name: goal.place.slice(0, 80), lat: goal.lat, lng: goal.lng }, tell } : {}) }); await load(); onClose();
    } catch (e: any) { show(e.message, true); } finally { setBusy(false); }
  };
  return <CCard style={{ gap: S.sm, marginBottom: S.sm }}>
    <Text style={ct.h3}>{$t(K + 'ask', 'Share my live location')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{can.map(m => <CChip key={m} label={timeName(m)} active={min === m} onPress={() => setMin(m)} />)}</View>
    {d?.way ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><CChip icon="pin" label={goal ? $t(K + 'way_to', 'On my way to {p}').replace('{p}', goal.place) : $t(K + 'way', "I'm on my way")} active={!!goal} onPress={() => (goal ? setGoal(null) : setPick(true))} />
      {goal ? <CChip label={$t(K + 'tell', 'Tell this chat when I am there')} active={tell} onPress={() => setTell(!tell)} /> : null}</View> : null}
    {pick ? <LocationPicker exact visible onClose={() => setPick(false)} onPick={p => { setPick(false); if (p && p.lat != null && p.lng != null) setGoal(p); else if (p) show($t(K + 'no_point', 'We know the name but not the point on the map. Choose another place.'), true); }} /> : null}
    <Text style={ct.small}>{$t(K + 'why', 'Only this chat can see it. It stops by itself, and you can stop it at any moment. It updates while LoopVib is open.')}{d?.seen ? ' ' + $t(K + 'you_see', 'You see who opened it, until one day after the end.') : ''}{coded ? ' ' + $t(K + 'not_coded', "Your place goes through LoopVib's server: it isn't end-to-end encrypted like your words here.") : ''}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><CBtn small title={busy ? $t(K + 'finding', 'Finding your place…') : $t(K + 'start', 'Start sharing')} disabled={busy} onPress={go} /><CBtn small kind="ghost" title={$t(K + 'close', 'Close')} onPress={onClose} /></View>
  </CCard>;
}

/** Also the buyer's map of the shop (shop/ShopTrack.tsx). youName: the second pin's word. */
export function Map({ at, you, bg, letter, tall, youName }: { youName?: string; at: { lat: number; lng: number }; you: { lat: number; lng: number } | null; bg?: Look['map']; letter: string; tall: boolean }) {
  const [w, setW] = useState(0), look = useMapLook(); const h = tall ? 300 : 150, z = 15, r = look ? 20 : 16; if (!bg?.url) return null;
  const pin = (p: { lat: number; lng: number }, t: string, c: string) => { const a = pinAt(p, at, z, w, h); return a.left < 0 || a.top < 0 || a.left > w || a.top > h ? null
    : <View key={t} style={{ position: 'absolute', left: a.left - r, top: a.top - r, minWidth: r * 2, height: r * 2, borderRadius: r, paddingHorizontal: vsp(6), alignItems: 'center', justifyContent: 'center', backgroundColor: c, borderWidth: look ? 3 : 2, borderColor: '#fff' }}><Text style={{ color: '#fff', fontWeight: '800', fontSize: vfs(13) }}>{t}</Text></View>; };
  return <View onLayout={e => setW(Math.round(e.nativeEvent.layout.width))} style={{ height: h, borderRadius: look ? 18 : 16, overflow: 'hidden', backgroundColor: CC.line }}>
    {w ? tilesFor(at, z, w, h, 24).map(t => <Image key={`${t.z}/${t.x}/${t.y}`} source={{ uri: tileUrl(bg.url, t) }} accessible={false} style={{ position: 'absolute', left: t.left, top: t.top, width: TILE + 0.5, height: TILE + 0.5 }} />) : null}
    {w && you ? pin(you, youName ?? $t(K + 'you', 'You'), look ? '#143A9E' : '#1F5FD6') : null}{w ? pin(at, letter, look ? '#2A66FA' : '#5A55E0') : null}
    {look ? <View pointerEvents="none" style={{ position: 'absolute', left: 6, bottom: 6 }}><MapMark name="VibeMap" /></View> : null}
    {bg.credit ? <Text style={{ position: 'absolute', ...(look ? { right: 6, bottom: 6, maxWidth: '55%' } : { left: 6, bottom: 4 }), fontSize: vfs(10), color: '#14161c', backgroundColor: '#ffffffcc', paddingHorizontal: vsp(4), borderRadius: 4 }}>{bg.credit}</Text> : null}
  </View>;
}

/** Only on the sharer's own card: who of the chat opened it, and when first. */
function Openers({ list }: { list?: { name: string; at: number }[] }) {
  if (!list) return null;
  return <Text style={ct.small}>{list.length ? $t(K + 'opened', 'Opened by {p}').replace('{p}', list.map(x => `${x.name}, ${clock(x.at)}`).join(' · ')) : $t(K + 'not_opened', 'Nobody has opened it yet')}</Text>;
}

/** Under the message that started it: the map while it runs, one line after. */
export function LiveCard({ sid, until, me, show, conv }: { sid: string; until: number; me: boolean; show: Show; conv?: string }) {
  const lk = useMapLook(), on = useSwitch(), nav = useNavigation<any>(), maps = useTravelOn('travelMap', 'hush'), last = useMine(s => s.last), sharing = useMine(s => s.d?.sharing); const [d, setD] = useState<Look | null>(null), [tall, setTall] = useState(false), [busy, setBusy] = useState(false), [now, setNow] = useState(Date.now());
  const look = useCallback(() => { if (AppState.currentState !== 'active') return; setNow(Date.now()); call<Look>('GET', `/live-location/${encodeURIComponent(sid)}`).then(setD).catch((e: any) => { if (e?.status === 404) setD(null); }); }, [sid]);
  const live = on && until > now && d?.live !== false;
  useEffect(() => { if (!on) return; look(); }, [on, look]); useEffect(() => { if (!live) return; const t = setInterval(look, LOOK_MS); return () => clearInterval(t); }, [live, look]);
  const box = { gap: S.sm, marginTop: S.xs, alignSelf: me ? 'flex-end' : 'flex-start', width: 280, maxWidth: '100%' } as const;
  if (!on || !d) return null;
  if (!live || d.lat == null || d.lng == null) return <CCard style={box}><Text style={ct.small}>{$t(K + 'ended', 'Live location ended')}</Text>{me ? <Openers list={d.seen} /> : null}</CCard>;
  const at = { lat: d.lat, lng: d.lng }, a = ageOf(d.at ?? now, now), km = !me && last ? kmBetween(last, at) : null;
  const stop = async () => { if (busy) return; setBusy(true); try { await call('POST', `/live-location/${encodeURIComponent(sid)}/stop`); await load(); look(); } catch (e: any) { show(e.message, true); } finally { setBusy(false); } };
  return <CCard style={box}>
    <Map at={at} you={me ? null : last} bg={d.map} letter={(d.name ?? '?').trim().charAt(0).toUpperCase() || '?'} tall={tall} />
    {d.goal ? <Text style={ct.h3}>{[$t(K + 'way_to', 'On my way to {p}').replace('{p}', d.goal.name), d.metres != null ? $t(K + 'about', 'about {n} min').replace('{n}', String(aboutMin(d.metres))) : ''].filter(Boolean).join(', ')}</Text> : null}
    {/* green while the phone still tells, amber when the place is old */}
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}>{lk ? <View accessible={false} style={{ width: 12, height: 12, borderRadius: 6, backgroundColor: a.kind === 'now' ? '#17D39A' : '#FFB21E' }} /> : null}<Text style={d.goal ? ct.small : ct.h3}>{$t(K + 'until', 'Live until {t}').replace('{t}', clock(d.until))}</Text></View>
    <Text style={ct.small}>{a.kind === 'now' ? $t(K + 'now', 'Updated just now') : (a.kind === 'min' ? $t(K + 'ago', 'Updated {n} min ago') : $t(K + 'old', 'Last place, {n} min ago. Their app may be closed.')).replace('{n}', String(a.n))}{km == null ? '' : ` · ${$t(K + 'away', '{n} km away').replace('{n}', km < 10 ? km.toFixed(1) : String(Math.round(km)))}`}</Text>
    {me ? <Openers list={d.seen} /> : d.tells ? <Text style={ct.small}>{$t(K + 'tells', '{p} can see that you opened this').replace('{p}', d.name ?? '')}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
      {d.map?.url ? <CBtn small kind="ghost" title={tall ? $t(K + 'smaller', 'Smaller map') : $t(K + 'bigger', 'Bigger map')} onPress={() => setTall(!tall)} /> : null}
      {maps ? <CBtn small kind="ghost" title={$t(K + 'open', 'Open in VibeMap')} onPress={() => nav.navigate('CityMap', at)} /> : null}
      {me ? <CBtn small kind="ghost" title={$t(K + 'stop', 'Stop sharing')} disabled={busy} onPress={stop} /> : null}
    </View>
    {!me && conv ? <FindEachOther sid={sid} mine={running(sharing ?? [], now).filter(x => x.convId === conv).sort((x, y) => y.until - x.until)[0]?.id} me={last} at={at} name={d.name ?? ''} /> : null}
  </CCard>;
}

/** Over every page while this account shares, below the page's own top buttons (it covered the call buttons of a chat): the visible sign, the sending, and Stop. */
export function LiveShareHost() {
  const on = useSwitch(), of = useSession(s => s.activeId), m = useMine(), top = useSafeAreaInsets().top; const [now, setNow] = useState(Date.now()), [err, setErr] = useState(false), [open, setOpen] = useState(false); const convs = useChat(s => s.convs), shown = useShown(); const list = m.of === of ? running(m.d?.sharing ?? [], now) : []; const n = list.length;
  useEffect(() => { useMine.setState({ of: null, d: null, last: null }); if (on && of) load(); }, [on, of]);
  useEffect(() => {
    if (!n) return; let busy = false;
    const send = async () => {
      setNow(Date.now()); if (busy || AppState.currentState !== 'active') return; busy = true;
      try { const at = await point(); if (at) for (const s of running(useMine.getState().d?.sharing ?? [], Date.now())) { const r = await call<{ live: boolean }>('PUT', `/live-location/${encodeURIComponent(s.id)}`, at).catch(() => null); if (r && !r.live) await load(); } } finally { busy = false; }
    };
    send(); const t = setInterval(send, SEND_MS); const a = AppState.addEventListener('change', s => { if (s === 'active') send(); }); return () => { clearInterval(t); a.remove(); };
  }, [n, of]);
  useEffect(() => { if (!n) setBarRoom(0); return () => setBarRoom(0); }, [n]);
  if (!n) return null;
  const stop = () => { setErr(false); call('POST', '/me/live-location/stop').then(load).catch(() => setErr(true)); };
  const one = (id: string) => { setErr(false); call('POST', `/live-location/${encodeURIComponent(id)}/stop`).then(load).catch(() => setErr(true)); };
  const left = minutesLeft(Math.max(...list.map(s => s.until)), now), ground = loopWorn() ? mainOf(skyColors('hush', 'light')).fill : '#5A55E0';
  return <View pointerEvents="box-none" style={{ position: 'absolute', left: 0, right: 0, top: top + 72, alignItems: 'center' }}>
    <View onLayout={e => setBarRoom(e.nativeEvent.layout.height + 16)} accessibilityLiveRegion="polite" style={{ flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'flex-end', columnGap: S.sm, maxWidth: '94%', backgroundColor: ground, borderRadius: 22, paddingLeft: vsp(14), paddingRight: vsp(6), paddingVertical: vsp(4) }}>
      <Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(13), flexGrow: 1, flexShrink: 1, flexBasis: 130 }}>{err ? $t(K + 'not_stopped', "Couldn't stop it. Try again.") : $t(K + 'bar', 'Sharing your live location, {n} min left').replace('{n}', String(left))}</Text>
      {/* white on the bar's own colour: the ghost button writes in the page's dark ink */}
      {n > 1 ? <Pressable accessibilityRole="button" accessibilityState={{ expanded: open }} onPress={() => setOpen(!open)} style={{ minHeight: 44, justifyContent: 'center', paddingHorizontal: vsp(10) }}><Text style={{ color: '#fff', fontWeight: '700', fontSize: vfs(13), textDecorationLine: 'underline' }}>{open ? $t(K + 'close', 'Close') : $t(K + 'who_sees', 'Who sees it')}</Text></Pressable> : null}
      <Pressable accessibilityRole="button" onPress={stop} style={{ minHeight: 44, justifyContent: 'center', paddingHorizontal: vsp(12) }}><Text style={{ color: '#fff', fontWeight: '800', fontSize: vfs(15) }}>{n > 1 ? $t(K + 'stop_all', 'Stop all') : $t(K + 'stop_short', 'Stop')}</Text></Pressable></View>
    {open && n > 1 ? <CCard style={{ width: '94%', maxWidth: 420, marginTop: S.xs, gap: S.sm }}>{list.map(s => { const name = (shown(s.convId) ? convs.find(c => c.id === s.convId)?.title : null) ?? $t(K + 'a_chat', 'A chat'); return (
      <View key={s.id} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}><View style={{ flex: 1, minWidth: 0 }}><Text style={ct.h3} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{name}</Text><Text style={ct.small}>{$t(K + 'until', 'Live until {t}').replace('{t}', clock(s.until))}</Text></View>
        <CBtn small kind="ghost" title={$t(K + 'stop_short', 'Stop')} onPress={() => one(s.id)} /></View>); })}</CCard> : null}</View>;
}
