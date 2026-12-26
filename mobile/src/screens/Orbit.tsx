// Orbit Map (v7 §12): share your location with chosen Hush friends for a limited time, then it stops by itself.
// Approximate (~1 km) by default; precise only if you pick it. No history is kept. Your position is sent while this
// screen is open (and once when you start), so friends see "updated N min ago" instead of silent tracking.
// Server: /orbit/* (features.orbit, off until the admin enables it). Also exports <OrbitActivePill/> for module headers.
import { FirstLine } from '../components/Glyph';
import { linkInk } from '../lib/linkInk';
import { ListLoading, EmptyNote } from '../components/ListStates';
import { vsp } from '../theme/tokens';
import { svgFace } from '../theme/skylineFonts';
import { askPlace } from '../lib/placePerm';
import { Ev } from '../lib/motionEvent';
import { usePulled } from '../lib/usePulled';
import { t as $t } from '../lib/config';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { View, Text, Pressable, ActivityIndicator } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import * as Location from 'expo-location';
import { C, R, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Chip, Avatar, LoadError, Tag, ToggleRow, useToast } from '../components/UI';
import { Icon } from '../components/Icon';
import { MapPreview } from '../components/LocationPicker';
import { call, online } from '../lib/api';
import { outgoing } from '../lib/orbitPos';
import { ago } from '../lib/util';
import Svg, { Circle, Text as SvgText } from 'react-native-svg';
import { useConfig, useSwitch } from '../lib/config';
import { FriendMap } from '../components/engines/FriendMap';
import { distanceWords, dot, type At } from '../lib/friendRadar';

type U = { id: string; handle: string; name: string; hue: number; avatar?: string | null };
type Share = { id: string; viewer: U; precision: 'approx' | 'precise'; startedAt: number; expiresAt: number; /** friendMapAreas: metres */ area?: number };
type Incoming = { id: string; owner: U; precision: 'approx' | 'precise'; expiresAt: number; position: { lat: number; lng: number; at: number; stale: boolean; area?: number } | null };
type Status = { enabled: boolean; ttlOptionsMin: number[]; maxViewers: number; mine: { active: boolean; lastUpdate: number | null; shares: Share[] }; withMe: Incoming[]; /** friendMapAreas: how large an approximate place is now, and what the admin lets friends show */ area?: number; show?: string };

