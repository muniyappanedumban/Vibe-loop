// Book a caterer or an event planner, one step after the other: event, day and time, place, guests, food (or items), staff and services, then the price from the server and Book or Request a quote.
import React, { useEffect, useRef, useState } from 'react';
import { ScrollView, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Chip, Field, Header, LoadState, Row, Screen, Tag } from '../components/UI';
import { Card } from '../components/CompactCard';
import { FieldRow } from '../components/FieldRow';
import { t as $t } from '../lib/config';
import { inr } from '../lib/locale';
import { whereIAm } from '../lift/where';
import { useEditGuard } from '../lib/unsaved';
import { useScreenKey } from '../lib/usePulled';
import { bold, useLoad, wrap } from '../screens/shop/bits';
import { api, Head, K, Line, Money, useCateringOn, useParts, useRun, when } from './kit';
import { MenuCard } from './Provider';
import { canPrice, deadlineWord, doneSteps, firstOpen, groupWord, guestsOf, perWord, roleWord, showsItems, STEPS, stepWord, type Kind, type Need, type Price, type Provider, type Step } from './rules';

const thisMonth = () => new Date().toISOString().slice(0, 7);
const Num = ({ label, value, onChange }: { label: string; value: number; onChange: (n: number) => void }) => <View style={{ flex: 1 }}><Field label={label} value={value ? String(value) : ''} keyboardType="number-pad" onChangeText={v => onChange(Math.max(0, Number(v.replace(/\D/g, '')) || 0))} /></View>;

