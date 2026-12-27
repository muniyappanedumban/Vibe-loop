// Provider set-up: the "Catering and events" page of a store. Everything PUT /catering/stores/{sid} takes: open or not, type, what it does, guests, prices a guest, menus and packages with
// guest-count bands, the items catalogue (planners and extras), staff rates, travel, preparation days, blocked days, team, gallery, policy, about. The provider types its own prices; the app
// fixes none. The admin's lists (events, styles, roles, bands…) come with the page; the store's papers stay in the Trust vault and only their state shows here.
import React, { useEffect, useState } from 'react';
import { Image, ScrollView, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Chip, Field, Header, LoadState, Screen, Tag, ToggleRow } from '../components/UI';
import { Card } from '../components/CompactCard';
import { DayField } from '../components/DayField';
import { FieldRow } from '../components/FieldRow';
import { PhoneField } from '../components/PhoneField';
import { t as $t } from '../lib/config';
import { confirm } from '../lib/dialog';
import { pickMany } from '../lib/media';
import { mediaUri } from '../lib/mediaUri';
import { clearEdited, markEdited, useEditGuard } from '../lib/unsaved';
import { uploadMedia } from '../lib/uploads';
import { useScreenKey } from '../lib/usePulled';
import { bold, gap, useLoad, wrap } from '../screens/shop/bits';
import { api, Head, K, Line, useCateringOn, useParts, useRun } from './kit';
import { groupWord, ITEM_GROUPS, kindWord, paperStateWord, perWord, roleWord, showsItems, storeStateWord, typeWord, vegWord, type Item, type Kinds, type Menu, type Rate, type Setup, type SetupWrap, type Slab, type Team } from './rules';