const left = (t: number) => { const m = Math.max(0, Math.round((t - Date.now()) / 60000)); return m >= 60 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${m} min`; };
const span = (m: number) => (m >= 60 ? `${m / 60} h` : `${m} min`);
async function here(): Promise<{ lat: number; lng: number } | null> {
  const p = await askPlace(Location); if (!p.granted) return null;
  const c = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced }); return { lat: c.coords.latitude, lng: c.coords.longitude };
}

/** Small "you're sharing" indicator for Hush/Glow headers. Renders nothing when not sharing. */
export function OrbitActivePill({ navigation }: { navigation: any }) {
  const [s, setS] = useState<Status['mine'] | null>(null);
  useFocusEffect(useCallback(() => {
    let live = true; const tick = () => online() && call<Status>('GET', '/orbit/status').then(d => live && setS(d.mine)).catch(() => {});
    tick(); const t = setInterval(tick, 60_000); return () => { live = false; clearInterval(t); };
  }, []));
  if (!s?.active) return null;
  const end = Math.max(...s.shares.map(x => x.expiresAt));
  return <Pressable hitSlop={{ top: 9, bottom: 9, left: 4, right: 4 }} onPress={() => navigation.navigate('Orbit')} accessibilityRole="button" accessibilityLabel={`Sharing your location, ends in ${left(end)}. Open Orbit Map`}
    style={{ flexDirection: 'row', alignItems: 'center', gap: 6, backgroundColor: C.mintSoft, borderRadius: R.pill, paddingHorizontal: vsp(12), paddingVertical: vsp(6) }}>
    <Icon name="pin" size={14} color={C.ink} /><Text style={[T.tiny, { color: C.ink }]}>{$t("app.screens.Orbit.sharing_location", "SHARING LOCATION ·")} {left(end).toUpperCase()}</Text></Pressable>;
}

export function Orbit({ navigation }: any) {
  const [st, setSt] = useState<Status | null>(null); const [err, setErr] = useState('');
  const [friends, setFriends] = useState<U[]>([]); const [friendsErr, setFriendsErr] = useState<string | null>(null); const [friendsDone, setFriendsDone] = useState(false); const [pick, setPick] = useState<string[]>([]);
  const [ttl, setTtl] = useState<number | null>(null); const [precise, setPrecise] = useState(false); const [busy, setBusy] = useState(false);
  const { show, toast } = useToast(); const putFailed = useRef(false); const watch = useRef<Location.LocationSubscription | null>(null);

  const load = useCallback(() => {
    if (!online()) { setErr('Sign in to use Orbit Map.'); return; }
    setErr(''); call<Status>('GET', '/orbit/status').then(d => { setSt(d); setErr(''); setTtl(t => t ?? d.ttlOptionsMin[1] ?? d.ttlOptionsMin[0]); }).catch(e => setErr(e.message));
    call<{ friends: U[] }>('GET', '/friends').then(d => { setFriends(d.friends); setFriendsErr(null); setFriendsDone(true); }).catch(e => setFriendsErr(e?.message || 'Could not load your friends'));
  }, []);
  usePulled(load);
  useFocusEffect(load);
  const running = useRef<Share[]>([]); running.current = st?.mine.shares ?? [];   // the watcher reads today's shares, not those of when it began

  // While this screen is open and I'm sharing: send my position (server keeps only the latest, throttled to 10 s).
  useEffect(() => {
    if (!st?.enabled || !st.mine.active) { watch.current?.remove(); watch.current = null; return; }
    let gone = false;
    Location.getForegroundPermissionsAsync().then(p => {
      if (!p.granted || gone || watch.current) return;
      Location.watchPositionAsync({ accuracy: Location.Accuracy.Balanced, timeInterval: 30_000, distanceInterval: 50 },
        pos => { const out = outgoing({ lat: pos.coords.latitude, lng: pos.coords.longitude }, running.current); if (!out) return; call('PUT', '/orbit/me/location', out).then(() => { putFailed.current = false; })
          .catch(e => { if (!putFailed.current) show(`Couldn't update your location — friends may see an old spot (${e?.message ?? 'network error'})`, 'err'); putFailed.current = true; }); })
        .then(w => { if (gone) w.remove(); else watch.current = w; });
    });
    return () => { gone = true; watch.current?.remove(); watch.current = null; };
  }, [st?.enabled, st?.mine.active]);

  const start = async () => {
    if (!pick.length || !ttl) return;
    setBusy(true);
    try {
      const pos = await here();
      if (!pos) { show('Location permission is off — Orbit needs it only while you share', 'err'); return; }
      const out = outgoing(pos, [...running.current, precise ? { precision: 'precise' } : { precision: 'approx', area: st?.area }]);
      if (!out) { show($t("app.screens.Orbit.no_usable_position", "Your phone gave no usable position. Nothing was sent."), 'err'); return; }
      setSt(await call<Status>('POST', '/orbit/shares', { viewerIds: pick, ttlMin: ttl, precision: precise ? 'precise' : 'approx', ...out }));
      setPick([]); show(`Sharing for ${span(ttl)} — it stops by itself`);
    } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  const stop = async (id?: string) => {
    try { await call('DELETE', id ? `/orbit/shares/${id}` : '/orbit/shares'); load(); show(id ? 'Stopped' : 'Stopped sharing with everyone'); } catch (e: any) { show(e.message, 'err'); }
  };

  const areas = useSwitch('friendMapAreas');
  const mine = st?.mine; const sharingWith = new Set(mine?.shares.map(s => s.viewer.id));
  return (
    <Screen>
      <Header title={$t("app.screens.Orbit.orbit_map", "Orbit Map")} sub={$t("app.screens.Orbit.share_where_you_are_with_friends_for_a_l", "Share where you are with friends, for a little while")} />
      {err ? <LoadError msg={err} onRetry={load} /> : !st ? <ListLoading style={{ marginTop: S.xl }} /> : <>
        <Card>
          <View style={{ flexDirection: 'row', gap: S.md, alignItems: 'flex-start' }}>
            <FirstLine of={T.small.fontSize}><Icon name="shield" size={20} color={C.violet} /></FirstLine>
            <Text style={[T.small, { flex: 1 }]}>{st.area ? $t("app.screens.Orbit.only_friends_area", "Only friends you pick can see you, only until the timer ends. They see an area of about {n} m, never the spot, unless you choose precise. Your location is updated while this screen is open; nothing is kept after sharing stops. LoopVib staff can't see where you are.").replace('{n}', String(st.area)) : $t("app.screens.Orbit.only_friends_you_pick_can_see_you_only_u", "Only friends you pick can see you, only until the timer ends. Approximate area (about 1 km) unless you choose precise. Your location is updated while this screen is open; nothing is kept after sharing stops. LoopVib staff can't see where you are.")}</Text>
          </View>
        </Card>

        {mine?.active ? (
          <Card style={{ marginTop: S.md, backgroundColor: C.mintSoft }}>
            <Ev motionKey="hush.live_pin" kind="pop"><Text style={T.h3}>{$t("app.screens.Orbit.you_re_sharing_your_location", "You’re sharing your location")}</Text></Ev>
            <Text style={[T.small, { marginTop: 2 }]}>{mine.lastUpdate ? `Last sent ${ago(mine.lastUpdate)}` : 'Waiting for your first position'}</Text>
            {mine.shares.map(s => (
              <View key={s.id} style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, marginTop: S.md }}>
                <Avatar name={s.viewer.name} hue={s.viewer.hue} uri={s.viewer.avatar ?? undefined} size={34} />
                <View style={{ flex: 1 }}><Text style={T.body}>{s.viewer.name}</Text><Ev motionKey="hush.r72_orbit_location_sharing_share_ends_soon_ring" kind="pop" when={s.expiresAt - Date.now() < 300000}><Ev motionKey="hush.share_timer" kind="pop" trigger={s.expiresAt}><Text style={T.small}>{s.precision === 'precise' ? 'Precise' : s.area ? $t("app.screens.Orbit.area_of", "Area of about {n} m").replace('{n}', String(s.area)) : 'Approximate'} · ends in {left(s.expiresAt)}</Text></Ev></Ev></View>
                <Btn small kind="ghost" title={$t("app.screens.Orbit.stop", "Stop")} onPress={() => stop(s.id)} />
              </View>))}
            <Btn kind="danger" title={$t("app.screens.Orbit.stop_sharing_with_everyone", "Stop sharing with everyone")} onPress={() => stop()} style={{ marginTop: S.md }} />
          </Card>) : null}

        {st.enabled && st.show === 'Nothing' ? <Card style={{ marginTop: S.md }}><Text style={T.body}>{$t("app.screens.Orbit.hidden_now", "Friends' places are hidden right now, so you can't start sharing.")}</Text></Card> : st.enabled ? (
          <Card style={{ marginTop: S.md }}>
            <Ev motionKey="hush.stop_sharing" kind="pop" when={!mine?.active} trigger={!!mine?.active}><Text style={T.h3}>{mine?.active ? 'Add friends' : 'Share my location'}</Text></Ev>
            {friendsErr && !friends.length ? <View style={{ marginTop: S.sm }}><Text style={[T.small, { color: C.danger }]}>{friendsErr}</Text><Btn small kind="ghost" title={$t("app.screens.Orbit.try_again", "Try again")} onPress={load} style={{ marginTop: 6 }} /></View>
              : !friends.length ? (friendsDone ? <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.Orbit.orbit_works_with_hush_friends_add_friend", "Orbit works with Hush friends. Add friends first.")}</Text> : <ListLoading style={{ marginTop: S.sm }} />) : (
              <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
                {friends.map(f => { const on = pick.includes(f.id);
                  return <Chip key={f.id} label={f.name + (sharingWith.has(f.id) ? ' ·  sharing' : '')} active={on}
                    onPress={() => setPick(p => on ? p.filter(x => x !== f.id) : p.length >= st.maxViewers ? p : [...p, f.id])} />; })}
              </View>)}
            <Text style={[T.tiny, { marginTop: S.md }]}>{$t("app.screens.Orbit.for_how_long", "FOR HOW LONG")}</Text>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.xs }}>{st.ttlOptionsMin.map(m => <Chip key={m} label={span(m)} active={ttl === m} onPress={() => setTtl(m)} />)}</View>
            <View style={{ marginTop: S.md }}><ToggleRow label={$t("app.screens.Orbit.precise_location_about_10_m_off_means_ap", "Precise location (about 10 m) — off means approximate area")} value={precise} onChange={setPrecise} /></View>
            <Btn title={busy ? 'Starting…' : `Share with ${pick.length || 'friends'}`} icon="pin" disabled={busy || !pick.length || !ttl} onPress={start} style={{ marginTop: S.md }} />
          </Card>) : (
          <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t("app.screens.Orbit.orbit_map_is_off_right_now", "Orbit Map is off right now")}</Text><Text style={[T.small, { marginTop: 4 }]}>{$t("app.screens.Orbit.it_will_appear_here_when_it_s_available_", "It will appear here when it’s available. Nothing is shared while it’s off.")}</Text></Card>)}

        <Text style={[T.tiny, { marginTop: S.xl, marginBottom: S.sm }]}>{$t("app.screens.Orbit.friends_sharing_with_you", "FRIENDS SHARING WITH YOU")}</Text>
        {areas ? <FriendMap withMe={st.withMe} reload={load} locate={here} say={show} /> : <FriendRadar withMe={st.withMe} />}
        {!st.withMe.length ? <Text style={T.small}>{$t("app.screens.Orbit.no_one_is_sharing_with_you_right_now", "No one is sharing with you right now.")}</Text> : st.withMe.map(s => (
          <Card key={s.id} style={{ marginBottom: S.md }}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, marginBottom: S.sm }}>
              <Avatar name={s.owner.name} hue={s.owner.hue} uri={s.owner.avatar ?? undefined} size={36} />
              <View style={{ flex: 1 }}><Text style={T.h3}>{s.owner.name}</Text>
                <Text style={T.small}>{s.position ? `Updated ${ago(s.position.at)}` : st.enabled ? 'No position yet' : 'Paused'} · ends in {left(s.expiresAt)}</Text></View>
              {s.position?.stale ? <Tag label={$t("app.screens.Orbit.old", "OLD")} color={C.inkSoft} bg={C.line} /> : <Tag label={s.precision === 'precise' ? 'PRECISE' : 'APPROX'} />}
            </View>
            {s.position ? <Ev motionKey="hush.r72_orbit_location_sharing_friend_dot_glide" kind="slide" trigger={s.position.at}><MapPreview lat={s.position.lat} lng={s.position.lng} name={`${s.owner.name} — ${s.precision === 'precise' ? 'here' : 'around here'}`} h={140} /></Ev> : null}
            <Pressable hitSlop={{ top: 13, bottom: 13, left: 12, right: 12 }} onPress={() => stop(s.id)} accessibilityRole="button" style={{ marginTop: S.sm }}><Text style={[T.small, { color: linkInk() }]}>{$t("app.screens.Orbit.hide_from_my_list", "Hide from my list")}</Text></Pressable>
          </Card>))}
      </>}
      {toast}
    </Screen>
  );
}