export function CateringBook({ navigation, route }: any) {
  useEditGuard(navigation, useScreenKey());
  const on = useCateringOn(); const parts = useParts(); const sid = String(route?.params?.id ?? ''); const { toast, show, busy, run } = useRun();
  const q = useLoad<Provider>(() => api.provider(sid), [sid, on]); const d = q.d; const kind: Kind = (d?.kind ?? route?.params?.kind ?? 'catering') as Kind;
  const start = useLoad(() => api.start(), [on]); const st = start.d;
  const [need, setNeed] = useState<Partial<Need>>({ guests: { veg: 0, nonveg: 0 }, diet: [], services: [], staff: [], items: [], custom: [] });
  const [step, setStep] = useState<Step>('event'); const [month, setMonth] = useState(thisMonth()); const [dish, setDish] = useState(''); const [note, setNote] = useState('');
  const [price, setPrice] = useState<Price | null>(null); const [priceErr, setPriceErr] = useState<string | null>(null);
  const days = useLoad(() => api.days(sid, month), [sid, month, on]); const key = useRef(`vl${Date.now().toString(36)}${Math.random().toString(36).slice(2, 10)}`);      // one booking per wizard, however often the button is tapped
  const set = (p: Partial<Need>) => { setNeed(n => ({ ...n, ...p })); setPrice(null); };
  const done = doneSteps(need, kind);
  useEffect(() => { if (step !== 'review' || !canPrice(need, kind)) return; let live = true; setPrice(null); setPriceErr(null);
    api.price(sid, need as Need).then(p => { if (live) setPrice(p); }).catch(e => { if (live) setPriceErr(e?.message ?? ''); }); return () => { live = false; }; }, [step, need, sid, kind]);
  if (!on) return <Screen><Header title={$t(K + 'book', 'Book or ask for a quote')} /><LoadState empty={$t(K + 'off', 'Catering and event bookings aren’t open here yet.')} /></Screen>;
  if (!d || !st) return <Screen><Header title={$t(K + 'book', 'Book or ask for a quote')} />{q.state ?? start.state}</Screen>;
  const g = need.guests ?? { veg: 0, nonveg: 0 }; const items = d.items ?? []; const planner = showsItems(kind);
  const next = () => { const i = STEPS.indexOf(step); setStep(STEPS[Math.min(STEPS.length - 1, i + 1)]); };
  const send = (quote: boolean) => run(async () => { if (!price) return; const v = await api.book(sid, need as Need, quote, note.trim(), key.current, price.total); show(quote ? $t(K + 'quote_sent', 'Quote asked for. The provider answers in the app.') : $t(K + 'booked', 'Booking sent. The provider answers in the app.')); navigation.replace('CateringBooking', { id: v.id }); });
  const qty = (id: string) => need.items?.find(i => i.id === id)?.qty ?? 0;
  const setQty = (id: string, n: number) => set({ items: [...(need.items ?? []).filter(i => i.id !== id), ...(n > 0 ? [{ id, qty: n }] : [])] });
  return <View style={{ flex: 1 }}><Screen><Header title={d.name} sub={$t(K + 'book_sub', 'Step by step. The price comes from the provider’s own rates.')} />
    <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: S.sm, paddingVertical: S.sm }}>{STEPS.map(s => <Chip key={s} label={stepWord(s, $t)} icon={done[s] ? 'check' : undefined} active={step === s} onPress={() => setStep(s)} />)}</ScrollView>
    {step === 'event' ? <Card><Head>{$t(K + 'q_event', 'What is the occasion?')}</Head><View style={wrap}>{(st.events.length ? st.events : d.events.map(x => ({ id: x, name: x }))).map(ev => <Chip key={ev.id} label={ev.name} active={need.event === ev.id} onPress={() => { set({ event: ev.id }); }} />)}</View>
      {st.styles.length ? <><Head>{$t(K + 'q_style', 'How is it served?')}</Head><View style={wrap}>{st.styles.map(x => <Chip key={x.id} label={x.name} active={need.style === x.id} onPress={() => set({ style: need.style === x.id ? undefined : x.id })} />)}</View></> : null}
      <Btn title={$t(K + 'next', 'Next')} disabled={!done.event} style={{ marginTop: S.md }} onPress={next} /></Card> : null}
    {step === 'when' ? <Card><Head>{$t(K + 'q_day', 'Which day?')}</Head>
      <View style={{ flexDirection: 'row', gap: S.sm, alignItems: 'center' }}><Btn small kind="ghost" icon="chevron" title={$t(K + 'prev_month', 'Earlier')} onPress={() => { const [y, m] = month.split('-').map(Number); setMonth(`${m === 1 ? y - 1 : y}-${String(m === 1 ? 12 : m - 1).padStart(2, '0')}`); }} /><Text style={bold()}>{month}</Text><Btn small kind="ghost" icon="chevron" title={$t(K + 'next_month', 'Later')} onPress={() => { const [y, m] = month.split('-').map(Number); setMonth(`${m === 12 ? y + 1 : y}-${String(m === 12 ? 1 : m + 1).padStart(2, '0')}`); }} /></View>
      {days.d ? <View style={wrap}>{days.d.days.map(x => <Chip key={x.day} label={x.day.slice(8)} active={need.day === x.day} says={x.free ? x.day : `${x.day}: ${x.why ?? $t(K + 'busy', 'busy')}`} onPress={x.free ? () => set({ day: x.day }) : undefined} color={x.free ? C.violet : C.line} />)}</View> : days.state}
      {days.d?.earliest ? <Text style={T.small}>{$t(K + 'earliest', 'Earliest free day: {d}').replace('{d}', days.d.earliest)}</Text> : null}
      <View style={{ flexDirection: 'row', gap: S.sm }}><View style={{ flex: 1 }}><Field label={$t(K + 'from', 'From (HH:MM)')} value={need.from ?? ''} onChangeText={v => set({ from: v })} /></View><View style={{ flex: 1 }}><Field label={$t(K + 'until', 'Until (HH:MM)')} value={need.until ?? ''} onChangeText={v => set({ until: v })} /></View></View>
      <Btn title={$t(K + 'next', 'Next')} disabled={!done.when} style={{ marginTop: S.md }} onPress={next} /></Card> : null}
    {step === 'where' ? <Card><Head>{$t(K + 'q_where', 'Where is the event?')}</Head>
      <Field label={$t(K + 'pin', 'PIN code of the venue')} value={need.lat != null ? '' : need.pin ?? ''} placeholder={need.lat != null ? $t(K + 'here', 'Where I am now') : undefined} keyboardType="number-pad" maxLength={6} onChangeText={v => set({ pin: v.replace(/\D/g, ''), lat: undefined, lng: undefined })} />
      <Btn small kind="ghost" icon="pin" title={$t(K + 'near', 'Use where I am')} disabled={busy} style={{ alignSelf: 'flex-start' }} onPress={() => run(async () => { const w = await whereIAm(m => show(m, 'err')); if (w) set({ lat: w.lat, lng: w.lng, pin: undefined }); })} />
      {parts.travel ? <Text style={T.small}>{$t(K + 'travel_note', 'Travel is worked out from the distance to the venue and marked as estimated until the provider confirms it.')}</Text> : null}
      <Btn title={$t(K + 'next', 'Next')} disabled={!done.where} style={{ marginTop: S.md }} onPress={next} /></Card> : null}
    {step === 'guests' ? <Card><Head>{$t(K + 'q_guests', 'How many guests?')}</Head>
      <View style={{ flexDirection: 'row', gap: S.sm }}><Num label={$t(K + 'veg_guests', 'Veg')} value={g.veg} onChange={n => set({ guests: { ...g, veg: n } })} />{planner ? null : <Num label={$t(K + 'nonveg_guests', 'Non-veg')} value={g.nonveg} onChange={n => set({ guests: { ...g, nonveg: n } })} />}</View>
      <Text style={T.small}>{$t(K + 'guests_total', '{n} guests in all. {a} to {b} with this provider.').replace('{n}', String(guestsOf(g))).replace('{a}', String(d.guests.least)).replace('{b}', String(d.guests.most))}</Text>
      {!planner && st.diets.length ? <><Head>{$t(K + 'q_diet', 'Any diet needs?')}</Head><View style={wrap}>{st.diets.map(x => <Chip key={x.id} label={x.name} active={need.diet?.includes(x.id)} onPress={() => set({ diet: need.diet?.includes(x.id) ? need.diet.filter(y => y !== x.id) : [...(need.diet ?? []), x.id] })} />)}</View></> : null}
      <Btn title={$t(K + 'next', 'Next')} disabled={!done.guests} style={{ marginTop: S.md }} onPress={next} /></Card> : null}
    {step === 'food' ? <Card>{planner ? <><Head>{$t(K + 'q_items', 'What should they bring?')}</Head>
        {[...new Set(items.map(i => i.group))].map(gr => <View key={gr}><Text style={[bold(), { marginTop: S.sm }]}>{groupWord(gr, $t)}</Text>{items.filter(i => i.group === gr).map(i => <View key={i.id} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, paddingVertical: 4 }}><View style={{ flex: 1 }}><Text style={T.body}>{i.name}</Text><Text style={T.small}>{inr(i.amount)} {perWord(i.per, $t)}</Text></View>
          <Btn small kind="ghost" title="−" hint={$t(K + 'less', 'One less')} onPress={() => setQty(i.id, qty(i.id) - 1)} /><Text style={bold()}>{qty(i.id)}</Text><Btn small kind="ghost" title="+" hint={$t(K + 'more', 'One more')} onPress={() => setQty(i.id, qty(i.id) + 1)} /></View>)}</View>)}
        {!items.length ? <LoadState empty={$t(K + 'no_items', 'The planner has not listed items yet. Ask for a quote.')} /> : null}</>
      : <><Head>{$t(K + 'q_food', 'Menu or package?')}</Head>
        {d.packages.map(m => <MenuCard key={m.id} m={m} chosen={need.packageId === m.id} onPick={() => set({ packageId: m.id, menuId: undefined, custom: [] })} />)}
        {d.menus.map(m => <MenuCard key={m.id} m={m} chosen={need.menuId === m.id} onPick={() => set({ menuId: m.id, packageId: undefined, custom: [] })} />)}
        <Head>{$t(K + 'custom', 'Or your own menu')}</Head><FieldRow><Field label={$t(K + 'dish', 'A dish')} value={dish} onChangeText={setDish} /><Btn small title={$t(K + 'add', 'Add')} disabled={dish.trim().length < 2} onPress={() => { set({ custom: [...(need.custom ?? []), { name: dish.trim(), veg: true }], menuId: undefined, packageId: undefined }); setDish(''); }} /></FieldRow>
        <View style={wrap}>{(need.custom ?? []).map((c, i) => <Chip key={i} label={`${c.name} · ${c.veg ? $t(K + 'veg', 'Veg') : $t(K + 'nonveg', 'Non-veg')}`} active onPress={() => set({ custom: need.custom!.map((x, j) => (j === i ? { ...x, veg: !x.veg } : x)) })} onLongPress={() => set({ custom: need.custom!.filter((_, j) => j !== i) })} />)}</View>
        {items.length ? <><Head>{$t(K + 'extras', 'Extras')}</Head>{items.map(i => <View key={i.id} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, paddingVertical: 4 }}><View style={{ flex: 1 }}><Text style={T.body}>{i.name}</Text><Text style={T.small}>{groupWord(i.group, $t)} · {inr(i.amount)} {perWord(i.per, $t)}</Text></View>
          <Btn small kind="ghost" title="−" hint={$t(K + 'less', 'One less')} onPress={() => setQty(i.id, qty(i.id) - 1)} /><Text style={bold()}>{qty(i.id)}</Text><Btn small kind="ghost" title="+" hint={$t(K + 'more', 'One more')} onPress={() => setQty(i.id, qty(i.id) + 1)} /></View>)}</> : null}</>}
      <Btn title={$t(K + 'next', 'Next')} disabled={!done.food} style={{ marginTop: S.md }} onPress={next} /></Card> : null}
    {step === 'staff' ? <Card>{st.services.length ? <><Head>{$t(K + 'q_services', 'Which services?')}</Head><View style={wrap}>{st.services.filter(s => !d.services.length || d.services.includes(s.id)).map(s => <Chip key={s.id} label={s.name} active={need.services?.includes(s.id)} onPress={() => set({ services: need.services?.includes(s.id) ? need.services.filter(y => y !== s.id) : [...(need.services ?? []), s.id] })} />)}</View></> : null}
      {parts.staff ? <><Head>{$t(K + 'q_staff', 'Serving people')}</Head><Text style={T.small}>{$t(K + 'staff_note', 'Leave it empty and the provider suggests the staff for your guests and event. Hours are the serving hours.')}</Text>
        {['server', 'chef', 'supervisor', 'setup'].map(r => { const row = need.staff?.find(s => s.role === r); return <View key={r} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm, paddingVertical: 4 }}><Text style={[T.body, { flex: 1 }]}>{roleWord(r, $t)}</Text>
          <Btn small kind="ghost" title="−" hint={$t(K + 'less', 'One less')} onPress={() => set({ staff: (row?.count ?? 0) <= 1 ? (need.staff ?? []).filter(s => s.role !== r) : (need.staff ?? []).map(s => (s.role === r ? { ...s, count: s.count - 1 } : s)) })} /><Text style={bold()}>{row?.count ?? 0}</Text>
          <Btn small kind="ghost" title="+" hint={$t(K + 'more', 'One more')} onPress={() => set({ staff: row ? (need.staff ?? []).map(s => (s.role === r ? { ...s, count: s.count + 1 } : s)) : [...(need.staff ?? []), { role: r, count: 1, hours: 4 }] })} /></View>; })}</> : null}
      <Field label={$t(K + 'note', 'Anything else for the provider')} value={note} onChangeText={setNote} multiline />
      <Btn title={$t(K + 'see_price', 'See the price')} style={{ marginTop: S.md }} onPress={() => setStep('review')} /></Card> : null}
    {step === 'review' ? <Card>{!canPrice(need, kind) ? <><LoadState empty={$t(K + 'not_yet', 'Some steps are still open.')} /><Btn small title={stepWord(firstOpen(need, kind), $t)} onPress={() => setStep(firstOpen(need, kind))} /></>
      : !price ? <LoadState loading={!priceErr} err={priceErr} onRetry={() => set({})} />
      : <><Head>{$t(K + 'price', 'Price')}</Head>{price.estimated ? <Tag label={$t(K + 'estimated', 'Estimated')} color={C.ink} bg={C.violetSoft} /> : null}
        <Money p={price} side="customer" />
        <Line a={$t(K + 'per_guest', 'A guest')} b={inr(price.perGuest)} /><Line a={$t(K + 'advance', 'Advance')} b={inr(price.advance)} /><Line a={$t(K + 'balance', 'Balance')} b={inr(price.balance)} />
        {price.staff?.suggested?.length ? <Text style={T.small}>{$t(K + 'staff_suggested', 'Suggested staff')}: {price.staff.suggested.map(s => `${s.count} ${roleWord(s.role, $t)}`).join(', ')}</Text> : null}
        <Head>{$t(K + 'deadlines', 'Dates that matter')}</Head>{Object.entries(price.deadlines ?? {}).filter(([, v]) => v).map(([k, v]) => <Row key={k} icon="clock" title={deadlineWord(k, $t)} sub={when(v)} />)}
        <View style={{ flexDirection: 'row', gap: S.sm, flexWrap: 'wrap', marginTop: S.md }}>
          {parts.quotes ? <Btn kind="ghost" icon="comment" title={$t(K + 'request_quote', 'Request a quote')} disabled={busy} onPress={() => send(true)} /> : null}
          <Btn icon="check" title={$t(K + 'book_now', 'Book')} disabled={busy} onPress={() => send(false)} /></View>
        <Text style={[T.tiny, { marginTop: S.sm }]}>{$t(K + 'book_note', 'Nothing is paid here. The provider confirms first; then you pay the advance to the provider and tell the app.')}</Text></>}</Card> : null}
  </Screen>{toast}</View>;
}
