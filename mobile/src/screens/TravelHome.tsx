// Travel home (owner 14 Dec 2026; off). Big buttons for what the admin opened, a search by city, town, village or PIN code,
// and All India > state > district > town. It never asks for the person's place: every way in works without location.
import { AlsoHere } from '../components/AlsoHere';
import { TourSpot } from '../components/Tour';
import { vsp } from '../theme/tokens';
import { WarmHeader, useWarm } from '../components/WarmLook';
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { C, R, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, useToast } from '../components/UI';
import { Icon } from '../components/Icon';
import { LiftDoor } from '../lift/LiftDoor';
import { PlaceFind } from '../components/PlaceFind';
import { Found } from '../lib/placeFind';
import { call } from '../lib/api';
import { Side, useTravelOn } from '../lib/travel';
import { TravelOff } from '../components/TravelOff';
import { Crumb, HOME_ICON, HomeInfo, VILLAGE_ZOOM, Village, browseUrl, crumbLine, findable, homeTarget, villageLine } from '../lib/cityMap';
import { HandyRow } from '../handy/Row';

const K = 'app.screens.TravelHome.';
type Browse = { level: 'states' | 'districts' | 'towns'; items: any[] };
export function TravelHome({ route, navigation }: any) {
  const warm = useWarm();
  const side: Side = route?.params?.side === 'hush' ? 'hush' : 'glow'; const open = useTravelOn('travelHome', side);
  const [info, setInfo] = useState<HomeInfo | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useToast();
  const [q, setQ] = useState(''); const [found, setFound] = useState<Village[] | null>(null); const [finding, setFinding] = useState(false);
  const [crumb, setCrumb] = useState<Crumb | null>(null); const [list, setList] = useState<Browse | null>(null);
  const load = () => { setErr(null); call<HomeInfo>('GET', `/travel/home?side=${side}`).then(setInfo).catch(e => setErr(e?.message ?? $t('app.screens.TravelHome.fb1', 'Could not load'))); };
  useEffect(() => { if (open) load(); }, [open]);
  useEffect(() => { if (!crumb) { setList(null); return; } let live = true; setList(null);
    call<Browse>('GET', browseUrl(side, crumb)).then(r => { if (live) setList(r); }).catch(e => { if (live) { show(e?.message ?? $t('app.screens.TravelHome.fb2', 'Could not load'), 'err'); setCrumb(null); } });
    return () => { live = false; }; }, [crumb]);
  if (!open) return <TravelOff of="travelHome" side={side} title={$t(K + 'title', "Travel")} words={$t(K + 'off', "Travel isn't available right now.")} />;
  const mapOn = !!info?.buttons.some(b => b.key === 'map');
  const toMap = (lat: number, lng: number) => navigation.navigate('CityMap', { side, lat, lng, zoom: VILLAGE_ZOOM });
  const cities = info && findable(q) ? info.cities.filter(c => c.area.toLowerCase().startsWith(q.trim().toLowerCase())).slice(0, 5) : [];
  const find = () => { if (!findable(q) || finding || !info?.search) return; setFinding(true);
    call<{ found: Village[] }>('GET', `/travel/map/find?side=${side}&q=${encodeURIComponent(q.trim())}`).then(r => setFound(r.found)).catch(e => { setFound(null); show(e?.message ?? $t('app.screens.TravelHome.fb3', 'Not found'), 'err'); }).finally(() => setFinding(false)); };
  return <View style={{ flex: 1 }}><Screen>
    {warm ? <WarmHeader kind="travel" label={$t('app.warm.travel', 'Travel · plan a trip')} title={$t(K + 'title', "Travel")} sub={info ? `${info.mapName} · ${$t(K + 'sub', "Pick what you need. No location needed.")}` : undefined} /> : <Header title={$t(K + 'title', "Travel")} sub={info ? `${info.mapName} · ${$t(K + 'sub', "Pick what you need. No location needed.")}` : undefined} />}
    <LoadState loading={!info && !err} err={err} onRetry={load} />
    {info ? <>
      {mapOn && info.streets ? <PlaceFind side={side} at={null} ask={!!info.ask} onPick={(f: Found) => navigation.navigate('CityMap', { side, lat: f.lat, lng: f.lng, zoom: VILLAGE_ZOOM, place: f })} onErr={m => show(m, 'err')} />
      : mapOn ? <View style={{ marginBottom: S.md }}>
        <TourSpot id="travel.plan"><Field placeholder={info.search ? $t(K + 'find', "City, town, village or PIN code") : $t(K + 'find_city', "City")} value={q} onChangeText={(v: string) => { setQ(v); setFound(null); }} onSubmitEditing={find} returnKeyType="search" /></TourSpot>
        {cities.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}>{cities.map(c => <Chip key={c.area} icon="pin" label={c.area} onPress={() => navigation.navigate('TravelGuide', { area: c.area, side })} />)}</View> : null}
        {info.search && findable(q) && !found ? <Btn small kind="ghost" icon="search" style={{ alignSelf: 'flex-start', marginTop: 6 }} title={finding ? '…' : $t(K + 'find_go', "Find")} disabled={finding} onPress={find} /> : null}
        {found ? found.length ? <Card style={{ paddingVertical: vsp(4), marginTop: 6 }}>{found.map(v => <Row key={v.pin} icon="pin" title={v.name} sub={villageLine(v)} onPress={() => toMap(v.lat, v.lng)} />)}</Card>
          : <Text style={[T.small, { marginTop: 6 }]}>{$t(K + 'find_none', "Not in the list. Try the PIN code, or pick the state below.")}</Text> : null}
      </View> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10 }}>
        {info.buttons.map(b => { const go = homeTarget(b.key, side); return <Pressable key={b.key} onPress={() => navigation.navigate(go.route, go.params)} accessibilityRole="button" accessibilityLabel={b.name}
          style={({ pressed }) => ({ width: '47.5%', flexGrow: 1, minHeight: 88, borderRadius: R.md, padding: S.md, justifyContent: 'space-between', backgroundColor: C.surface, borderWidth: 1, borderColor: b.key === 'emergency' ? C.danger : C.line, opacity: pressed ? 0.7 : 1 })}>
          <Icon name={(HOME_ICON[b.key] ?? 'pin') as any} size={24} color={b.key === 'emergency' ? C.danger : C.violet} />
          <Text style={[T.h3, { marginTop: 8 }]} numberOfLines={2}>{b.name}</Text></Pressable>; })}
      </View>
      <LiftDoor />
      {!info.buttons.length ? <Text style={T.small}>{$t(K + 'none', "Nothing is open here yet.")}</Text> : null}
      {mapOn ? <View style={{ marginTop: S.lg }}>
        <Text style={[T.small, { marginBottom: 6 }]}>{crumb ? crumbLine(crumb) : $t(K + 'browse', "Browse by place")}</Text>
        {!crumb ? <Btn small kind="ghost" icon="globe" style={{ alignSelf: 'flex-start' }} title={$t(K + 'all_india', "All India")} onPress={() => setCrumb({})} />
          : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 6 }}>
            <Chip icon="close" label={$t(K + 'close', "Close")} onPress={() => setCrumb(null)} />
            {crumb.state ? <Chip icon="back" label={$t(K + 'all_india', "All India")} onPress={() => setCrumb({})} /> : null}
            {crumb.district ? <Chip icon="back" label={crumb.state!.name} onPress={() => setCrumb({ state: crumb.state })} /> : null}</View>}
        {crumb && !list ? <Text style={T.small}>…</Text> : null}
        {crumb && list ? list.items.length ? <Card style={{ paddingVertical: vsp(4) }}>
          {list.level === 'states' ? list.items.map(s => <Row key={s.code} icon="globe" title={s.name} onPress={() => setCrumb({ state: s })} />) : null}
          {list.level === 'districts' ? list.items.map(d => <Row key={d.id} icon="layers" title={d.name} onPress={() => setCrumb({ state: crumb.state, district: d })} />) : null}
          {list.level === 'towns' ? list.items.map(p => <Row key={p.pin} icon="pin" title={p.name} sub={p.pin} onPress={() => toMap(p.lat, p.lng)} />) : null}
        </Card> : <Text style={T.small}>{$t(K + 'browse_none', "Nothing listed here yet.")}</Text> : null}
        {list?.level === 'towns' ? <Text style={[T.small, { marginTop: 6, color: C.inkSoft }]}>{$t(K + 'source', "Towns and villages come from India Post's open list. Small hamlets may be missing.")}</Text> : null}
      </View> : null}
    </> : null}
    <AlsoHere routes={['HiddenGems', 'WanderLists', 'Nearby', 'VibeSphere']} navigation={navigation} />
    <HandyRow sec="trip" ids={['shady-seat', 'last-bus-alarm', 'comfort-stops', 'rain-plan']} navigation={navigation} />
  </Screen>{toast}</View>;
}
