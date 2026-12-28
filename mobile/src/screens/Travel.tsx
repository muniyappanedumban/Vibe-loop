// Places and travel (R154, off): what is around the place of a Drop or a Place Drop, a private travel list, and the person's own switches.
// Real places only (open map data). What the list doesn't say isn't shown: no prices, free rooms or ratings are made up.
import { withParams } from '../components/RouteGuard';
import { vfs, vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import { noGreen } from '../theme/skylineTheme';
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Linking, Platform, Pressable, Text, View } from 'react-native';
import Svg, { Circle } from 'react-native-svg';
import { C, R, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Section, Toggle, useToast } from '../components/UI';
import { FieldRow } from '../components/FieldRow';
import { Icon, IconName } from '../components/Icon';
import { MapCredit } from '../components/MapCredit';
import { LiveSkyCard } from '../engines/Sky';
import { call } from '../lib/api';
import { linkKey } from '../lib/linkKey';
import { openLinkSafely } from '../lib/linkSafety';
import { askPlace } from '../lib/placePerm';
import { Mine, Side, TravelItem, TravelView, dirLink, far, kmBetween, mapLink, spread, streetLink, useTravel, useTravelOn } from '../lib/travel';
import { date, num } from '../lib/locale';
import { count } from '../lib/plural';

type At = { lat: number; lng: number } | null;
/** The phone's own place, asked only when the person taps "From me"; kept in memory only, never sent. */
export async function myPlace(): Promise<At> { const L = require('expo-location'); if (!(await askPlace(L)).granted) return null;
  const k = (await L.getLastKnownPositionAsync({ maxAge: 120000 })) ?? (await L.getCurrentPositionAsync({ accuracy: L.Accuracy.Balanced })); return k ? { lat: k.coords.latitude, lng: k.coords.longitude } : null; }

export const ICON: Record<string, IconName> = { travelSights: 'camera', travelStays: 'home', travelFood: 'heart', travelWays: 'compass', travelHelp: 'shield' };
export const TINT: Record<string, string> = { travelSights: C.violet, travelStays: C.pink, travelFood: '#C2410C', travelWays: noGreen('#0D795C'), travelHelp: C.danger };
export const TextLink = ({ on, children, style, lines }: { on: () => void; children: React.ReactNode; style?: any; lines?: number }) => <Text onPress={on} {...linkKey(on)} accessibilityRole="link" style={style} numberOfLines={lines}>{children}</Text>;
export const word = (k = '') => (k.charAt(0).toUpperCase() + k.slice(1)).replace(/_/g, ' ');

/** On a post: one line that opens its place. */
/** `inline`: one line beside the post's tags (owner 29 Dec: the place and OPEN MAP on one line), no outer margins, 36 tall. */
export function PlaceStrip({ p, navigation, light, inline }: { p: { id: string; place?: string | null }; navigation: any; light?: boolean; inline?: boolean }) {
  const on = useTravelOn('travel', 'glow'); if (!on || !p.place) return null;
  const c = light ? '#fff' : linkInk();
  return <Pressable onPress={() => navigation.navigate('TravelPlace', { post: p.id, name: p.place })} accessibilityRole="button" accessibilityLabel={`About ${p.place} and what is near`}
    style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginHorizontal: light || inline ? 0 : 14, marginTop: inline ? 0 : S.sm, minHeight: inline ? 36 : 44, paddingHorizontal: inline ? S.sm : S.md, borderRadius: R.sm, backgroundColor: light ? 'rgba(0,0,0,0.4)' : C.violet + '12', ...(inline ? { flex: 1, minWidth: 150 } : null) }}>
    <Icon name="pin" size={16} color={c} /><Text style={{ flex: 1, color: light ? '#fff' : C.ink, fontWeight: '700' }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{p.place}</Text><Text style={{ color: c, fontWeight: '700', fontSize: vfs(13) }}>{$t("app.screens.Travel.what_s_near", "What’s near")}</Text><Icon name="chevron" size={14} color={c} /></Pressable>;
}