const PERS: Item['per'][] = ['event', 'unit', 'hour', 'guest'];
const uid = () => `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
const num = (s: string) => { const n = Number(String(s).replace(/[^\d.]/g, '')); return Number.isFinite(n) ? n : 0; };
const rs = (paise: number | null | undefined) => (paise == null ? '' : String(Math.round(paise) / 100));
const paise = (s: string) => (s.trim() === '' ? null : Math.round(num(s) * 100));
const named = (r: Record<string, string> | undefined) => Object.entries(r ?? {}).map(([id, name]) => ({ id, name }));

/** A number, as the provider types it. `money`: rupees on the screen, paise on the server. */
function Num({ label, value, onChange, money, hint }: { label: string; value: number | null | undefined; onChange: (n: number | null) => void; money?: boolean; hint?: string }) {
  const [s, setS] = useState(money ? rs(value) : value == null ? '' : String(value));
  useEffect(() => { setS(money ? rs(value) : value == null ? '' : String(value)); }, [value, money]);
  return <Field label={money ? `${label} (₹)` : label} value={s} keyboardType="decimal-pad" placeholder={hint} onChangeText={v => { setS(v); onChange(money ? paise(v) : v.trim() === '' ? null : num(v)); }} />;
}
const Pick = ({ all, chosen, onChange }: { all: { id: string; name: string }[]; chosen: string[]; onChange: (v: string[]) => void }) =>
  <View style={wrap}>{all.map(x => <Chip key={x.id} label={x.name} active={chosen.includes(x.id)} onPress={() => onChange(chosen.includes(x.id) ? chosen.filter(y => y !== x.id) : [...chosen, x.id])} />)}</View>;
const Words = ({ label, value, onChange, hint }: { label: string; value: string[]; onChange: (v: string[]) => void; hint?: string }) =>
  <Field label={label} value={value.join(', ')} placeholder={hint} onChangeText={v => onChange(v.split(',').map(x => x.trim()).filter(Boolean))} />;

/** Guest-count bands with their own veg / non-veg price a guest; empty = the plain price stands for that band. */
function Slabs({ slabs, bands, onChange }: { slabs: Slab[]; bands: [number, number | null][]; onChange: (s: Slab[]) => void }) {
  const put = (i: number, x: Partial<Slab>) => onChange(slabs.map((y, j) => (j === i ? { ...y, ...x } : y)));
  const free = bands.filter(([a]) => !slabs.some(s => s.from === a));
  return <View>{slabs.map((sl, i) => <View key={i} style={{ marginTop: S.sm }}><Text style={[T.small, bold()]}>{sl.from}{sl.to ? `–${sl.to}` : '+'} {$t(K + 'guests_word', 'guests')}</Text>
    <View style={{ flexDirection: 'row', gap: S.sm }}><View style={{ flex: 1 }}><Num label={$t(K + 'veg', 'Veg')} money value={sl.veg} onChange={veg => put(i, { veg })} hint={$t(K + 'plain_price', 'Plain price')} /></View><View style={{ flex: 1 }}><Num label={$t(K + 'nonveg', 'Non-veg')} money value={sl.nonveg} onChange={nonveg => put(i, { nonveg })} hint={$t(K + 'plain_price', 'Plain price')} /></View></View>
    <Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} onPress={() => onChange(slabs.filter((_, j) => j !== i))} /></View>)}
    {free.length ? <View style={[wrap, { marginTop: S.sm }]}>{free.map(([a, b]) => <Chip key={a} icon="plus" label={`${a}${b ? `–${b}` : '+'}`} onPress={() => onChange([...slabs, { from: a, to: b }].sort((x, y) => x.from - y.from))} />)}</View> : null}</View>;
}

function MenuEdit({ m, bands, onChange, onRemove, packageOf }: { m: Menu; bands: [number, number | null][]; onChange: (m: Menu) => void; onRemove: () => void; packageOf: boolean }) {
  return <Card style={{ marginTop: S.sm }}>
    <Field label={packageOf ? $t(K + 'package_name', 'Package name') : $t(K + 'menu_name', 'Menu name')} value={m.name} onChangeText={name => onChange({ ...m, name })} />
    <View style={[wrap, { marginTop: S.sm }]}>{(['veg', 'nonveg', 'mixed'] as const).map(v => <Chip key={v} label={vegWord(v, $t)} active={m.kind === v} onPress={() => onChange({ ...m, kind: v })} />)}</View>
    <View style={{ flexDirection: 'row', gap: S.sm }}>{m.kind !== 'nonveg' ? <View style={{ flex: 1 }}><Num label={$t(K + 'veg_guest_price', 'Veg, a guest')} money value={m.perGuest?.veg} onChange={veg => onChange({ ...m, perGuest: { ...m.perGuest, veg } })} /></View> : null}
      {m.kind !== 'veg' ? <View style={{ flex: 1 }}><Num label={$t(K + 'nonveg_guest_price', 'Non-veg, a guest')} money value={m.perGuest?.nonveg} onChange={nonveg => onChange({ ...m, perGuest: { ...m.perGuest, nonveg } })} /></View> : null}</View>
    <Words label={$t(K + 'dishes', 'Dishes')} value={m.items} hint={$t(K + 'dishes_hint', 'Rice, sambar, two curries, sweet…')} onChange={items => onChange({ ...m, items })} />
    {packageOf ? <Words label={$t(K + 'includes', 'Includes')} value={m.includes ?? []} hint={$t(K + 'includes_hint', 'Serving staff, plates, water…')} onChange={includes => onChange({ ...m, includes })} /> : null}
    <Field label={$t(K + 'about_menu', 'A line about it')} value={m.about ?? ''} onChangeText={about => onChange({ ...m, about })} />
    <Head>{$t(K + 'slabs', 'Price by guest count')}</Head>
    <Slabs slabs={m.slabs ?? []} bands={bands} onChange={slabs => onChange({ ...m, slabs })} />
    <Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} style={{ marginTop: S.sm }} onPress={onRemove} />
  </Card>;
}

export function CateringSetup({ navigation, route }: any) {
  const on = useCateringOn(); const parts = useParts(); const sid = String(route?.params?.id ?? ''); const { toast, show, busy, run } = useRun();
  const ek = useScreenKey(); useEditGuard(navigation, ek);
  const q = useLoad<SetupWrap>(() => api.setup(sid), [sid, on]); const w = q.d;
  const [s, setS] = useState<Setup | null>(null); const [day, setDay] = useState('');
  useEffect(() => { if (w) setS(w.setup ?? {}); }, [w]);
  const title = $t(K + 'door', 'Catering and events');
  if (!on) return <Screen><Header title={title} /><LoadState empty={$t(K + 'off', 'Catering and event bookings aren’t open here yet.')} /></Screen>;
  if (!w || !s) return <Screen><Header title={title} />{q.state}</Screen>;
  const ks: Kinds = w.kinds; const set = (p: Partial<Setup>) => { setS(x => (x ? { ...x, ...p } : x)); markEdited(ek); };
  const items = showsItems(w.kind); const bands = ks.slabs ?? []; const roles = named(ks.roles); const types = (ks.types ?? []).filter(x => (items ? x === 'event_planner' || x === 'company' || x === 'individual' : x !== 'event_planner'));
  const roleName = (id: string) => (roleWord(id, $t) === id ? ks.roles?.[id] ?? id : roleWord(id, $t));
  const save = () => run(async () => { const r = await api.saveSetup(sid, s); q.put({ ...w, setup: r.setup }); clearEdited(ek); show($t(K + 'saved_done', 'Saved.')); });
  const gallery = s.gallery ?? []; const addPhotos = () => run(async () => { for (const m of await pickMany('gallery', { allow: 'images', max: Math.max(0, 12 - gallery.length) })) { const u = await uploadMedia(m.uri, m.mime, m.name); set({ gallery: [...(s.gallery ?? []), { kind: 'events', url: u.url, caption: '' }] }); } });
  const rate = (r: string): Rate => s.staffRates?.[r] ?? {}; const putRate = (r: string, x: Partial<Rate>) => set({ staffRates: { ...(s.staffRates ?? {}), [r]: { ...rate(r), ...x } } });
  const travel = s.travel ?? {}; const putTravel = (x: Partial<NonNullable<Setup['travel']>>) => set({ travel: { ...travel, ...x } });
  const team = s.team ?? []; const putTeam = (i: number, x: Partial<Team>) => set({ team: team.map((y, j) => (j === i ? { ...y, ...x } : y)) });
  const papers = w.papers?.papers ?? [];
  return <Screen><Header title={title} sub={kindWord(w.kind, $t)} right={<Btn small title={$t(K + 'save', 'Save')} onPress={save} disabled={busy} />} />
    <ScrollView contentContainerStyle={{ padding: S.lg, paddingBottom: 64 }} keyboardShouldPersistTaps="handled">
      <Card><View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, flexWrap: 'wrap' }}><Tag label={storeStateWord(w.state, $t)} color={C.ink} bg={w.state === 'open' ? C.violetSoft : C.line} />{w.reason ? <Text style={[T.small, { flex: 1 }]}>{w.reason}</Text> : null}</View>
        <ToggleRow label={$t(K + 'open_bookings', 'Take catering and event bookings')} value={!!s.on} onChange={v => set({ on: v })} />
        <Text style={T.small}>{$t(K + 'open_note', 'Customers find you in Food, Catering & Events only while this is on and your store is open.')}</Text></Card>
      <Head>{$t(K + 'what_you_do', 'What you do')}</Head>
      <View style={wrap}>{types.map(x => <Chip key={x} label={typeWord(x, $t)} active={s.type === x} onPress={() => set({ type: x })} />)}</View>
      <Field label={$t(K + 'about_you', 'About you (shown on your page)')} value={s.about ?? ''} multiline onChangeText={about => set({ about })} />
      <Head>{$t(K + 'events_serve', 'Events you serve')}</Head><Pick all={named(ks.events)} chosen={s.events ?? []} onChange={events => set({ events })} />
      {!items ? <><Head>{$t(K + 'cuisines', 'Cuisines')}</Head><Pick all={(ks.cuisines ?? []).map(c => ({ id: c, name: c }))} chosen={s.cuisines ?? []} onChange={cuisines => set({ cuisines })} />
        <Head>{$t(K + 'diets', 'Diets you can do')}</Head><Pick all={named(ks.diets)} chosen={s.diets ?? []} onChange={diets => set({ diets })} /></> : null}
      <Head>{$t(K + 'styles', 'Serving styles')}</Head><Pick all={named(ks.styles)} chosen={s.styles ?? []} onChange={styles => set({ styles })} />
      <Head>{$t(K + 'services', 'Services')}</Head><Pick all={named(ks.services)} chosen={s.services ?? []} onChange={services => set({ services })} />
      <Head>{$t(K + 'size_reach', 'Size and reach')}</Head>
      <View style={{ flexDirection: 'row', gap: S.sm }}><View style={{ flex: 1 }}><Num label={$t(K + 'least_guests', 'Fewest guests')} value={s.guests?.least} onChange={least => set({ guests: { ...s.guests, least } })} /></View><View style={{ flex: 1 }}><Num label={$t(K + 'most_guests', 'Most guests')} value={s.guests?.most} onChange={most => set({ guests: { ...s.guests, most } })} /></View></View>
      <Num label={$t(K + 'min_order', 'Smallest order')} money value={s.minValue} onChange={minValue => set({ minValue })} hint={$t(K + 'optional', 'Optional')} />
      <View style={{ flexDirection: 'row', gap: S.sm }}><View style={{ flex: 1 }}><Num label={$t(K + 'ahead_days', 'Book at least (days ahead)')} value={s.aheadDays} onChange={aheadDays => set({ aheadDays })} /></View><View style={{ flex: 1 }}><Num label={$t(K + 'per_day', 'Events a day')} value={s.perDay} onChange={perDay => set({ perDay })} /></View></View>
      <ToggleRow label={$t(K + 'urgent_ok', 'Take urgent bookings inside the notice period')} value={!!s.urgentOk} onChange={urgentOk => set({ urgentOk })} />
      <Num label={$t(K + 'travel_km', 'How far you go (km)')} value={s.travelKm} onChange={travelKm => set({ travelKm })} />
      <Words label={$t(K + 'areas', 'Areas you serve')} value={s.areas ?? []} hint={$t(K + 'areas_hint', 'Towns, PIN codes or districts, with commas')} onChange={areas => set({ areas })} />
      {!items ? <><Head>{$t(K + 'rates', 'Price a guest for a custom menu')}</Head>
        <View style={{ flexDirection: 'row', gap: S.sm }}><View style={{ flex: 1 }}><Num label={$t(K + 'veg', 'Veg')} money value={s.rates?.veg} onChange={veg => set({ rates: { ...s.rates, veg } })} hint={$t(K + 'optional', 'Optional')} /></View><View style={{ flex: 1 }}><Num label={$t(K + 'nonveg', 'Non-veg')} money value={s.rates?.nonveg} onChange={nonveg => set({ rates: { ...s.rates, nonveg } })} hint={$t(K + 'optional', 'Optional')} /></View></View>
        <Text style={T.small}>{$t(K + 'rates_note', 'Leave both empty and custom menus go by quote only.')}</Text>
        <Slabs slabs={s.slabs ?? []} bands={bands} onChange={slabs => set({ slabs })} />
        <ToggleRow label={$t(K + 'gst_on_top', 'GST is added on top of my prices')} value={!!s.gstOnTop} onChange={gstOnTop => set({ gstOnTop })} />
        <Head>{$t(K + 'menus', 'Menus')}</Head>
        {(s.menus ?? []).map((m, i) => <MenuEdit key={m.id} m={m} bands={bands} packageOf={false} onChange={x => set({ menus: (s.menus ?? []).map((y, j) => (j === i ? x : y)) })} onRemove={() => set({ menus: (s.menus ?? []).filter((_, j) => j !== i) })} />)}
        <Btn small kind="ghost" icon="plus" title={$t(K + 'add_menu', 'Add a menu')} style={{ marginTop: S.sm }} onPress={() => set({ menus: [...(s.menus ?? []), { id: uid(), name: '', kind: 'veg', items: [], perGuest: {}, slabs: [] }] })} />
        <Head>{$t(K + 'packages', 'Packages')}</Head>
        {(s.packages ?? []).map((m, i) => <MenuEdit key={m.id} m={m} bands={bands} packageOf onChange={x => set({ packages: (s.packages ?? []).map((y, j) => (j === i ? x : y)) })} onRemove={() => set({ packages: (s.packages ?? []).filter((_, j) => j !== i) })} />)}
        <Btn small kind="ghost" icon="plus" title={$t(K + 'add_package', 'Add a package')} style={{ marginTop: S.sm }} onPress={() => set({ packages: [...(s.packages ?? []), { id: uid(), name: '', kind: 'mixed', items: [], perGuest: {}, slabs: [], includes: [] }] })} /></> : null}
      <Head>{items ? $t(K + 'items_planner', 'What you offer') : $t(K + 'items_extra', 'Extras')}</Head>
      <Text style={T.small}>{items ? $t(K + 'items_planner_note', 'Decoration, venue, stage, sound, photo, video, make-up, transport, rituals, entertainment, flowers: each with its price.') : $t(K + 'items_extra_note', 'Drinks, live counters, equipment, set-up, clean-up, delivery: each with its price.')}</Text>
      {(s.items ?? []).map((it, i) => { const put = (x: Partial<Item>) => set({ items: (s.items ?? []).map((y, j) => (j === i ? { ...y, ...x } : y)) }); return <Card key={it.id} style={{ marginTop: S.sm }}>
        <Field label={$t(K + 'item_name', 'Name')} value={it.name} onChangeText={name => put({ name })} />
        <View style={[wrap, { marginTop: S.sm }]}>{ITEM_GROUPS.map(g => <Chip key={g} label={groupWord(g, $t)} active={it.group === g} onPress={() => put({ group: g })} />)}</View>
        <Num label={$t(K + 'price', 'Price')} money value={it.amount} onChange={n => put({ amount: n ?? 0 })} />
        <View style={[wrap, { marginTop: S.sm }]}>{PERS.map(p => <Chip key={p} label={perWord(p, $t)} active={it.per === p} onPress={() => put({ per: p })} />)}</View>
        <Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} style={{ marginTop: S.sm }} onPress={() => set({ items: (s.items ?? []).filter((_, j) => j !== i) })} /></Card>; })}
      <Btn small kind="ghost" icon="plus" title={$t(K + 'add_item', 'Add an item')} style={{ marginTop: S.sm }} onPress={() => set({ items: [...(s.items ?? []), { id: uid(), name: '', group: items ? 'decoration' : 'beverages', amount: 0, per: 'event' }] })} />
      {parts.staff && roles.length ? <><Head>{$t(K + 'staff_rates', 'Staff you send')}</Head>
        {roles.map(r => { const v = rate(r.id); return <View key={r.id} style={{ marginTop: S.sm }}><Text style={[T.body, bold()]}>{roleName(r.id)}</Text>
          <View style={{ flexDirection: 'row', gap: S.sm }}><View style={{ flex: 1 }}><Num label={$t(K + 'per_hour_rate', 'An hour')} money value={v.perHour} onChange={perHour => putRate(r.id, { perHour })} /></View><View style={{ flex: 1 }}><Num label={$t(K + 'min_hours', 'Least hours')} value={v.minHours} onChange={minHours => putRate(r.id, { minHours })} /></View></View>
          <View style={{ flexDirection: 'row', gap: S.sm }}><View style={{ flex: 1 }}><Num label={$t(K + 'overtime_after', 'Overtime after (hours)')} value={v.overtimeAfterH} onChange={overtimeAfterH => putRate(r.id, { overtimeAfterH })} /></View><View style={{ flex: 1 }}><Num label={$t(K + 'overtime_pct', 'Overtime %')} value={v.overtimeBps != null ? v.overtimeBps / 100 : null} onChange={n => putRate(r.id, { overtimeBps: n == null ? null : Math.round(n * 100) })} /></View><View style={{ flex: 1 }}><Num label={$t(K + 'meals_charge', 'Meals')} money value={v.meals} onChange={meals => putRate(r.id, { meals })} hint={$t(K + 'optional', 'Optional')} /></View></View></View>; })}</> : null}
      {parts.travel ? <><Head>{$t(K + 'travel', 'Travel')}</Head>
        <Num label={$t(K + 'free_km', 'Free up to (km)')} value={travel.freeKm} onChange={freeKm => putTravel({ freeKm })} />
        <Num label={$t(K + 'per_km', 'A kilometre after that')} money value={travel.perKm} onChange={perKm => putTravel({ perKm })} hint={$t(K + 'optional', 'Optional')} />
        <Num label={$t(K + 'fixed_travel', 'Or a fixed travel charge')} money value={travel.fixed} onChange={fixed => putTravel({ fixed })} hint={$t(K + 'optional', 'Optional')} />
        <Num label={$t(K + 'vehicle', 'Vehicle')} money value={travel.vehicle} onChange={vehicle => putTravel({ vehicle })} hint={$t(K + 'optional', 'Optional')} />
        <Num label={$t(K + 'outstation', 'Outstation, a day')} money value={travel.outstationPerDay} onChange={outstationPerDay => putTravel({ outstationPerDay })} hint={$t(K + 'optional', 'Optional')} />
        <Num label={$t(K + 'stay', 'Stay, a night')} money value={travel.stayPerNight} onChange={stayPerNight => putTravel({ stayPerNight })} hint={$t(K + 'optional', 'Optional')} /></> : null}
      <Head>{$t(K + 'prep', 'Preparation')}</Head>
      <Text style={T.small}>{$t(K + 'prep_note', 'Days you need before each kind of event. The booking shows the customer when the menu and guest count must be final.')}</Text>
      {named(ks.events).filter(e => (s.events ?? []).includes(e.id)).map(e => <Num key={e.id} label={e.name} value={s.prep?.[e.id]} onChange={n => { const prep = { ...(s.prep ?? {}) }; if (n == null) delete prep[e.id]; else prep[e.id] = n; set({ prep }); }} hint={$t(K + 'days', 'Days')} />)}
      <Head>{$t(K + 'blocked', 'Days you don’t take')}</Head>
      <View style={wrap}>{(s.blocked ?? []).map(d => <Chip key={d} label={d} active onPress={() => set({ blocked: (s.blocked ?? []).filter(x => x !== d) })} says={$t(K + 'tap_remove', 'Tap to remove')} />)}</View>
      <FieldRow><DayField label={$t(K + 'add_day', 'Add a day')} value={day} onDay={setDay} /><Btn small kind="ghost" icon="plus" title={$t(K + 'add', 'Add')} disabled={!/^\d{4}-\d{2}-\d{2}$/.test(day)} onPress={() => { if (!(s.blocked ?? []).includes(day)) set({ blocked: [...(s.blocked ?? []), day].sort() }); setDay(''); }} /></FieldRow>
      <Head>{$t(K + 'team', 'Your team')}</Head>
      {team.map((m, i) => <Card key={i} style={{ marginTop: S.sm }}>
        <View style={wrap}>{roles.map(r => <Chip key={r.id} label={roleName(r.id)} active={m.role === r.id} onPress={() => putTeam(i, { role: r.id })} />)}</View>
        <Field label={$t(K + 'name', 'Name')} value={m.name} onChangeText={name => putTeam(i, { name })} />
        <Field label={$t(K + 'experience', 'Experience')} value={m.experience} placeholder={$t(K + 'experience_hint', '8 years, weddings and temple feasts')} onChangeText={experience => putTeam(i, { experience })} />
        <Words label={$t(K + 'languages', 'Languages')} value={m.languages} onChange={languages => putTeam(i, { languages })} />
        <Words label={$t(K + 'skills', 'Skills')} value={m.skills} onChange={skills => putTeam(i, { skills })} />
        <PhoneField label={$t(K + 'phone_optional', 'Mobile (only you see it)')} value={m.phone ?? ''} onChange={phone => putTeam(i, { phone })} />
        <Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} style={{ marginTop: S.sm }} onPress={() => set({ team: team.filter((_, j) => j !== i) })} /></Card>)}
      <Btn small kind="ghost" icon="plus" title={$t(K + 'add_person', 'Add a person')} style={{ marginTop: S.sm }} onPress={() => set({ team: [...team, { role: roles[0]?.id ?? 'chef', name: '', photo: null, experience: '', languages: [], skills: [] }] })} />
      <Head>{$t(K + 'gallery', 'Photos of your work')}</Head>
      <View style={[wrap, gap]}>{gallery.map((g, i) => <View key={g.url + i} style={{ width: 150 }}><Image source={{ uri: mediaUri(g.url) ?? undefined }} style={{ width: 150, height: 100, borderRadius: 12, backgroundColor: C.violetSoft }} accessibilityIgnoresInvertColors />
        <Field label={$t(K + 'caption', 'Caption')} value={g.caption ?? ''} onChangeText={caption => set({ gallery: gallery.map((y, j) => (j === i ? { ...y, caption } : y)) })} />
        <Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} onPress={async () => { if (await confirm({ title: $t(K + 'remove_photo', 'Remove this photo?') })) set({ gallery: gallery.filter((_, j) => j !== i) }); }} /></View>)}</View>
      <Btn small kind="ghost" icon="camera" title={$t(K + 'add_photos', 'Add photos')} style={{ marginTop: S.sm }} disabled={busy || gallery.length >= 12} onPress={addPhotos} />
      {papers.length ? <><Head>{$t(K + 'licences', 'Licences and papers')}</Head>
        <Text style={T.small}>{$t(K + 'licences_note', 'Upload in your Trust vault. Customers see a badge only for the types LoopVib shows, and only after a check; never the file or the number.')}</Text>
        <Card style={{ marginTop: S.sm }}>{papers.map(p => <Line key={p.paper} a={`${p.name}${p.how === 'needed' ? '' : ` · ${$t(K + 'optional', 'Optional')}`}`} b={paperStateWord(p.state, $t)} sub={[w.shown?.[p.paper] ? $t(K + 'shown_to_customers', 'Shown to customers when checked') : '', p.why ?? ''].filter(Boolean).join(' · ') || undefined} />)}</Card>
        <Btn small kind="ghost" icon="archive" title={$t(K + 'open_vault', 'Open Trust vault')} style={{ marginTop: S.sm }} onPress={() => navigation.navigate('ShopStorePapers', { id: sid })} /></> : null}
      <Head>{$t(K + 'policy', 'Policy')}</Head>
      <Field label={$t(K + 'cancel_policy', 'Cancellation')} value={s.policy?.cancel ?? ''} multiline placeholder={$t(K + 'cancel_hint', 'Free until 7 days before; half the advance after that…')} onChangeText={cancel => set({ policy: { ...s.policy, cancel } })} />
      <Field label={$t(K + 'terms', 'Terms')} value={s.policy?.terms ?? ''} multiline onChangeText={terms => set({ policy: { ...s.policy, terms } })} />
      {w.notice?.text ? <Text style={[T.tiny, { marginTop: S.sm }]}>{w.notice.text}</Text> : null}
      <View style={{ flexDirection: 'row', gap: S.sm, marginTop: S.lg }}><Btn title={$t(K + 'save', 'Save')} onPress={save} disabled={busy} /><Btn kind="ghost" icon="calendar" title={$t(K + 'desk', 'Provider desk')} onPress={() => navigation.navigate('CateringDesk', { id: sid })} /></View>
      {parts.fees || parts.plans ? <Text style={[T.small, { marginTop: S.md }]}>{$t(K + 'fees_note', 'LoopVib’s fee, commission and plans are set by LoopVib and shown on your desk. Customers pay you directly for the rest.')}</Text> : null}
    </ScrollView>{toast}</Screen>;
}
