// Ways to go (owner 16 Dec 2026; features.travelGo, OFF): car, two-wheeler, bus, train or flight between two places, without any key. Nothing here is live:
// the times are worked out from the distance, a fare is what the staff typed, and booking is a button to the official site.
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Header, LoadState, Screen, useToast } from '../components/UI';
import { PlaceFind } from '../components/PlaceFind';
import { call } from '../lib/api';
import { openLinkSafely } from '../lib/linkSafety';
import { openMapApp } from '../lib/openMapApp';
import { Found } from '../lib/placeFind';
import { Side, useTravelOn } from '../lib/travel';
import { TravelOff } from '../components/TravelOff';
import { rupees } from '../lib/tripRoute';
import { End, GoInfo, Site, aboutTime, goUrl } from '../lib/tripGo';
import { showIsoDate } from '../lib/whenField';
import { num } from '../lib/locale';
import { RaceDoor } from '../components/engines/live27/craft';

const K = 'app.screens.WaysToGo.';
export function WaysToGo({ route }: any) {
  const side: Side = route?.params?.side === 'hush' ? 'hush' : 'glow'; const on = useTravelOn('travelGo', side); const { show, toast } = useToast();
  const [a, setA] = useState<Found | null>(null); const [b, setB] = useState<Found | null>(null); const [info, setInfo] = useState<GoInfo | null>(null); const [err, setErr] = useState<string | null>(null); const [n, setN] = useState(0);
  useEffect(() => { setInfo(null); setErr(null); if (!on || !a || !b) return; let live = true;
    call<GoInfo>('GET', goUrl(side, a, b)).then(r => { if (live) setInfo(r); }).catch(e => { if (live) setErr(e?.message ?? 'Could not load'); }); return () => { live = false; }; }, [a, b, on, n]);
  if (!on) return <TravelOff of="travelGo" side={side} title={$t(K + 'title', "Ways to go")} words={$t(K + 'off', "This isn't available right now.")} />;
  const pick = (label: string, v: Found | null, set: (f: Found | null) => void) => <View style={{ marginBottom: S.sm }}><Text style={[T.small, { marginBottom: 4 }]}>{label}</Text>
    {v ? <View style={{ flexDirection: 'row', flexWrap: 'wrap' }}><Chip icon="pin" active label={v.name} onPress={() => set(null)} /></View> : <PlaceFind side={side} at={null} ask={false} onPick={set} onErr={m => show(m, 'err')} />}</View>;
  const stop = (label: string, e?: End) => (e ? <Text style={[T.small, { marginTop: 2 }]}>{`${label}: ${e.name}, ${e.km < 1 ? '1' : Math.round(e.km)} km`}</Text> : null);
  const links = (xs: Site[]) => (xs.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}>{xs.map(s => <Btn key={s.url} small kind="ghost" icon="link" title={s.name} onPress={() => { void openLinkSafely(s.url); }} />)}</View> : null);
  return <Screen>
    <Header title={$t(K + 'title', "Ways to go")} sub={$t(K + 'sub', "About how long each way takes")} />
    {pick($t(K + 'from', "From"), a, setA)}{pick($t(K + 'to', "To"), b, setB)}
    {a && b ? <View style={{ flexDirection: 'row', marginBottom: S.sm }}><Chip icon="undo" label={$t(K + 'swap', "Swap")} onPress={() => { setA(b); setB(a); }} /></View> : null}
    {a && b ? <LoadState loading={!info && !err} err={err} onRetry={() => setN(n + 1)} /> : null}
    {info ? <><RaceDoor info={info} from={a?.name ?? ''} to={b?.name ?? ''} side={side} />{info.ways.map(w => <Card key={w.by} style={{ marginBottom: S.sm }}>
      <Text style={T.h3}>{$t(`${K}by.${w.by}`, w.name)}</Text>
      <Text style={T.body}>{`${$t(K + 'about', "About")} ${aboutTime(w.minutes)} · ${num(w.km, 3)} km`}</Text>
      {stop($t(K + 'start', "Nearest at the start"), w.start)}{stop($t(K + 'end', "Nearest at the end"), w.end)}
      {w.fare ? <Text style={[T.small, { marginTop: 2 }]}>{`${$t(K + 'fare', "Usual fare")} ${rupees(w.fare.low)} – ${rupees(w.fare.high)}, ${$t(K + 'typed', "entered by our team on")} ${showIsoDate(new Date(w.fare.at + 19_800_000).toISOString().slice(0, 10))}`}</Text> : null}
      {links(w.sites)}</Card>)}
      {info.stays.length ? <Card style={{ marginBottom: S.sm }}><Text style={T.h3}>{$t(K + 'stays', "Places to stay")}</Text>{links(info.stays)}</Card> : null}
      <Btn small kind="ink" icon="compass" style={{ alignSelf: 'flex-start', marginBottom: S.sm }} title={$t(K + 'own_map', "Directions in your map app")} onPress={() => b && openMapApp(b)} />
      <Text style={[T.small, { color: C.inkSoft }]}>{`${$t(K + 'look', "Worked out from the distance, not live. LoopVib sells no tickets: check times and seats with the station, stand or airport.")} ${info.credit}`}</Text></> : null}
    {toast}
  </Screen>;
}
