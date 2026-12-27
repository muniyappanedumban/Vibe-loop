// Provider set-up: the "Catering and events" page of a store. Everything the server asks for in PUT /catering/stores/{sid}: open or not, kind, type, what it does, guests, prices, menus and packages,
// the items catalogue (event planners), staff rates, travel, preparation, blocked days, team, gallery, policy, website. The provider types its own prices; nothing is fixed in the app.
import React, { useEffect, useState } from 'react';
import { Image, ScrollView, Text, View } from 'react-native';
import { C, S, T, vsp } from '../theme/tokens';
import { Btn, Chip, Field, Header, LoadState, Screen, Segmented, ToggleRow } from '../components/UI';
import { Card } from '../components/CompactCard';
import { t as $t } from '../lib/config';
import { confirm } from '../lib/dialog';
import { pickMany } from '../lib/media';
import { mediaUri } from '../lib/mediaUri';
import { clearEdited, markEdited, useEditGuard } from '../lib/unsaved';
import { uploadMedia } from '../lib/uploads';
import { useScreenKey } from '../lib/usePulled';
import { bold, gap, useLoad, wrap } from '../screens/shop/bits';
import { api, Head, K, Line, useCateringOn, useParts, useRun } from './kit';
import { groupWord, ITEM_GROUPS, kindWord, paperStateWord, perWord, PROVIDER_TYPES, roleWord, showsItems, typeWord, vegWord, type Item, type Menu, type Setup, type Start, type Team } from './rules';

