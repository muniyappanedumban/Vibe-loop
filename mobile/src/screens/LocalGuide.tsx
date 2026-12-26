// Local guide (owner yes 14 Dec 2026; off): food to try, tickets, timings, gates, permits, safety and where to book, for any state or district of India.
// Only lines our staff checked, each with its source and the day. The person's place is asked for only on their tap, used for this answer, and not kept.
import { vsp } from '../theme/tokens';
import { t as $t, useFeature } from '../lib/config';
import { askPlace } from '../lib/placePerm';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Header, LoadState, Row, Screen, Section, useToast } from '../components/UI';
import { call } from '../lib/api';
import { openLinkSafely } from '../lib/linkSafety';
import { Side, useTravelOn } from '../lib/travel';
import { TravelOff } from '../components/TravelOff';
import { minutes } from '../lib/tripRoute';
import { Fact, LocalPage, LocalStates, bySeason, clock, gateNow, indiaMinutes, monthLine, priceLine } from '../lib/localGuide';
import { date } from '../lib/locale';

const K = 'app.screens.LocalGuide.';
const day = (n: number) => date(new Date(n), { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'Asia/Kolkata' });
function Line({ f, at, first, onMap }: { f: Fact; at: number; first: boolean; onMap?: () => void }) {
  const g = f.gate && f.opens && f.closes ? gateNow(f.opens, f.closes, at) : null; const price = priceLine(f), months = monthLine(f.months);
  return <View style={{ paddingVertical: vsp(12), borderTopWidth: first ? 0 : 1, borderTopColor: C.line }}>
    <View style={{ flexDirection: 'row', gap: 10 }}><Text style={[T.h3, { flex: 1 }]}>{f.title}</Text>{price ? <Text style={[T.h3, { maxWidth: '45%', textAlign: 'right' }]}>{price}</Text> : null}</View>
    {f.text ? <Text style={[T.body, { marginTop: 2 }]}>{f.text}</Text> : null}
    {f.opens && f.closes ? <Text style={[T.body, { marginTop: 2 }]}>{`${clock(f.opens)} ${$t(K + 'to', "to")} ${clock(f.closes)}`}</Text> : null}
    {g ? <Text style={[T.body, { marginTop: 4, fontWeight: '700', color: g.open ? C.ink : C.danger }]}>{g.open ? `${$t(K + 'gate_open', "Open now. Closes in")} ${minutes(g.left)}.` : `${$t(K + 'gate_shut', "Closed now. Opens in")} ${minutes(g.left)}.`}</Text> : null}
    {f.note ? <Text style={[T.small, { marginTop: 4, fontWeight: '700', color: C.ink }]}>{$t(K + 'confirm', "Please confirm with the station before you go.")}</Text> : null}
    {f.old ? <Text style={[T.small, { marginTop: 4 }]}>{$t(K + 'old', "Price and timing are being checked again. See the source.")}</Text> : null}
    <Text style={[T.small, { marginTop: 4, color: C.inkSoft }]}>{[f.town, months, f.checked ? `${$t(K + 'checked', "Checked")} ${day(f.checked)}` : ''].filter(Boolean).join(' · ')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}><Btn small kind="ghost" icon="globe" title={f.source} onPress={() => openLinkSafely(f.url)} />{onMap ? <Btn small kind="ghost" icon="pin" title={$t(K + 'map', "On the map")} onPress={onMap} /> : null}</View>
  </View>;
}
export function LocalGuide({ route, navigation }: any) {
  const side: Side = route?.params?.side === 'hush' ? 'hush' : 'glow'; const open = useTravelOn('travelLocal', side); const mapOn = useTravelOn('travelMap', side); const styleOn = useFeature('myStyle');
  const [at, setAt] = useState<{ state?: string; district?: string; lat?: number; lng?: number }>({ state: route?.params?.state, district: route?.params?.district });
  const [d, setD] = useState<LocalPage | null>(null); const [all, setAll] = useState<LocalStates | null>(null); const [err, setErr] = useState<string | null>(null); const [g, setG] = useState(''); const [pick, setPick] = useState(false); const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const [now, setNow] = useState(() => new Date()); useEffect(() => { const h = setInterval(() => setNow(new Date()), 30_000); return () => clearInterval(h); }, []);
  const q = Object.entries(at).filter(([, v]) => v != null && v !== '').map(([k, v]) => `&${k}=${encodeURIComponent(String(v))}`).join('');
  const load = () => { let live = true; setErr(null); setD(null);
    call<any>('GET', `/travel/local?side=${side}${q}`).then(r => { if (!live) return; if (r.states) setAll(r); else setD(r); }).catch(e => { if (!live) return; if (at.lat != null) { show(e?.message ?? 'Could not load', 'err'); setAt({}); } else setErr(e?.message ?? 'Could not load'); }); return () => { live = false; }; };
  useEffect(() => { if (open) return load(); }, [open, q]);
  const go = (x: typeof at) => { setG(''); setPick(false); setAt(x); };
  const mine = async () => { if (busy) return; setBusy(true);
    try { const L = require('expo-location'); const p = await askPlace(L); if (!p.granted) { show($t(K + 'no_perm', "Location is off for LoopVib. Choose your state instead."), 'err'); return; }
      const c = await L.getCurrentPositionAsync({ accuracy: L.Accuracy.Balanced }); go({ lat: +c.coords.latitude.toFixed(3), lng: +c.coords.longitude.toFixed(3) });
    } catch { show($t(K + 'no_fix', "Couldn't find your place. Choose your state instead."), 'err'); } finally { setBusy(false); } };
  if (!open) return <TravelOff of="travelLocal" side={side} title={$t(K + 'title', "Local guide")} words={$t(K + 'off', "The local guide isn't available right now.")} />;
  const any = q !== ''; const items = d ? bySeason(d.items.filter(f => !g || f.group === g), new Date(now.getTime() + 330 * 60_000).getUTCMonth() + 1) : []; const mins = indiaMinutes(now);
  return <View style={{ flex: 1 }}><Screen>
    <Header title={any && d ? d.district?.name ?? d.state.name : $t(K + 'title', "Local guide")} sub={any && d?.district ? d.state.name : $t(K + 'sub', "Food, tickets, timings and rules, checked by our team")} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}><Chip icon="pin" label={busy ? $t(K + 'finding', "Finding…") : $t(K + 'mine', "Near me")} active={at.lat != null} onPress={mine} />
      {any ? <Chip icon="globe" label={$t(K + 'all_india', "All India")} onPress={() => go({})} /> : null}{d ? <Chip icon="layers" label={$t(K + 'district', "Choose a district")} active={pick} onPress={() => setPick(!pick)} /> : null}</View>
    <LoadState loading={(any ? !d : !all) && !err} err={err} onRetry={load} />
    {!any && all && !all.states.length ? <Card><Text style={T.body}>{$t(K + 'no_places', "The list of states isn't loaded yet. Please try again later.")}</Text></Card> : null}
    {!any && all?.states.length ? <Card style={{ paddingVertical: vsp(4) }}>{all.states.map(s => <Row key={s.code} icon="globe" title={s.name} sub={s.lines ? `${s.lines} ${s.lines === 1 ? $t(K + 'line', "checked line") : $t(K + 'lines', "checked lines")}` : undefined} onPress={() => go({ state: s.code })} />)}</Card> : null}
    {any && d ? <>
      {styleOn ? <View style={{ flexDirection: 'row', marginBottom: S.md }}><Btn small kind="ghost" icon="user" title={$t(K + 'wear', "What to wear here")} onPress={() => navigation.navigate('MyStyle', { state: d.state.code })} /></View> : null}
      {pick ? <Card style={{ marginBottom: S.md }}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{d.district ? <Chip label={`${$t(K + 'whole', "All of")} ${d.state.name}`} onPress={() => go({ state: d.state.code })} /> : null}{d.districts.map(x => <Chip key={x.id} label={x.name} active={x.id === d.district?.id} onPress={() => go({ district: x.id })} />)}</View></Card> : null}
      {d.groups.length > 1 ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.sm }}><Chip label={$t(K + 'all', "All")} active={!g} onPress={() => setG('')} />{d.groups.map(x => <Chip key={x.key} label={$t(K + 'g_' + x.key, x.name)} active={g === x.key} onPress={() => setG(x.key)} />)}</View> : null}
      {d.groups.filter(x => !g || x.key === g).map(x => <Section key={x.key} title={$t(K + 'g_' + x.key, x.name)}><Card style={{ paddingVertical: 2 }}>{items.filter(f => f.group === x.key).map((f, i) => <Line key={f.id} f={f} at={mins} first={!i} onMap={mapOn && f.lat != null ? () => navigation.navigate('CityMap', { side, lat: f.lat, lng: f.lng, zoom: 15 }) : undefined} />)}</Card></Section>)}
      {!d.items.length ? <Card><Text style={T.body}>{$t(K + 'none', "Our team hasn't checked anything here yet. The map still shows food, fuel and hospitals around you.")}</Text>{mapOn ? <Btn small icon="pin" style={{ alignSelf: 'flex-start', marginTop: S.sm }} title={$t(K + 'open_map', "Open the map")} onPress={() => navigation.navigate('CityMap', { side, ...(at.lat != null ? { lat: at.lat, lng: at.lng, zoom: 14 } : {}) })} /> : null}</Card>
        : <Text style={[T.small, { marginTop: S.md, color: C.inkSoft }]}>{$t(K + 'note', "Prices, timings and road rules change. Open the source before you go.")}</Text>}
    </> : null}
  </Screen>{toast}</View>;
}
