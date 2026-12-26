// R167-08 VibeCapsule, Glow part (tab vibeloop7): capsules to myself and on my own Drop (GET/POST /vibe-capsules). A capsule into a chat is a planned
// message (tab vibeloop2's chat). features.vibeCapsule (strict OFF), Time Capsules' own switch and my own off, asked by the server.
import { sayWith } from '../lib/sayWith';
import { useSectionOn } from '../lib/useSection';
import React, { useEffect, useState } from 'react';
import { askPlace } from '../lib/placePerm';
import { Text } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { Mo } from '../lib/motionKit';
import { PageLink } from '../ideas/Hooks';
import { Btn, Field, Header, LoadState, Row, Screen } from '../components/UI';
import { S, T } from '../theme/tokens';
import { capsulePlaceOn, vibeCapsuleOn, within } from '../lib/vibeModules';
import * as Location from 'expo-location';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { date } from '../lib/locale';

type Cap = { id: string; title: string; unlockAt: number; sealed: boolean; text: string | null; postId?: string | null };
const WEEK = 7 * 86_400_000;
const SPOTS = 'vl.capsulePlaces';   // capsule id -> the place's position, kept on this phone only (the server has only its id and name)
type Spot = { placeId: string; name: string; lat: number; lng: number };

export function VibeCapsules({ route, navigation }: any) {
  const on = useConfig(s => vibeCapsuleOn(s.cfg.features)); const postId: string | undefined = route?.params?.postId; const more = useSectionOn('Capsules');
  const [d, setD] = useState<Cap[] | null>(null); const [err, setErr] = useState<string | null>(null); const [title, setTitle] = useState(''); const [text, setText] = useState('');
  const load = () => { if (!online()) return; setErr(null); call<{ items: Cap[] }>('GET', '/vibe-capsules').then(r => setD(r.items)).catch(e => setErr(e?.message ?? 'Could not load')); };
  useEffect(() => { if (on) load(); }, [on]);
  const placeOn = useConfig(s => capsulePlaceOn(s.cfg.features)); const [q, setQ] = useState(''); const [found, setFound] = useState<Spot[]>([]); const [spot, setSpot] = useState<Spot | null>(null); const [spots, setSpots] = useState<Record<string, Spot>>({});
  useEffect(() => { AsyncStorage.getItem(SPOTS).then(v => setSpots(v ? JSON.parse(v) : {})).catch(() => {}); }, []);
  const find = () => call<{ items: any[] }>('GET', `/places/search?q=${encodeURIComponent(q)}`).then(r => setFound(r.items.filter(x => x.placeId && typeof x.lat === 'number').map(x => ({ placeId: x.placeId, name: x.name, lat: x.lat, lng: x.lng })))).catch(e => setErr(e?.message ?? 'Could not search'));
  const keep = async (id: string, s: Spot) => { const next = { ...spots, [id]: s }; setSpots(next); await AsyncStorage.setItem(SPOTS, JSON.stringify(next)); };
  const makeAt = () => spot && call<{ id: string }>('POST', '/vibe-capsules/place', { title, text, unlockAt: Date.now() + WEEK, place: { placeId: spot.placeId, name: spot.name } }).then(async r => { await keep(r.id, spot); setTitle(''); setText(''); setSpot(null); load(); }).catch(e => setErr(e?.message ?? 'Could not save'));
  const here = async (id: string) => {
    const s = spots[id]; if (!s) return;
    try {
      const perm = await askPlace(Location); if (perm.status !== 'granted') return setErr($t("app.screens.VibeCapsules.need_location", "Allow location to check you're there"));
      const c = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced });
      if (!within({ lat: c.coords.latitude, lng: c.coords.longitude }, s)) return setErr($t("app.screens.VibeCapsules.not_there", "You're not at the place yet"));
      await call('POST', `/vibe-capsules/${encodeURIComponent(id)}/arrived`); load();
    } catch (e: any) { setErr(e?.message ?? 'Could not open'); }
  };
  const make = () => call('POST', '/vibe-capsules', { title, text, unlockAt: Date.now() + WEEK, ...(postId ? { postId } : {}) }).then(() => { setTitle(''); setText(''); load(); }).catch(e => setErr(e?.message ?? 'Could not save'));
  return <Screen onRefresh={on && online() ? async () => load() : undefined}>
    <Header title={$t("app.screens.VibeCapsules.title", "Capsules")} sub={postId ? $t("app.screens.VibeCapsules.sub_drop", "Opens on your Drop in a week") : $t("app.screens.VibeCapsules.sub", "Words for your future self")} />
    {!on ? <Text style={T.small}>{$t("app.screens.VibeCapsules.off", "Capsules aren't available right now.")}</Text> : <LoadState offline={!online()} loading={!d && !err} err={d ? null : err} onRetry={load} />}
    {on && !postId ? <PageLink sw="capsulePair" route="CapsulePair" navigation={navigation} /> : null}
    {on ? <>
      <Field value={title} onChangeText={setTitle} maxLength={80} placeholder={$t("app.screens.VibeCapsules.title_ph", "Title")} />
      <Field value={text} onChangeText={setText} maxLength={5000} multiline placeholder={$t("app.screens.VibeCapsules.text_ph", "What should it say?")} />
      <Btn title={$t("app.screens.VibeCapsules.seal", "Seal for a week")} disabled={!title.trim() || !text.trim()} onPress={make} style={{ marginTop: S.sm, marginBottom: S.md }} />
    </> : null}
    {on && !postId && more ? <Row icon="clock" title={$t("app.screens.VibeCapsules.more", "Longer, for friends, or delete one")} sub={$t("app.screens.VibeCapsules.more_sub", "One month to five years, and capsules your friends opened")} onPress={() => navigation.navigate('Capsules')} /> : null}
    {on && placeOn && !postId ? <>
      <Field value={q} onChangeText={setQ} maxLength={80} placeholder={$t("app.screens.VibeCapsules.place_ph", "Or open it at a place")} onSubmitEditing={find} />
      {found.map(p => <Row key={p.placeId} icon="search" title={p.name} onPress={() => { setSpot(p); setFound([]); }} />)}
      {spot ? <Btn title={sayWith($t('app.screens.VibeCapsules.seal_at', "Seal for a week, open at {x}"), spot.name)} disabled={!title.trim() || !text.trim()} onPress={makeAt} style={{ marginTop: S.sm }} /> : null}
    </> : null}
    {on && d ? d.filter(c => c.sealed && spots[c.id] && c.unlockAt <= Date.now()).map(c => <Btn key={`here-${c.id}`} kind="ghost" title={`${$t("app.screens.VibeCapsules.im_here", "I'm here")}: ${c.title}`} onPress={() => here(c.id)} style={{ marginTop: S.sm }} />) : null}
    {on && d ? d.map(c => <Mo key={c.id} motionKey="glow.interest_chips" trigger={c.sealed}><Row icon="library" title={c.title} sub={c.sealed ? date(new Date(c.unlockAt), { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' }) : (c.text ?? '')} /></Mo>) : null}
    {d && err ? <Text style={T.small}>{err}</Text> : null}
  </Screen>;
}