function TravelPlacePage({ navigation, route }: any) {
  // a place from Glow search (params.side 'glow') opens on the Glow side
  const q = route?.params ?? {}; const side: Side = q.post || q.side === 'glow' ? 'glow' : 'hush'; const trips = useTravelOn('travelTrips', 'glow'); const guide = useTravelOn('travelGuide', side); const cityOn = useTravelOn('travelMap', side);
  const [v, setV] = useState<TravelView | null>(null); const [err, setErr] = useState<string | null>(null); const [tab, setTab] = useState(''); const [saved, setSaved] = useState(false); const { toast, show } = useToast(); const [me, setMe] = useState<At>(null);
  const fromMe = () => myPlace().then(m => (m ? setMe(m) : show($t('app.screens.Travel.no_location', 'Location is off, so distances stay from this place'), 'err'))).catch(() => show($t('app.screens.Travel.no_location', 'Location is off, so distances stay from this place'), 'err'));
  const load = () => { setErr(null); (q.post ? call<TravelView>('GET', `/travel/post/${encodeURIComponent(q.post)}`) : call<TravelView>('POST', '/travel/spot', { name: String(q.name ?? ''), lat: Number(q.lat), lng: Number(q.lng) })).then(setV).catch(e => setErr(e?.message ?? $t('app.screens.Travel.fb1', 'Could not load this place'))); };
  useEffect(load, [q.post, q.name]);
  const save = () => call('POST', `/travel/list?side=${side}`, { place: v!.place.name, area: v!.place.area }).then(() => setSaved(true)).catch(e => show(e.message, 'err'));
  const pl = v?.place; const here = pl?.lat != null && pl.lng != null ? { lat: pl.lat, lng: pl.lng } : null; const parts = v?.parts ?? []; const shown = parts.filter(p => !tab || p.key === tab);
  return <View style={{ flex: 1 }}><Screen>
    <Header title={pl?.name ?? q.name ?? 'Place'} sub={[word(pl?.kind), pl?.area].filter(Boolean).join(', ') || undefined} />
    <LoadState loading={!v && !err} err={err} onRetry={load} />
    {here ? <LiveSkyCard where="travel" title={$t('app.screens.Travel.sky_there', 'The sky there now')} at={here} /> : null}
    {v ? <>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>
        {here && cityOn ? <Chip icon="layers" label={$t("app.screens.CityMap.title", "City view")} onPress={() => navigation.navigate('CityMap', { side, lat: here.lat, lng: here.lng })} /> : null}
        {here ? <Chip icon="compass" label={$t("app.screens.Travel.directions", "Directions")} onPress={() => Linking.openURL(dirLink(here.lat, here.lng, pl?.name, Platform.OS === 'android'))} /> : null}
        {here && parts.length ? <Chip icon="pin" label={$t('app.screens.Travel.from_me', 'From me')} active={!!me} onPress={() => (me ? setMe(null) : fromMe())} /> : null}
        {v.street && here ? <Chip icon="eye" label={$t("app.screens.Travel.street_view", "Street view")} onPress={() => Linking.openURL(streetLink(here.lat, here.lng))} /> : null}
        {guide && pl?.area ? <Chip icon="search" label={`More in ${pl.area}`} onPress={() => navigation.navigate('TravelGuide', { area: pl.area, side })} /> : null}
        {trips && q.post && pl?.id ? <Chip icon="calendar" label={$t("app.screens.Travel.add_to_a_trip", "Add to a trip")} onPress={() => navigation.navigate('Trips', { add: { id: pl.id, name: pl.name } })} /> : null}
        {v.canSave ? <Chip icon="bookmark" label={saved ? 'On your travel list' : 'Add to travel list'} active={saved} onPress={() => (saved ? navigation.navigate('TravelList', { side }) : save())} /> : null}
      </View>
      {v.about ? <Card><Text style={{ color: C.ink, lineHeight: 21 }}>{v.about.text}</Text>{v.about.url ? <TextLink on={() => openLinkSafely(v.about!.url)} style={{ color: C.violet, fontWeight: '700', marginTop: S.sm }}>{$t("app.screens.Travel.read_more", "Read more")}</TextLink> : null}</Card> : null}
      {pl?.hours || pl?.phone || pl?.site ? <Card style={{ marginTop: S.md }}><Facts i={pl as any} /></Card> : null}
      {here && parts.length ? <Sketch at={here} parts={shown} /> : null}
      {parts.length > 1 ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.md }}><Chip label={$t("app.screens.Travel.all", "All")} active={!tab} onPress={() => setTab('')} />{parts.map(p => <Chip key={p.key} icon={ICON[p.key]} label={p.title} active={tab === p.key} onPress={() => setTab(p.key)} />)}</View> : null}
      {shown.map(p => <Section key={p.key} title={p.title}><Card>{p.items.map((i, n) => <Item key={i.id} i={i} icon={ICON[p.key]} tint={TINT[p.key]} last={n === p.items.length - 1} me={me} />)}</Card></Section>)}
      {!parts.length && !v.about ? <Text style={T.small}>{$t("app.screens.Travel.we_have_no_details_for_this_place_yet", "VibeMap has no details for this place yet.")}</Text> : null}
      {parts.length ? <Text style={[T.small, { marginTop: S.md }]}>{me ? $t('app.screens.Travel.straight_from_you', 'Straight-line distances from where you are. Directions show the real walking or driving distance.') : !v.exact ? $t("app.screens.Travel.distances_are_from_the_middle_of_the_are", "Distances are from the middle of the area.") : $t('app.screens.Travel.straight_from_place', 'Straight-line distances from this place, not from you. Tap From me, or open Directions for the road distance.')}</Text> : null}
      <MapCredit show={!!parts.length || !!pl?.id} />
    </> : null}
  </Screen>{toast}</View>;
}
export function Item({ i, icon, tint, last, extra, me }: { i: TravelItem; icon: IconName; tint: string; last: boolean; extra?: React.ReactNode; me?: At }) {
  const km = me && i.lat != null && i.lng != null ? kmBetween(me, { lat: i.lat, lng: i.lng }) : i.km;
  const [open, setOpen] = useState(false);
  return <View style={last ? null : { borderBottomWidth: 1, borderBottomColor: C.line }}>
    <Row icon={icon} tint={tint} title={i.name} sub={[word(i.kind), far(km) && (me ? `${far(km)} ${$t('app.screens.Travel.from_you', 'from you')}` : far(km))].filter(Boolean).join(', ')} onPress={() => setOpen(!open)} />
    {open ? <View style={{ paddingBottom: S.md }}><Facts i={i} /><TextLink on={() => Linking.openURL(dirLink(i.lat, i.lng, i.name, Platform.OS === 'android'))} style={{ color: C.violet, fontWeight: '700', paddingVertical: vsp(6) }}>{$t("app.screens.Travel.directions", "Directions")}</TextLink>{extra}</View> : null}
  </View>;
}
const Facts = ({ i }: { i: { hours?: string; phone?: string; site?: string } }) => <>
  {i.hours ? <Text style={T.small}>{i.hours}</Text> : null}
  {i.phone ? <TextLink on={() => Linking.openURL(`tel:${i.phone!.replace(/[^+\d]/g, '')}`)} style={{ color: C.violet, fontWeight: '700', paddingVertical: vsp(6) }}>{i.phone}</TextLink> : null}
  {i.site ? <TextLink on={() => openLinkSafely(i.site!)} style={{ color: C.violet, fontWeight: '700', paddingVertical: vsp(6) }} lines={1}>{i.site.replace(/^https?:\/\/(www\.)?/, '')}</TextLink> : null}</>;
