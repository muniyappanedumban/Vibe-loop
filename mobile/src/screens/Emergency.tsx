// Emergency page (owner 14 Dec 2026; off). Help numbers that work with no network, a state's own numbers from the admin,
// and the nearest hospital and police from open map data when the person asks. Their place is used for that answer only.
import { vsp } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { askPlace } from '../lib/placePerm';
import React, { useEffect, useState } from 'react';
import { Linking, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Header, Row, Screen, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { call } from '../lib/api';
import { useConfig } from '../lib/config';
import { Side, TravelItem, adminOpen, far } from '../lib/travel';
import { At } from '../lib/cityMap';
import { HelpNumber, Kept, NUMBERS, clean, keep, loadKept, tel, withBuiltIn } from '../lib/emergency';

const K = 'app.screens.Emergency.';
type Answer = { numbers: HelpNumber[]; state: HelpNumber[]; hospitals: TravelItem[]; police: TravelItem[]; sendPlace: boolean };
export function Emergency({ route, navigation }: any) {
  const side: Side = route?.params?.side === 'hush' ? 'hush' : 'glow'; const open = useConfig(s => adminOpen(s.cfg.features as any, 'travelEmergency', side));
  const [kept, setKept] = useState<Kept>({ numbers: NUMBERS, state: [] }); const [near, setNear] = useState<Answer | null>(null); const [me, setMe] = useState<At | null>(null);
  const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const take = (a: Answer, placed = false) => setKept(was => { const k = { numbers: withBuiltIn(clean(a.numbers)), state: placed ? clean(a.state) : was.state }; keep(k); return k; });      // only an answer for a place knows the state: the numbers kept for no network stay till then
  useEffect(() => { if (!open) return; loadKept().then(k => { setKept(k); return call<Answer>('GET', `/travel/emergency?side=${side}`).then(a => take(a)); }).catch(() => {}); }, [open]);
  const ring = (n: string) => Linking.openURL(tel(n)).catch(() => show($t(K + 'no_call', "This device can't place a call. Dial the number from a phone."), 'err'));
  const find = async () => { if (busy) return; setBusy(true);
    try { const Location = require('expo-location'); const perm = await askPlace(Location);
      if (!perm.granted) { show($t(K + 'no_perm', "Location is off for LoopVib. The numbers above still work."), 'err'); return; }
      const c = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced }); const at = { lat: c.coords.latitude, lng: c.coords.longitude }; setMe(at);
      const a = await call<Answer>('GET', `/travel/emergency?side=${side}&lat=${at.lat.toFixed(4)}&lng=${at.lng.toFixed(4)}`); take(a, true); setNear(a);
    } catch (e: any) { show(e?.status ? e.message : $t(K + 'no_net', "Couldn't look nearby. The numbers above still work."), 'err'); } finally { setBusy(false); } };
  if (!open) return <Screen><Header title={$t(K + 'title', "Emergency help")} /><OffNote text={$t(K + 'off', "This page isn't available right now. In an emergency, call 112.")} of={['travelEmergency']} /></Screen>;
  const place = (p: TravelItem, icon: 'shield' | 'heart') => <Row key={p.id} icon={icon} title={p.name} sub={[far(p.km), p.phone || $t(K + 'no_phone', "no phone number in the map data")].filter(Boolean).join(' · ')} onPress={p.phone ? () => ring(p.phone) : undefined} />;
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t(K + 'title', "Emergency help")} sub={$t(K + 'sub', "Tap a number to call. These numbers work without internet.")} />
    <Card style={{ paddingVertical: vsp(4) }}>{kept.numbers.map(x => <Row key={x.n} icon={x.n === '112' ? 'shield' : 'bell'} tint={x.n === '112' ? C.danger : undefined} title={`${x.n} · ${x.name}`} onPress={() => ring(x.n)} />)}</Card>
    {kept.state.length ? <><Text style={[T.small, { marginTop: S.md, marginBottom: 6 }]}>{$t(K + 'state', "In your state")}</Text>
      <Card style={{ paddingVertical: vsp(4) }}>{kept.state.map(x => <Row key={x.n} icon="bell" title={`${x.n} · ${x.name}`} onPress={() => ring(x.n)} />)}</Card></> : null}
    <Btn icon="pin" style={{ marginTop: S.lg }} disabled={busy} title={busy ? $t(K + 'finding', "Looking…") : $t(K + 'find', "Hospital and police near me")} onPress={find} />
    <Text style={[T.small, { marginTop: 6, color: C.inkSoft }]}>{$t(K + 'find_note', "Your place is used for this answer only. It is not saved or shown to anyone.")}</Text>
    {near ? <>
      <Text style={[T.small, { marginTop: S.md, marginBottom: 6 }]}>{$t(K + 'hospitals', "Nearest hospitals")}</Text>
      {near.hospitals.length ? <Card style={{ paddingVertical: vsp(4) }}>{near.hospitals.map(p => place(p, 'heart'))}</Card> : <Text style={T.small}>{$t(K + 'none', "None in our map data within 25 km. Call 112.")}</Text>}
      <Text style={[T.small, { marginTop: S.md, marginBottom: 6 }]}>{$t(K + 'police', "Nearest police")}</Text>
      {near.police.length ? <Card style={{ paddingVertical: vsp(4) }}>{near.police.map(p => place(p, 'shield'))}</Card> : <Text style={T.small}>{$t(K + 'none', "None in our map data within 25 km. Call 112.")}</Text>}
      {near.sendPlace && me ? <Btn kind="ink" icon="send" style={{ marginTop: S.md }} title={$t(K + 'send', "Send my place in Hush")} onPress={() => navigation.navigate('ShareToChat', { type: 'place', id: 'me', title: $t(K + 'my_place', "My place"), lat: me.lat, lng: me.lng })} /> : null}
    </> : null}
    <Text style={[T.small, { marginTop: S.lg, color: C.inkSoft }]}>{$t(K + 'limits', "Hospital beds and doctor timings are not known here. Places come from open map data and may be out of date. In an emergency, call 112.")}</Text>
  </Screen>{toast}</View>;
}