const ROLES = ['head_chef', 'chef', 'kitchen', 'serving', 'supervisor', 'delivery', 'setup'] as const;
const PERS: Item['per'][] = ['event', 'unit', 'hour', 'guest'];
const uid = () => `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
const num = (s: string) => { const n = Number(String(s).replace(/[^\d.]/g, '')); return Number.isFinite(n) ? n : 0; };
const rs = (paise: number | null | undefined) => (paise == null ? '' : String(Math.round(paise) / 100));
const paise = (s: string) => (s.trim() === '' ? null : Math.round(num(s) * 100));

/** A number, as the provider types it. `money`: rupees on the screen, paise on the server. */
function Num({ label, value, onChange, money, hint }: { label: string; value: number | null | undefined; onChange: (n: number | null) => void; money?: boolean; hint?: string }) {
  const [s, setS] = useState(money ? rs(value) : value == null ? '' : String(value));
  useEffect(() => { setS(money ? rs(value) : value == null ? '' : String(value)); }, [value, money]);
  return <Field label={money ? `${label} (₹)` : label} value={s} keyboardType="decimal-pad" placeholder={hint} onChangeText={v => { setS(v); onChange(money ? paise(v) : v.trim() === '' ? null : num(v)); }} />;
}
const Pick = ({ all, chosen, onChange, word }: { all: { id: string; name: string }[]; chosen: string[]; onChange: (v: string[]) => void; word?: (id: string) => string }) =>
  <View style={wrap}>{all.map(x => <Chip key={x.id} label={word ? word(x.id) : x.name} active={chosen.includes(x.id)} onPress={() => onChange(chosen.includes(x.id) ? chosen.filter(y => y !== x.id) : [...chosen, x.id])} />)}</View>;
const Words = ({ label, value, onChange, hint }: { label: string; value: string[]; onChange: (v: string[]) => void; hint?: string }) =>
  <Field label={label} value={value.join(', ')} placeholder={hint} onChangeText={v => onChange(v.split(',').map(x => x.trim()).filter(Boolean))} />;

function MenuEdit({ m, onChange, onRemove, packageOf }: { m: Menu; onChange: (m: Menu) => void; onRemove: () => void; packageOf: boolean }) {
  return <Card style={{ marginTop: S.sm }}>
    <Field label={packageOf ? $t(K + 'package_name', 'Package name') : $t(K + 'menu_name', 'Menu name')} value={m.name} onChangeText={name => onChange({ ...m, name })} />
    <View style={[wrap, { marginTop: S.sm }]}>{(['veg', 'nonveg', 'mixed'] as const).map(v => <Chip key={v} label={vegWord(v, $t)} active={m.veg === v} onPress={() => onChange({ ...m, veg: v })} />)}</View>
    <Num label={$t(K + 'per_guest_price', 'Price a guest')} money value={m.perGuest} onChange={n => onChange({ ...m, perGuest: n ?? 0 })} />
    <Words label={$t(K + 'dishes', 'Dishes')} value={m.items} hint={$t(K + 'dishes_hint', 'Rice, sambar, two curries, sweet…')} onChange={items => onChange({ ...m, items })} />
    {packageOf ? <Words label={$t(K + 'includes', 'Includes')} value={m.includes ?? []} hint={$t(K + 'includes_hint', 'Serving staff, plates, water…')} onChange={includes => onChange({ ...m, includes })} /> : null}
    <Head>{$t(K + 'slabs', 'Price by guest count')}</Head>
    {m.slabs.map((sl, i) => <View key={i} style={{ flexDirection: 'row', gap: S.sm, alignItems: 'flex-end' }}>
      <View style={{ flex: 1 }}><Num label={$t(K + 'slab_from', 'From guests')} value={sl.from} onChange={n => onChange({ ...m, slabs: m.slabs.map((x, j) => (j === i ? { ...x, from: n ?? 0 } : x)) })} /></View>
      <View style={{ flex: 1 }}><Num label={$t(K + 'per_guest_price', 'Price a guest')} money value={sl.perGuest} onChange={n => onChange({ ...m, slabs: m.slabs.map((x, j) => (j === i ? { ...x, perGuest: n ?? 0 } : x)) })} /></View>
      <Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} onPress={() => onChange({ ...m, slabs: m.slabs.filter((_, j) => j !== i) })} /></View>)}
    <View style={{ flexDirection: 'row', gap: S.sm, marginTop: S.sm }}><Btn small kind="ghost" icon="plus" title={$t(K + 'add_slab', 'Add a slab')} onPress={() => onChange({ ...m, slabs: [...m.slabs, { from: 0, to: null, perGuest: m.perGuest }] })} /><Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} onPress={onRemove} /></View>
  </Card>;
}

export function CateringSetup({ navigation, route }: any) {
  const on = useCateringOn(); const parts = useParts(); const sid = String(route?.params?.id ?? ''); const { toast, show, busy, run } = useRun();
  const ek = useScreenKey(); useEditGuard(navigation, ek);
  const first = useLoad<Start>(() => api.start(), [on]); const st = first.d;
  const q = useLoad<Setup>(() => api.setup(sid), [sid, on]);
  const [s, setS] = useState<Setup | null>(null); const [day, setDay] = useState(''); useEffect(() => { if (q.d) setS(q.d); }, [q.d]);
  const title = $t(K + 'door', 'Catering and events');
  if (!on) return <Screen><Header title={title} /><LoadState empty={$t(K + 'off', 'Catering and event bookings aren’t open here yet.')} /></Screen>;
  if (!s || !st) return <Screen><Header title={title} />{q.state}{first.state}</Screen>;
  const set = (p: Partial<Setup>) => { setS(x => (x ? { ...x, ...p } : x)); markEdited(ek); };
  const kind = s.kind ?? 'catering'; const items = showsItems(kind);
  const kinds = st.kinds?.length ? st.kinds : [{ id: 'catering', name: kindWord('catering', $t) }, { id: 'event_plan', name: kindWord('event_plan', $t) }];
  const save = () => run(async () => { q.put(await api.saveSetup(sid, s)); clearEdited(ek); show($t(K + 'saved_ok', 'Saved.')); });
  const addPhotos = () => run(async () => { for (const m of await pickMany('gallery', { allow: 'images', max: Math.max(0, 12 - s.gallery.length) })) { const u = await uploadMedia(m.uri, m.mime, m.name); set({ gallery: [...s.gallery, { kind: 'photo', url: u.url }] }); } });
  const staffRate = (r: string) => s.staffRates[r] ?? { perHour: 0, minHours: 0, overtimeBps: 0, meals: false };
  return <Screen><Header title={title} right={<Btn small title={$t(K + 'save', 'Save')} onPress={save} disabled={busy} />} />
    <ScrollView contentContainerStyle={{ padding: S.lg, paddingBottom: 64 }} keyboardShouldPersistTaps="handled">
      <ToggleRow label={$t(K + 'open_bookings', 'Take catering and event bookings')} value={s.on} onChange={v => set({ on: v })} />
      <Text style={T.small}>{$t(K + 'open_note', 'Customers find you in Food, Catering & Events only while this is on and your store is open.')}</Text>
      <Head>{$t(K + 'what_you_do', 'What you do')}</Head>
      <Segmented options={kinds.map(k => ({ key: k.id, label: k.name }))} value={kind} onChange={k => set({ kind: k as Setup['kind'] })} />
      <View style={[wrap, { marginTop: S.sm }]}>{PROVIDER_TYPES.map(x => <Chip key={x} label={typeWord(x, $t)} active={s.type === x} onPress={() => set({ type: x })} />)}</View>
      <Head>{$t(K + 'events', 'Events you serve')}</Head><Pick all={st.events} chosen={s.events} onChange={events => set({ events })} />
      {!items ? <><Head>{$t(K + 'cuisines', 'Cuisines')}</Head><Pick all={st.cuisines.map(c => ({ id: c, name: c }))} chosen={s.cuisines} onChange={cuisines => set({ cuisines })} />
        <Head>{$t(K + 'diets', 'Diets you can do')}</Head><Pick all={st.diets} chosen={s.diets} onChange={diets => set({ diets })} /></> : null}
      <Head>{$t(K + 'styles', 'Serving styles')}</Head><Pick all={st.styles} chosen={s.styles} onChange={styles => set({ styles })} />
      <Head>{$t(K + 'services', 'Services')}</Head><Pick all={st.services} chosen={s.services} onChange={services => set({ services })} />
      <Head>{$t(K + 'size_reach', 'Size and reach')}</Head>
      <View style={{ flexDirection: 'row', gap: S.sm }}><View style={{ flex: 1 }}><Num label={$t(K + 'least_guests', 'Fewest guests')} value={s.guests.least} onChange={n => set({ guests: { ...s.guests, least: n ?? 0 } })} /></View><View style={{ flex: 1 }}><Num label={$t(K + 'most_guests', 'Most guests')} value={s.guests.most} onChange={n => set({ guests: { ...s.guests, most: n ?? 0 } })} /></View></View>
      <Num label={$t(K + 'min_order', 'Smallest order')} money value={s.minValue} onChange={minValue => set({ minValue })} hint={$t(K + 'optional', 'Optional')} />
      <View style={{ flexDirection: 'row', gap: S.sm }}><View style={{ flex: 1 }}><Num label={$t(K + 'ahead_days', 'Book at least (days ahead)')} value={s.aheadDays} onChange={n => set({ aheadDays: n ?? 0 })} /></View><View style={{ flex: 1 }}><Num label={$t(K + 'per_day', 'Events a day')} value={s.perDay} onChange={n => set({ perDay: n ?? 1 })} /></View></View>
      <Num label={$t(K + 'travel_km', 'How far you go (km)')} value={s.travelKm} onChange={n => set({ travelKm: n ?? 0 })} />
      <Words label={$t(K + 'areas', 'Areas you serve')} value={s.areas} hint={$t(K + 'areas_hint', 'Towns, PIN codes or districts, with commas')} onChange={areas => set({ areas })} />
      {!items ? <><Head>{$t(K + 'rates', 'Price a guest, when no menu is chosen')}</Head>
        {(['veg', 'nonveg', 'mixed'] as const).map(v => <Num key={v} label={vegWord(v, $t)} money value={s.rates[v]} onChange={n => set({ rates: { ...s.rates, [v]: n } })} hint={$t(K + 'optional', 'Optional')} />)}
        <Head>{$t(K + 'menus', 'Menus')}</Head>
        {s.menus.map((m, i) => <MenuEdit key={m.id} m={m} packageOf={false} onChange={x => set({ menus: s.menus.map((y, j) => (j === i ? x : y)) })} onRemove={() => set({ menus: s.menus.filter((_, j) => j !== i) })} />)}
        <Btn small kind="ghost" icon="plus" title={$t(K + 'add_menu', 'Add a menu')} style={{ marginTop: S.sm }} onPress={() => set({ menus: [...s.menus, { id: uid(), name: '', veg: 'veg', items: [], perGuest: 0, slabs: [] }] })} />
        <Head>{$t(K + 'packages', 'Packages')}</Head>
        {s.packages.map((m, i) => <MenuEdit key={m.id} m={m} packageOf onChange={x => set({ packages: s.packages.map((y, j) => (j === i ? x : y)) })} onRemove={() => set({ packages: s.packages.filter((_, j) => j !== i) })} />)}
        <Btn small kind="ghost" icon="plus" title={$t(K + 'add_package', 'Add a package')} style={{ marginTop: S.sm }} onPress={() => set({ packages: [...s.packages, { id: uid(), name: '', veg: 'mixed', items: [], perGuest: 0, slabs: [], includes: [] }] })} /></> : null}
      <Head>{items ? $t(K + 'items_planner', 'What you offer') : $t(K + 'items_extra', 'Extras')}</Head>
      <Text style={T.small}>{items ? $t(K + 'items_planner_note', 'Decoration, venue, stage, sound, photo, video, make-up, transport, rituals, entertainment, flowers: each with its price.') : $t(K + 'items_extra_note', 'Drinks, live counters, equipment, set-up, clean-up, delivery: each with its price.')}</Text>
      {(s.items ?? []).map((it, i) => { const put = (x: Partial<Item>) => set({ items: (s.items ?? []).map((y, j) => (j === i ? { ...y, ...x } : y)) }); return <Card key={it.id} style={{ marginTop: S.sm }}>
        <Field label={$t(K + 'item_name', 'Name')} value={it.name} onChangeText={name => put({ name })} />
        <View style={[wrap, { marginTop: S.sm }]}>{ITEM_GROUPS.map(g => <Chip key={g} label={groupWord(g, $t)} active={it.group === g} onPress={() => put({ group: g })} />)}</View>
        <View style={{ flexDirection: 'row', gap: S.sm, alignItems: 'flex-end' }}><View style={{ flex: 1 }}><Num label={$t(K + 'price', 'Price')} money value={it.amount} onChange={n => put({ amount: n ?? 0 })} /></View></View>
        <View style={[wrap, { marginTop: S.sm }]}>{PERS.map(p => <Chip key={p} label={perWord(p, $t)} active={it.per === p} onPress={() => put({ per: p })} />)}</View>
        <Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} style={{ marginTop: S.sm }} onPress={() => set({ items: (s.items ?? []).filter((_, j) => j !== i) })} /></Card>; })}
      <Btn small kind="ghost" icon="plus" title={$t(K + 'add_item', 'Add an item')} style={{ marginTop: S.sm }} onPress={() => set({ items: [...(s.items ?? []), { id: uid(), name: '', group: items ? 'decoration' : 'beverages', amount: 0, per: 'event' }] })} />
      {parts.staff ? <><Head>{$t(K + 'staff_rates', 'Staff you send')}</Head>
        {ROLES.map(r => { const v = staffRate(r); const put = (x: Partial<typeof v>) => set({ staffRates: { ...s.staffRates, [r]: { ...v, ...x } } }); return <View key={r} style={{ marginTop: S.sm }}><Text style={[T.body, bold()]}>{roleWord(r, $t)}</Text>
          <View style={{ flexDirection: 'row', gap: S.sm }}><View style={{ flex: 1 }}><Num label={$t(K + 'per_hour_rate', 'An hour')} money value={v.perHour || null} onChange={n => put({ perHour: n ?? 0 })} /></View><View style={{ flex: 1 }}><Num label={$t(K + 'min_hours', 'Least hours')} value={v.minHours || null} onChange={n => put({ minHours: n ?? 0 })} /></View><View style={{ flex: 1 }}><Num label={$t(K + 'overtime_pct', 'Overtime %')} value={v.overtimeBps ? v.overtimeBps / 100 : null} onChange={n => put({ overtimeBps: Math.round((n ?? 0) * 100) })} /></View></View>
          <ToggleRow label={$t(K + 'meals', 'Customer gives meals')} value={v.meals} onChange={meals => put({ meals })} /></View>; })}</> : null}
      {parts.travel ? <><Head>{$t(K + 'travel', 'Travel')}</Head>
        <Num label={$t(K + 'free_km', 'Free up to (km)')} value={s.travel.freeKm} onChange={n => set({ travel: { ...s.travel, freeKm: n ?? 0 } })} />
        <Num label={$t(K + 'per_km', 'A kilometre after that')} money value={s.travel.perKm} onChange={perKm => set({ travel: { ...s.travel, perKm } })} hint={$t(K + 'optional', 'Optional')} />
        <Num label={$t(K + 'fixed_travel', 'Or a fixed travel charge')} money value={s.travel.fixed} onChange={fixed => set({ travel: { ...s.travel, fixed } })} hint={$t(K + 'optional', 'Optional')} />
        <Num label={$t(K + 'vehicle', 'Vehicle')} money value={s.travel.vehicle} onChange={vehicle => set({ travel: { ...s.travel, vehicle } })} hint={$t(K + 'optional', 'Optional')} />
        <Num label={$t(K + 'outstation', 'Outstation, a day')} money value={s.travel.outstationPerDay} onChange={outstationPerDay => set({ travel: { ...s.travel, outstationPerDay } })} hint={$t(K + 'optional', 'Optional')} />
        <Num label={$t(K + 'stay', 'Stay, a night')} money value={s.travel.stayPerNight} onChange={stayPerNight => set({ travel: { ...s.travel, stayPerNight } })} hint={$t(K + 'optional', 'Optional')} /></> : null}
      <Head>{$t(K + 'prep', 'Preparation')}</Head>
      <Text style={T.small}>{$t(K + 'prep_note', 'Days you need before each kind of event. The booking shows the customer when the menu and guest count must be final.')}</Text>
      {st.events.filter(e => s.events.includes(e.id)).map(e => <Num key={e.id} label={e.name} value={s.prep[e.id]} onChange={n => { const prep = { ...s.prep }; if (n == null) delete prep[e.id]; else prep[e.id] = n; set({ prep }); }} hint={$t(K + 'days', 'Days')} />)}
      <Head>{$t(K + 'blocked', 'Days you don’t take')}</Head>
      <View style={wrap}>{s.blocked.map(d => <Chip key={d} label={d} active onPress={() => set({ blocked: s.blocked.filter(x => x !== d) })} says={$t(K + 'tap_remove', 'Tap to remove')} />)}</View>
      <View style={{ flexDirection: 'row', gap: S.sm, alignItems: 'flex-end' }}><View style={{ flex: 1 }}><Field label={$t(K + 'add_day', 'Add a day')} value={day} placeholder="2027-01-14" onChangeText={setDay} /></View><Btn small kind="ghost" icon="plus" title={$t(K + 'add', 'Add')} disabled={!/^\d{4}-\d{2}-\d{2}$/.test(day)} onPress={() => { if (!s.blocked.includes(day)) set({ blocked: [...s.blocked, day].sort() }); setDay(''); }} /></View>
      <Head>{$t(K + 'team', 'Your team')}</Head>
      {s.team.map((m, i) => { const put = (x: Partial<Team & { phone?: string }>) => set({ team: s.team.map((y, j) => (j === i ? { ...y, ...x } : y)) }); return <Card key={i} style={{ marginTop: S.sm }}>
        <View style={wrap}>{['owner', 'manager', ...ROLES].map(r => <Chip key={r} label={roleWord(r, $t)} active={m.role === r} onPress={() => put({ role: r })} />)}</View>
        <Field label={$t(K + 'name', 'Name')} value={m.name} onChangeText={name => put({ name })} />
        <Field label={$t(K + 'experience', 'Experience')} value={m.experience} placeholder={$t(K + 'experience_hint', '8 years, weddings and temple feasts')} onChangeText={experience => put({ experience })} />
        <Words label={$t(K + 'languages', 'Languages')} value={m.languages} onChange={languages => put({ languages })} />
        <Words label={$t(K + 'skills', 'Skills')} value={m.skills} onChange={skills => put({ skills })} />
        <Field label={$t(K + 'phone_optional', 'Phone (shown only after a booking is confirmed)')} value={m.phone ?? ''} keyboardType="phone-pad" onChangeText={phone => put({ phone })} />
        <Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} style={{ marginTop: S.sm }} onPress={() => set({ team: s.team.filter((_, j) => j !== i) })} /></Card>; })}
      <Btn small kind="ghost" icon="plus" title={$t(K + 'add_person', 'Add a person')} style={{ marginTop: S.sm }} onPress={() => set({ team: [...s.team, { role: 'chef', name: '', photo: null, experience: '', languages: [], skills: [] }] })} />
      <Head>{$t(K + 'gallery', 'Photos of your work')}</Head>
      <View style={[wrap, gap]}>{s.gallery.map((g, i) => <View key={g.url + i}><Image source={{ uri: mediaUri(g.url) ?? undefined }} style={{ width: 88, height: 88, borderRadius: 12, backgroundColor: C.violetSoft }} accessibilityIgnoresInvertColors />
        <Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} onPress={async () => { if (await confirm({ title: $t(K + 'remove_photo', 'Remove this photo?') })) set({ gallery: s.gallery.filter((_, j) => j !== i) }); }} /></View>)}</View>
      <Btn small kind="ghost" icon="camera" title={$t(K + 'add_photos', 'Add photos')} style={{ marginTop: S.sm }} disabled={busy || s.gallery.length >= 12} onPress={addPhotos} />
      {s.papers?.length ? <><Head>{$t(K + 'licences', 'Licences and papers')}</Head>
        <Text style={T.small}>{$t(K + 'licences_note', 'Upload in your Trust vault. Customers see a badge only for the types LoopVib shows, and only after a check; never the file or the number.')}</Text>
        <Card style={{ marginTop: S.sm }}>{s.papers.map(p => <Line key={p.paper} a={`${p.name}${p.needed ? '' : ` · ${$t(K + 'optional', 'Optional')}`}`} b={paperStateWord(p.state, $t)} sub={s.shown?.includes(p.paper) ? $t(K + 'shown_to_customers', 'Shown to customers when checked') : undefined} />)}</Card>
        <Btn small kind="ghost" icon="archive" title={$t(K + 'open_vault', 'Open Trust vault')} style={{ marginTop: S.sm }} onPress={() => navigation.navigate('ShopStorePapers', { id: sid })} /></> : null}
      <Head>{$t(K + 'policy', 'Policy')}</Head>
      <Field label={$t(K + 'cancel_policy', 'Cancellation')} value={s.policy.cancel} multiline placeholder={$t(K + 'cancel_hint', 'Free until 7 days before; half the advance after that…')} onChangeText={cancel => set({ policy: { ...s.policy, cancel } })} />
      <Field label={$t(K + 'terms', 'Terms')} value={s.policy.terms} multiline onChangeText={terms => set({ policy: { ...s.policy, terms } })} />
      <Field label={$t(K + 'website', 'Website')} value={s.site ?? ''} autoCapitalize="none" keyboardType="url" placeholder="https://" onChangeText={site => set({ site })} />
      {s.loopvibSite ? <Text style={[T.small, { marginTop: vsp(4) }]}>{$t(K + 'loopvib_site_is', 'Your LoopVib Site: {u}').replace('{u}', s.loopvibSite)}</Text> : null}
      <View style={{ flexDirection: 'row', gap: S.sm, marginTop: S.lg }}><Btn title={$t(K + 'save', 'Save')} onPress={save} disabled={busy} /><Btn kind="ghost" icon="calendar" title={$t(K + 'desk', 'Provider desk')} onPress={() => navigation.navigate('CateringDesk', { id: sid })} /></View>
      {parts.fees || parts.plans ? <Text style={[T.small, { marginTop: S.md }]}>{$t(K + 'fees_note', 'LoopVib’s fee, commission and plans are set by LoopVib and shown on your desk. Customers pay you directly for the rest.')}</Text> : null}
    </ScrollView>{toast}</Screen>;
}