/** Where things lie around the place. Drawn here: no map company learns what somebody looks at. */
function Sketch({ at, parts }: { at: { lat: number; lng: number }; parts: TravelView['parts'] }) {
  const all = parts.flatMap(p => p.items.map(i => ({ ...i, tint: TINT[p.key] }))); const dots = spread(at.lat, at.lng, all); const max = Math.max(...all.map(i => i.km ?? 0));
  return <View style={{ height: 220, marginTop: S.md, borderRadius: R.md, backgroundColor: C.violet + '0D', alignItems: 'center', justifyContent: 'center' }} accessible accessibilityRole="image" accessibilityLabel={`${count(all.length, $t("app.screens.Travel.place_around_one", "place around"), $t("app.screens.Travel.place_around_other", "places around"))}, the furthest ${far(max)} away`}>
    <Svg width={204} height={204} viewBox="-102 -102 204 204">{[48, 96].map(r => <Circle key={r} r={r} fill="none" stroke={C.line} strokeWidth={1.5} />)}{dots.map((d, n) => <Circle key={n} cx={d.x * 96} cy={d.y * 96} r={5} fill={all[n].tint} />)}<Circle r={8} fill={C.ink} stroke="#fff" strokeWidth={3} /></Svg>
    <Text style={[T.small, { position: 'absolute', right: 12, bottom: 8 }]}>{$t("app.screens.Travel.circle", "Circle:")} {far(max)}. North is up.</Text></View>;
}

