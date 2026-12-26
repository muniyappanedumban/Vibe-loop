// Area guide (R154, off): everything the place list knows about an area, nearest to its middle first, with staff's alerts and official links.
// Prices, free rooms and timetables are not ours to know: the link leads to who does.
import { t as $t } from '../lib/config';
import { nextStep } from '../lib/nextStep';
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Section, useToast } from '../components/UI';
import { call } from '../lib/api';
import { openLinkSafely } from '../lib/linkSafety';
import { Side, TravelItem, TravelNote, far, isOpen } from '../lib/travel';
import { ICON, Item, TINT, word } from './Travel';
import { MapCredit } from '../components/MapCredit';
import { dateTime } from '../lib/locale';

const until = (t: number) => dateTime(new Date(t), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit', timeZone: 'Asia/Kolkata' });
export const Notes = ({ notes }: { notes: TravelNote[] }) => <>{notes.map(n => <Card key={n.id} style={{ marginBottom: 10, ...(n.sort === 'alert' ? { borderLeftWidth: 4, borderLeftColor: C.danger } : null) }}>
  <Row icon={n.sort === 'alert' ? 'shield' : 'globe'} title={n.title} sub={n.sort === 'alert' && n.until ? `Until ${until(n.until)}` : undefined} onPress={() => openLinkSafely(n.url)} />{n.text ? <Text style={T.small}>{n.text}</Text> : null}</Card>)}</>;

type Page = { area: string; about: { text: string; url: string } | null; parts: { key: string; title: string; places: number }[]; items: TravelItem[]; next: number | null; notes: TravelNote[] };
const AREA_ROWS = 60;
export function TravelGuide({ navigation, route }: any) {
  const side: Side = route?.params?.side === 'hush' ? 'hush' : 'glow'; const area: string = route?.params?.area ?? '';
  const [all, setAll] = useState<{ areas: { area: string; places: number }[]; notes: TravelNote[] } | null>(null); const [d, setD] = useState<Page | null>(null); const [err, setErr] = useState<string | null>(null);
  const [part, setPart] = useState(''); const [q, setQ] = useState(''); const [now, setNow] = useState(false); const [cmp, setCmp] = useState<TravelItem[]>([]); const [busy, setBusy] = useState(false); const { toast, show } = useToast(); const asked = useRef(0);
  const path = (after: number) => `/travel/guide/area?side=${side}&area=${encodeURIComponent(area)}&part=${part}&q=${encodeURIComponent(q.trim())}&after=${after}`;
  const load = () => { const n = ++asked.current; setErr(null); const bad = (e: any) => { if (n === asked.current) setErr(e?.message ?? $t('app.screens.TravelGuide.fb1', 'Could not load this')); };
    if (!area) call<any>('GET', `/travel/guide?side=${side}`).then(r => { if (n === asked.current) setAll(r); }).catch(bad); else call<Page>('GET', path(0)).then(r => { if (n === asked.current) setD(r); }).catch(bad); };
  useEffect(() => { const h = setTimeout(load, q && area ? 300 : 0); return () => clearTimeout(h); }, [area, part, area ? q : '']);   // the area list filters on the phone
  const more = () => { const n = asked.current; setBusy(true); call<Page>('GET', path(d!.next!)).then(r => { if (n === asked.current) setD(x => ({ ...r, items: [...x!.items, ...r.items] })); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  if (!area) return <Screen><Header title={$t("app.screens.TravelGuide.area_guide", "Area guide")} sub={$t("app.screens.TravelGuide.choose_an_area", "Choose an area.")} />
    <LoadState loading={!all && !err} err={err} onRetry={load} empty={all && !all.areas.length ? $t("app.screens.TravelGuide.no_area_is_loaded_yet", "Guides for towns are not here yet. Until then, open Travel for the map, trips and ways to go.") : null} {...nextStep({ route: 'TravelHome', params: { side }, title: $t('app.next.travel', 'Open Travel') })} />{all ? <Notes notes={all.notes} /> : null}
    {all?.areas.length ? <><Field label={$t("app.screens.TravelGuide.find_area", "Find a town or area")} value={q} onChangeText={setQ} placeholder={$t("app.screens.TravelGuide.area_eg", "e.g. Dharmapuri")} />
      {(() => { const w = q.trim().toLowerCase(); const hits = (w ? all.areas.filter(a => a.area.toLowerCase().includes(w)) : [...all.areas].sort((a, b) => b.places - a.places)).slice(0, AREA_ROWS);   // all of India is thousands of towns: drawing them all at once froze the page
        return hits.length ? <Card>{hits.map(a => <Row key={a.area} icon="pin" title={a.area} sub={`${a.places} places`} onPress={() => navigation.push('TravelGuide', { area: a.area, side })} />)}</Card>
          : <Text style={T.small}>{$t("app.screens.TravelGuide.no_area_match", "No town or area by that name yet.")}</Text>; })()}
      {!q.trim() && all.areas.length > AREA_ROWS ? <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.TravelGuide.biggest_first", "The places with the most to see come first. Type a name to find any other.")}</Text> : null}</> : null}</Screen>;
  const at = new Date(); const items = (d?.items ?? []).filter(i => !now || isOpen(i.hours, at)); const picked = (i: TravelItem) => cmp.some(x => x.id === i.id);
  return <View style={{ flex: 1 }}><Screen>
    <Header title={area} sub={$t("app.screens.TravelGuide.nearest_to_the_middle_first", "Nearest to the middle first")} />
    <Field placeholder={$t("app.screens.TravelGuide.find_a_place", "Find a place")} value={q} onChangeText={setQ} maxLength={60} />
    <LoadState loading={!d && !err} err={err} onRetry={load} />
    {d ? <><Notes notes={d.notes} />
      {d.about && !q && !part ? <Card style={{ marginBottom: S.md }}><Text style={{ color: C.ink, lineHeight: 21 }}>{d.about.text}</Text></Card> : null}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}><Chip label={$t("app.screens.Travel.all", "All")} active={!part} onPress={() => setPart('')} />{d.parts.map(p => <Chip key={p.key} icon={ICON[p.key]} label={p.title} active={part === p.key} onPress={() => setPart(p.key)} />)}<Chip icon="check" label={$t("app.screens.TravelGuide.open_now", "Open now")} active={now} onPress={() => setNow(!now)} /></View>
      {now ? <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.TravelGuide.only_places_whose_hours_we_know", "Only places whose hours we know. Call before you go.")}</Text> : null}
      {cmp.length ? <Section title={$t("app.screens.TravelGuide.compare", "Compare")}><Card>{cmp.map(i => <Row key={i.id} icon={ICON.travelStays} title={i.name} sub={[word(i.kind), far(i.km), i.phone ? 'phone' : '', i.site ? 'website' : ''].filter(Boolean).join(', ')} right={<Btn small kind="ghost" title={$t("app.screens.Travel.remove", "Remove")} onPress={() => setCmp(cmp.filter(x => x.id !== i.id))} />} />)}
        <Text style={T.small}>{$t("app.screens.TravelGuide.ask_them_for_price_and_free_rooms", "Ask them for the price and free rooms.")}</Text></Card></Section> : null}
      {items.length ? <Card style={{ marginTop: S.md }}>{items.map((i, n) => { const k = d.parts.find(p => p.key === part)?.key ?? partOf(i.kind); return <Item key={i.id} i={i} icon={ICON[k]} tint={TINT[k]} last={n === items.length - 1}
        extra={k === 'travelStays' ? <Chip label={picked(i) ? $t("app.screens.TravelGuide.in_the_comparison", "In the comparison") : $t("app.screens.TravelGuide.compare", "Compare")} active={picked(i)} onPress={() => setCmp(picked(i) ? cmp.filter(x => x.id !== i.id) : [...cmp, i].slice(-4))} /> : undefined} />; })}</Card> : <Text style={[T.small, { marginTop: S.md }]}>{$t("app.screens.TravelGuide.nothing_found_here", "Nothing found here.")}</Text>}
      {d.next != null ? <Btn small kind="ghost" title={$t("app.screens.TravelGuide.show_more", "Show more")} disabled={busy} onPress={more} style={{ marginTop: S.md }} /> : null}
      <MapCredit show={!!d.items.length} /></> : null}
  </Screen>{toast}</View>;
}
const OF: Record<string, string> = { hotel: 'travelStays', guest_house: 'travelStays', hostel: 'travelStays', restaurant: 'travelFood', cafe: 'travelFood', ferry_terminal: 'travelWays', bus_station: 'travelWays', station: 'travelWays', metro: 'travelWays',
  attraction: 'travelSights', museum: 'travelSights', gallery: 'travelSights', viewpoint: 'travelSights' };
const partOf = (kind: string) => OF[kind] ?? 'travelHelp';
