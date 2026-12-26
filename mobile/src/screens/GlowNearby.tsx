// Glow nearby (owner 21 Dec, Glow ideas; each part behind its own switch, all OFF): street of the day, then and now, photo walk. Server: glow_more.py. Local hero is a button on a profile (LocalHeroButton below).
import React, { useEffect, useState } from 'react';
import { Pressable, ScrollView, Text, View } from 'react-native';
import * as Location from 'expo-location';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { AskRajiBtn } from '../components/AskRajiBtn';
import { T } from '../theme/tokens';
import { Btn, Header, LoadState, Screen, useToast } from '../components/UI';
import { askPlace } from '../lib/placePerm';
import { placeNow } from '../lib/placeNow';

type Post = { id: string; text?: string; author?: { name?: string; handle?: string } };
const Row = ({ p, nav }: { p: Post; nav: any }) => <Pressable accessibilityRole="button" onPress={() => nav.navigate('PostDetail', { id: p.id })} style={{ paddingVertical: 8 }}>
  <Text style={T.body} numberOfLines={2}>{p.text || $t('app.screens.GlowNearby.photo', 'Photo')}</Text>
  <Text style={T.small} numberOfLines={1} adjustsFontSizeToFit>{p.author?.name || p.author?.handle || ''}</Text></Pressable>;

export function GlowNearby({ navigation }: any) {
  const f = useConfig(c => c.cfg.features as any); const { toast, show } = useToast();
  const [day, setDay] = useState<Post | null | undefined>(undefined); const [tn, setTn] = useState<any>(null); const [walk, setWalk] = useState<Post[] | null>(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);      // undefined, null: not known yet
  const load = async () => {
    if (!(f.streetOfDay === true || f.thenNow === true || f.photoWalk === true)) return;
    setErr(null); const p = await askPlace(Location as any); if (!p.granted) return setErr($t('app.screens.GlowNearby.loc_off', 'Location is off'));
    const at = await placeNow(Location as any); if (!at) return setErr($t('app.screens.GlowNearby.no_place', 'Your place could not be found. Try again outside.'));
    const q = `?lat=${at.lat}&lng=${at.lng}`; setBusy(true); setErr(null);
    const bad = (e: any) => setErr(e?.message ?? $t('app.screens.GlowNearby.err', 'Could not load. Try again.'));
    await Promise.all([
      f.streetOfDay === true ? call<any>('GET', '/glow/street-of-day' + q).then(r => setDay(r.post ?? null)).catch(bad) : null,
      f.thenNow === true ? call<any>('GET', '/me/then-now' + q).then(setTn).catch(bad) : null,
      f.photoWalk === true ? call<any>('GET', '/glow/photo-walk' + q).then(r => setWalk(r.stops.map((s: any) => s.post))).catch(bad) : null]);
    setBusy(false);
  };
  useEffect(() => { load(); }, []);
  const H = ({ s }: { s: string }) => <Text style={[T.h3 ?? T.body, { marginTop: 8 }]} numberOfLines={1} adjustsFontSizeToFit>{s}</Text>;
  return <Screen><Header title={$t('app.screens.GlowNearby.title', 'Glow nearby')} onBack={() => navigation.goBack()} />
    <ScrollView contentContainerStyle={{ padding: 14, gap: 4 }}>
      <LoadState loading={busy} err={err} onRetry={load} />
      <AskRajiBtn about={$t('app.screens.GlowNearby.raji', 'Help me with Glow nearby: street of the day, then and now, photo walk')} />
      {f.streetOfDay === true ? <View><H s={$t('app.screens.GlowNearby.street', 'Street of the day')} />{day ? <Row p={day} nav={navigation} /> : day === null ? <Text style={T.small}>{$t('app.screens.GlowNearby.street_none', 'Nothing near you today yet.')}</Text> : null}</View> : null}
      {f.thenNow === true ? <View><H s={$t('app.screens.GlowNearby.then_now', 'Then and now')} />{tn?.then ? <>
        <Text style={T.small}>{$t('app.screens.GlowNearby.days', '{n} days apart').replace('{n}', String(tn.days))}</Text><Row p={tn.then} nav={navigation} /><Row p={tn.now} nav={navigation} /></>
        : !tn ? null : <Text style={T.small}>{$t('app.screens.GlowNearby.then_none', 'Post twice from this spot to see then and now.')}</Text>}</View> : null}
      {f.photoWalk === true ? <View><H s={$t('app.screens.GlowNearby.walk', 'Photo walk')} />{walk?.length ? walk.map((p, i) => <View key={p.id} style={{ flexDirection: 'row', gap: 8 }}><Text style={T.small}>{i + 1}</Text><View style={{ flex: 1 }}><Row p={p} nav={navigation} /></View></View>)
        : !walk ? null : <Text style={T.small}>{$t('app.screens.GlowNearby.walk_none', 'No photos close by yet.')}</Text>}</View> : null}
    </ScrollView>{toast}</Screen>;
}

export function LocalHeroButton({ uid }: { uid: string }) {
  const on = useConfig(c => (c.cfg.features as any).localHero === true); const [n, setN] = useState<number | null>(null); const [msg, setMsg] = useState('');
  useEffect(() => { if (on) call<any>('GET', `/users/${uid}/local-hero`).then(r => setN(r.month)).catch(() => {}); }, [on, uid]);
  if (!on) return null;
  const thank = () => call<any>('POST', `/users/${uid}/local-hero`, {}).then(r => { setN(r.month); setMsg($t('app.screens.GlowNearby.thanked', 'Thanked')); }).catch(e => setMsg(e?.message ?? 'Not sent'));
  return <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}><Btn small kind="ghost" title={$t('app.screens.GlowNearby.hero', 'Local hero')} onPress={thank} />
    <Text style={T.small}>{msg || (n ? $t('app.screens.GlowNearby.hero_n', '{n} thanks this month').replace('{n}', String(n)) : '')}</Text></View>;
}