type Save = { id: string; place: string; area: string; note: string; budget: number | null; month: string | null; visited: boolean };
const monthName = (m: string | null) => (m ? date(new Date(`${m}-15T00:00:00Z`), { month: 'long', year: 'numeric', timeZone: 'UTC' }) : '');
const nextMonths = () => { const d = new Date(); return Array.from({ length: 12 }, (_, i) => { const x = new Date(Date.UTC(d.getFullYear(), d.getMonth() + i, 15)); return x.toISOString().slice(0, 7); }); };
export function TravelList({ route }: any) {
  const side: Side = route?.params?.side === 'hush' ? 'hush' : 'glow'; const at = `?side=${side}`;
  const [items, setItems] = useState<Save[] | null>(null); const [open, setOpen] = useState(true); const [err, setErr] = useState<string | null>(null); const [name, setName] = useState(''); const [edit, setEdit] = useState<Save | null>(null); const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const load = () => { setErr(null); call<{ items: Save[]; open: boolean }>('GET', `/travel/list${at}`).then(r => { setItems(r.items); setOpen(r.open); }).catch(e => setErr(e?.message ?? $t('app.screens.Travel.fb2', 'Could not load your list'))); };
  useEffect(load, []);
  const run = (f: () => Promise<unknown>, done?: () => void) => { if (busy) return; setBusy(true); f().then(() => { done?.(); load(); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  const change = (s: Save, b: object) => run(() => call('PATCH', `/travel/list/${s.id}${at}`, b), () => setEdit(null));
  const total = (items ?? []).filter(i => !i.visited).reduce((n, i) => n + (i.budget ?? 0), 0);
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.Travel.travel_list", "Travel list")} sub={$t("app.screens.Travel.places_you_want_to_see_only_you_can_see_", "Places you want to see. Only you can see this list.")} />
    {!open ? <Text style={[T.small, { marginBottom: S.md }]}>{$t("app.screens.Travel.list_closed", "The travel list is off. You can still see and remove what you saved.")}</Text> : <FieldRow><View style={{ flex: 1 }}><Field placeholder={$t("app.screens.Travel.add_a_place", "Add a place")} value={name} onChangeText={setName} maxLength={120} /></View><Btn small title={$t("app.screens.Travel.add", "Add")} disabled={busy || name.trim().length < 2} onPress={() => run(() => call('POST', `/travel/list${at}`, { place: name.trim() }), () => setName(''))} /></FieldRow>}
    <LoadState loading={!items && !err} err={err} onRetry={load} empty={items && !items.length ? 'Your list is empty. Add a place, or save one from a post.' : null} />
    {total ? <Text style={[T.small, { marginBottom: S.md }]}>{$t("app.screens.Travel.planned_budget", "Planned budget: ₹")}{num(total, 3)}</Text> : null}
    {items?.map(i => <Card key={i.id} style={{ marginBottom: 10 }}>
      <Row icon={i.visited ? 'check' : 'pin'} title={i.place} sub={[i.area, monthName(i.month), i.budget ? `₹${num(i.budget, 3)}` : '', i.visited ? 'Visited' : ''].filter(Boolean).join(', ') || undefined} onPress={() => setEdit(edit?.id === i.id ? null : { ...i })} />
      {i.note && edit?.id !== i.id ? <Text style={T.small}>{i.note}</Text> : null}
      {edit?.id === i.id ? <View style={{ marginTop: S.sm }}>
        <Text style={[T.tiny, { marginBottom: 6 }]}>{$t("app.screens.Travel.when", "When")}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: S.md }}>{nextMonths().map(m => <Chip key={m} label={monthName(m)} active={edit.month === m} onPress={() => setEdit({ ...edit, month: edit.month === m ? null : m })} />)}</View>
        <Field label={$t("app.screens.Travel.budget_in_rupees", "Budget in rupees")} keyboardType="number-pad" value={edit.budget == null ? '' : String(edit.budget)} onChangeText={t => setEdit({ ...edit, budget: t.replace(/\D/g, '') ? Number(t.replace(/\D/g, '').slice(0, 8)) : null })} />
        <Field label={$t("app.screens.Travel.note", "Note")} value={edit.note} maxLength={300} multiline onChangeText={t => setEdit({ ...edit, note: t })} />
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{!open ? null : <><Btn small title={$t("app.screens.Travel.save", "Save")} disabled={busy} onPress={() => change(i, { note: edit.note, budget: edit.budget, month: edit.month })} />
          <Btn small kind="ghost" title={i.visited ? 'Not visited yet' : 'I was there'} disabled={busy} onPress={() => change(i, { visited: !i.visited })} /></>}
          <Btn small kind="danger" title={$t("app.screens.Travel.remove", "Remove")} disabled={busy} onPress={() => run(() => call('DELETE', `/travel/list/${i.id}`), () => setEdit(null))} /></View>
      </View> : null}
    </Card>)}
  </Screen>{toast}</View>;
}

/** On the privacy page: what is left on the list, also when the list is off. Nothing saved = nothing shown. */
export function TravelKept({ navigation }: any) {
  const [n, setN] = useState(0); useEffect(() => { call<{ items: Save[] }>('GET', '/travel/list').then(r => setN(r.items.length)).catch(() => {}); }, []);
  return n ? <Card style={{ marginTop: S.md }}><Row icon="pin" title={$t("app.screens.Travel.travel_list", "Travel list")} sub={count(n, $t("app.screens.Travel.place_one", "place"), $t("app.screens.Travel.place_other", "places"))} onPress={() => navigation.navigate('TravelList')} /></Card> : null;
}

export function TravelSettings() {
  const [m, setM] = useState<Mine | null>(null); const [err, setErr] = useState<string | null>(null); const { toast, show } = useToast();
  const load = () => { setErr(null); call<Mine>('GET', '/travel/me').then(setM).catch(e => setErr(e?.message ?? $t('app.screens.Travel.fb3', 'Could not load your settings'))); };
  useEffect(load, []);
  const flip = (side: Side, key: string, on: boolean) => call<Mine>('PUT', '/travel/me', { side, key, on }).then(r => { setM(r); useTravel.setState({ mine: r }); }).catch(e => show(e.message, 'err'));
  const sides = m ? ([['glow', 'In Glow'], ['hush', 'In Hush']] as const).filter(([s]) => m[s].length) : [];
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.Travel.places_and_travel", "Places and travel")} sub={$t("app.screens.Travel.choose_what_you_see_glow_and_hush_are_se", "Choose what you see. Glow and Hush are separate.")} />
    <LoadState loading={!m && !err} err={err} onRetry={load} empty={m && !sides.length ? 'Nothing here is available right now.' : null} />
    {sides.map(([s, t]) => { const all = m![s].find(x => x.key === 'travel'); return <Section key={s} title={t}><Card>{m![s].map(x => { const shut = !!all && !all.on && x.key !== 'travel' && x.key !== 'view360';
      return <Row key={x.key} title={x.title} sub={shut ? 'Off, because Places and travel is off' : undefined} right={<Toggle label={`${x.title}, ${t}`} value={x.on && !shut} onChange={on => { if (!shut) flip(s, x.key, on); }} />} />; })}</Card></Section>; })}
    <Text style={[T.small, { marginTop: S.lg }]}>{$t("app.screens.Travel.we_never_read_your_phone_s_location_for_", "We never read your phone’s location for this.")}</Text>
  </Screen>{toast}</View>;
}
/** Opened without its item (an old link): a plain sentence instead of an empty page. */
export const TravelPlace = withParams(TravelPlacePage, [], 'Place', (p: any) => !!p.route?.params?.post || p.route?.params?.lat != null);