/** R164 friend map (features.friendMap, strict OFF): the people sharing with me, around me by direction and distance. My position is read
 *  only when I tap, kept only on this screen and never sent. Only the positions they already share with me, as precisely as they share. */
function FriendRadar({ withMe }: { withMe: Incoming[] }) {
  const on = useConfig(s => (s.cfg.features as any).friendMap === true); const [me, setMe] = useState<At | null>(null); const [no, setNo] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const shown = withMe.filter(s => s.position && !s.position.stale);
  if (!on || !shown.length) return null;
  if (!me) return <Card style={{ marginBottom: S.md }}>
    <Text style={T.small}>{$t("app.screens.Orbit.friend_map_ask", "See the people sharing with you around you. Your position is used on this phone only and isn't sent.")}</Text>
    <Btn small icon="compass" title={busy ? $t("app.screens.Orbit.friend_map_finding", "Finding you…") : $t("app.screens.Orbit.friend_map_show", "Show the friend map")} disabled={busy} style={{ marginTop: S.sm }}
      onPress={() => { setBusy(true); setNo(null); here().then(p => (p ? setMe(p) : setNo($t("app.screens.Orbit.friend_map_no_location", "Location is off, so the map can't be drawn.")))).catch(() => setNo($t("app.screens.Orbit.friend_map_no_location", "Location is off, so the map can't be drawn."))).finally(() => setBusy(false)); }} />
    {no ? <Text style={[T.small, { color: C.danger, marginTop: S.xs }]}>{no}</Text> : null}
  </Card>;
  const r = 140; const pts = shown.map(s => ({ s, ...dot(me, s.position!, r) }));
  return <Card style={{ marginBottom: S.md, alignItems: 'center' }}>
    <Ev motionKey="hush.r72_orbit_location_sharing_friend_dot_glide" kind="pop" trigger={pts.length}>
      <Svg width={r * 2} height={r * 2} accessibilityLabel={pts.map(p => `${p.s.owner.name} ${distanceWords(p.km, p.s.precision === 'precise')}`).join(', ')}>
        {[0.33, 0.66, 1].map(f => <Circle key={f} cx={r} cy={r} r={(r - 2) * f} stroke={C.line} strokeWidth={1} fill="none" />)}
        <Circle cx={r} cy={r} r={7} fill={C.violet} />
        {pts.map(p => <React.Fragment key={p.s.id}><Circle cx={p.x} cy={p.y} r={8} fill={C.money} /><SvgText x={p.x + 11} y={p.y + 4} fontSize={12} fontFamily={svgFace()} fill={C.ink}>{p.s.owner.name.split(' ')[0]}</SvgText></React.Fragment>)}
      </Svg></Ev>
    {pts.map(p => <Text key={p.s.id} style={T.small}>{p.s.owner.name} · {distanceWords(p.km, p.s.precision === 'precise')}</Text>)}
    <Btn small kind="ghost" title={$t("app.screens.Orbit.friend_map_hide", "Hide the map")} onPress={() => setMe(null)} style={{ marginTop: S.sm }} />
  </Card>;
}
