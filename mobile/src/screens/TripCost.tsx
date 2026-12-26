// Trip cost (owner yes 14 Dec 2026; off): fuel or charge, toll and cost per person, by vehicle. The prices are the staff's for the state, with their day,
// or the person's own; none is made up. The sum is done on the phone and nothing typed here is sent.
import { t as $t, useConfig } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Screen } from '../components/UI';
import { call } from '../lib/api';
import { Side, adminOpen, useTravel, useTravelOn } from '../lib/travel';
import { TravelOff } from '../components/TravelOff';
import { dropCost, loadCost, saveCost } from '../lib/tripCostSaved';
import { showIsoDate } from '../lib/whenField';
import { BY, By, CostInfo, FUEL_WORDS, Vehicle, costOf, num, priceOld, rupees, tollFree } from '../lib/tripRoute';

const K = 'app.screens.TripCost.';
export function TripCost({ route }: any) {
  const side: Side = route?.params?.side === 'hush' ? 'hush' : 'glow'; const on = useTravelOn('travelCost', side);
  // without internet the person's own switch can't be read: what the server gave this account last time still works, while the admin's last known setting is on
  const [kept, setKept] = useState(false); const admin = useConfig(s => adminOpen(s.cfg.features as any, 'travelCost', side)); const unread = useTravel(s => s.mine === null); const open = on || (kept && admin && unread);
  useEffect(() => { loadCost().then(o => setKept(!!o)); }, []);
  const [info, setInfo] = useState<CostInfo | null>(null); const [err, setErr] = useState<string | null>(null); const [st, setSt] = useState(''); const [pickSt, setPickSt] = useState(false);
  const want: By = BY.some(b => b.key === route?.params?.by && b.key !== 'walk') ? route.params.by : 'car';
  const [v, setV] = useState<Vehicle | null>(null); const [kind, setKind] = useState<By>(want);
  const [km, setKm] = useState(route?.params?.km ? String(route.params.km) : ''); const [per, setPer] = useState(''); const [price, setPrice] = useState(''); const [own, setOwn] = useState(false);
  const [toll, setToll] = useState(''); const [people, setPeople] = useState('1'); const [left, setLeft] = useState(''); const [back, setBack] = useState(false);
  const load = (state = st) => { setErr(null); call<CostInfo>('GET', `/travel/cost?side=${side}${state ? `&state=${state}` : ''}`).then(i => { setInfo(i); saveCost({ state, info: i }); }).catch(async e => { const o = !e?.status ? await loadCost() : (e.status === 403 || e.status === 404 ? dropCost() : null, null); if (o && o.state === state) setInfo(o.info); else setErr(e?.message ?? 'Could not load'); }); };
  useEffect(() => { if (open) loadCost().then(o => { const s = o?.state ?? ''; setSt(s); load(s); }); }, [open]);
  const list = info?.vehicles.filter(x => x.kind === kind) ?? [];
  const choose = (x: Vehicle | null) => { setV(x); if (x) { setPer(String(x.per)); setOwn(false); } };
  useEffect(() => { if (info && (!v || v.kind !== kind || !info.vehicles.some(x => x.id === v.id))) choose(list[0] ?? null); setToll(x => (tollFree(kind) ? '0' : x === '0' ? '' : x)); }, [info, kind]);
  const staff = v ? info?.price?.[v.fuel] : undefined;
  useEffect(() => { if (!own) setPrice(staff != null ? String(staff) : ''); }, [staff, own, v?.id]);
  if (!open) return <TravelOff of="travelCost" side={side} title={$t(K + 'title', "Trip cost")} words={$t(K + 'off', "Trip cost isn't available right now.")} />;
  const f = FUEL_WORDS[v?.fuel ?? 'petrol']; const r = costOf({ km: num(km), per: num(per), price: num(price), toll: num(toll) || 0, people: num(people) || 1, left: left.trim() ? num(left) : null, back });
  const day = info?.price?.at ? showIsoDate(new Date(info.price.at + 19_800_000).toISOString().slice(0, 10)) : '';
  const two = { flexDirection: 'row' as const, alignItems: 'flex-end' as const, gap: 10 }, half = { flex: 1 };
  return <Screen>
    <Header title={$t(K + 'title', "Trip cost")} sub={$t(K + 'sub', "Fuel or charge, toll and each person's share")} />
    <LoadState loading={!info && !err} err={info ? null : err} onRetry={() => load()} />
    {info && err ? <Text style={[T.small, { marginBottom: S.sm, color: C.danger }]}>{err}</Text> : null}
    {info ? <>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{BY.filter(b => b.key !== 'walk' && info.vehicles.some(x => x.kind === b.key)).map(b => <Chip key={b.key} label={$t(`app.components.MapRoute.${b.key}`, b.name)} active={kind === b.key} onPress={() => setKind(b.key)} />)}</View>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm, marginBottom: S.md }}>{list.map(x => <Chip key={x.id} label={x.name} active={v?.id === x.id} onPress={() => choose(x)} />)}</View>
      <View style={two}><View style={half}><Field label={$t(K + 'km', "Distance, one way (km)")} value={km} onChangeText={setKm} keyboardType="decimal-pad" maxLength={7} /></View><View style={half}><Field label={f.per} value={per} onChangeText={setPer} keyboardType="decimal-pad" maxLength={6} /></View></View>
      <View style={two}><View style={half}><Field label={`${f.name}, ${f.price}`} value={price} onChangeText={x => { setOwn(true); setPrice(x); }} keyboardType="decimal-pad" maxLength={7} /></View><View style={half}><Field label={`${f.name} ${$t(K + 'left', "left")} (${f.unit})`} value={left} onChangeText={setLeft} keyboardType="decimal-pad" maxLength={6} /></View></View>
      <Text style={[T.small, { marginBottom: 6 }]}>{staff != null && !own ? `${$t(K + 'staff', "Price entered by our team")}${day ? `, ${day}` : ''}${priceOld(info.price?.at, Date.now()) ? `. ${$t(K + 'old', "It may have changed.")}` : ''}` : $t(K + 'type', "Type the price at your pump or charger.")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>{staff != null && own ? <Chip label={$t(K + 'use', "Use our price")} onPress={() => setOwn(false)} /> : null}
        <Chip icon="pin" label={info.states.find(s => s.code === st)?.name ?? $t(K + 'state', "Choose your state")} active={pickSt} onPress={() => setPickSt(!pickSt)} /></View>
      {pickSt ? <Card style={{ marginBottom: S.md }}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{info.states.map(s => <Chip key={s.code} label={s.name} active={st === s.code} onPress={() => { setSt(s.code); setPickSt(false); setOwn(false); load(s.code); }} />)}</View></Card> : null}
      <View style={two}><View style={half}><Field label={$t(K + 'toll', "Toll, one way (₹)")} value={toll} onChangeText={setToll} keyboardType="number-pad" maxLength={6} /></View><View style={half}><Field label={$t(K + 'people', "People sharing")} value={people} onChangeText={setPeople} keyboardType="number-pad" maxLength={3} /></View></View>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', marginBottom: S.md }}>{v ? <View style={{ marginRight: 8 }}><Chip label={`${$t(K + 'full', "Full")}: ${v.tank} ${f.unit}`} onPress={() => setLeft(String(v.tank))} /></View> : null}<Chip icon="undo" label={$t(K + 'back', "Coming back too")} active={back} onPress={() => setBack(!back)} /></View>
      <Card><View accessibilityLiveRegion="polite">{r ? <>
        <Text style={T.h1}>{rupees(r.total)}</Text><Text style={T.body}>{`${rupees(r.each)} ${$t(K + 'each', "for each person")}`}</Text>
        <Text style={[T.small, { marginTop: S.sm }]}>{`${Math.round(r.km)} km · ${f.name} ${r.need.toFixed(1)} ${f.unit}, ${rupees(r.fuel)} · ${$t(K + 'tolls', "toll")} ${rupees(r.toll)}`}</Text>
        {r.enough != null ? <Text style={[T.body, { marginTop: S.sm, fontWeight: '700', color: r.enough ? C.ink : C.danger }]}>{r.enough ? $t(K + 'enough', "Enough to reach.") : `${$t(K + 'fill', "Fill up on the way. What you have takes you about")} ${Math.round(r.range!)} km.`}</Text> : null}
      </> : <Text style={T.body}>{$t(K + 'need', "Type the distance, the mileage and the price to see the cost.")}</Text>}</View></Card>
      <Text style={[T.small, { marginTop: S.sm, color: C.inkSoft }]}>{$t(K + 'note', "Mileage is a typical figure: type your own for a better answer. Hills and traffic use more. Nothing you type here is sent.")}</Text>
    </> : null}
  </Screen>;
}
