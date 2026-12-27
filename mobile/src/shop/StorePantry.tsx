// A store's ingredients (shopPantry, OFF): the list, one ingredient with its book, what a dish needs, waste. Server: shop_pantry.py.
import React, { useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { Btn, Card, Chip, Field, LoadState, Row, Section, Segmented, Tag, ToggleRow, useToast } from '../components/UI';
import { confirm } from '../lib/dialog';
import { online } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { dateTime, inr } from '../lib/locale';
import { C, S, T } from '../theme/tokens';
import { amount, toMilli } from './pantryRules';
import { keep, type Pantry, type PantryDish, type PantryItem, type PantryOne, type PantryWaste } from './storeApi';
import { Frame, Off, Wait, failed, useLoad, useStore, wrap } from './storeKit';
import { goodDay, isoDay, newKey, toCount, toPaise } from './storeRules';

const K = 'app.shop.pantry.';
type Kind = 'counted' | 'in' | 'wasted';
type Tab = 'list' | 'dishes' | 'waste';

export function ShopStorePantry({ route }: any) {
  const id = String(route?.params?.id ?? ''), on = useSwitch('shopPantry'), { store } = useStore(id); const { toast, show } = useToast();
  const [tab, setTab] = useState<Tab>('list'), [q, setQ] = useState(''), [low, setLow] = useState(false), [open, setOpen] = useState<string | null>(null), [busy, setBusy] = useState(false);
  const l = useLoad(id && on ? () => keep.pantry(id) : null, [id, on]), one = useLoad(open ? () => keep.pantryOne(id, open) : null, [id, open]);
  const title = $t(K + 'title', 'Ingredients'); if (!on) return <Off title={title} />;
  const run = async (go: () => Promise<void>) => { if (busy) return; setBusy(true); try { await go(); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } };
  const v = l.v, role = store?.role ?? '', may = ['owner', 'manager', 'stock'].includes(role), rows = (v?.items ?? []).filter(x => (!low || x.isLow) && x.name.toLowerCase().includes(q.trim().toLowerCase()));
  const say = (x: PantryItem) => [x.low != null ? $t(K + 'low_at', 'Low at {n}').replace('{n}', amount(x.low, x.unit)) : '', x.countedAt == null ? $t(K + 'never', 'Never counted') : $t(K + 'counted_on', 'Last counted {d}').replace('{d}', dateTime(x.countedAt, { day: 'numeric', month: 'short' })) + (x.countAgain ? '. ' + $t(K + 'again', 'Count it again') : ''), ...x.batches.filter(b => b.over || b.soon).map(b => (b.over ? $t(K + 'is_over', '{n} is past its date, {d}') : $t(K + 'is_soon', '{n} ends on {d}')).replace('{n}', amount(b.qty, x.unit)).replace('{d}', b.ends))].filter(Boolean).join('\n');
  const reload = async () => { await l.load(); if (open) await one.load(); };
  return <View style={{ flex: 1 }}><Frame id={id} page="ShopStorePantry" store={store} title={title} sub={store?.name}><Wait v={v} err={l.err} load={l.load} />{v ? <>
    <Segmented<Tab> value={tab} onChange={x => { setTab(x); setOpen(null); }} options={[{ key: 'list', label: $t(K + 'list', 'On the shelf') }, { key: 'dishes', label: $t(K + 'dishes', 'Dishes') }, { key: 'waste', label: $t(K + 'waste', 'Waste') }]} style={{ marginBottom: S.md }} />
    {tab === 'list' && open ? <One id={id} v={v} one={one.v} err={one.err} load={one.load} may={may} manager={v.mayChoose} busy={busy} run={run} show={show} close={() => setOpen(null)} done={reload} />
      : tab === 'list' ? <>
        <Text style={[T.small, { marginBottom: S.sm }]}>{$t(K + 'note', 'The numbers are as good as your last count. Count again when something looks wrong.')}</Text>
        {v.items.length > 5 ? <Field label={$t(K + 'find', 'Find an ingredient')} value={q} onChangeText={setQ} maxLength={60} /> : null}
        {v.items.some(x => x.isLow) ? <View style={[wrap, { marginBottom: S.sm }]}><Chip label={$t(K + 'only_low', 'Running low')} active={low} onPress={() => setLow(!low)} /></View> : null}
        {!rows.length ? <LoadState empty={v.items.length ? $t(K + 'nothing', 'Nothing found.') : $t(K + 'none', 'No ingredients yet.')} offline={!online()} /> : <Card>{rows.map(x => <Row key={x.id} icon="layers" title={x.name} sub={say(x)} right={<Tag label={amount(x.qty, x.unit)} {...(x.isLow || x.batches.some(b => b.over) ? { color: C.danger } : {})} />} onPress={() => setOpen(x.id)} />)}</Card>}
        {may ? <Add id={id} v={v} busy={busy} run={run} show={show} done={l.load} /> : null}
        {v.mayChoose ? <Choice id={id} v={v} busy={busy} run={run} show={show} done={l.load} /> : null}</>
      : tab === 'dishes' ? <Dishes id={id} items={v.items} linked={v.mode === 'linked'} may={may || role === 'products'} busy={busy} run={run} show={show} /> : <Waste id={id} />}</> : null}</Frame>{toast}</View>;
}

type Do = { busy: boolean; run: (go: () => Promise<void>) => Promise<void>; show: (m: string, k?: any) => void };

function Add({ id, v, busy, run, show, done }: Do & { id: string; v: Pantry; done: () => unknown }) {
  const [on, setOn] = useState(false), [name, setName] = useState(''), [unit, setUnit] = useState(v.units[0]), [qty, setQty] = useState(''), [low, setLow] = useState(''), [price, setPrice] = useState(''); const key = useRef(newKey());
  if (!on) return <Btn style={{ marginTop: S.md }} icon="plus" title={$t(K + 'add', 'Add an ingredient')} onPress={() => setOn(true)} />;
  const save = () => run(async () => { const a = toMilli(qty), b = toMilli(low), p = toPaise(price); if (name.trim().length < 2) return show($t(K + 'name_bad', 'Write its name'), 'err'); if (a === undefined || b === undefined || p === undefined) return show($t(K + 'num_bad', 'Write numbers like 2 or 1.5'), 'err');
    await keep.pantryNew(id, { name: name.trim(), unit, qty: a, low: b, price: p, key: key.current }); key.current = newKey(); setName(''); setQty(''); setLow(''); setPrice(''); setOn(false); show($t(K + 'saved', 'Saved')); done(); });
  return <Card style={{ marginTop: S.md }}><Field label={$t(K + 'name', 'Ingredient')} value={name} onChangeText={setName} maxLength={80} />
    <Text style={T.small}>{$t(K + 'unit', 'Counted in')}</Text><View style={[wrap, { marginVertical: S.sm }]}>{v.units.map(x => <Chip key={x} label={x} active={unit === x} onPress={() => setUnit(x)} />)}</View>
    <Field label={$t(K + 'have', 'How much is there now (optional)')} value={qty} onChangeText={setQty} keyboardType="decimal-pad" maxLength={13} /><Field label={$t(K + 'low', 'Tell me when it is down to (optional)')} value={low} onChangeText={setLow} keyboardType="decimal-pad" maxLength={13} /><Field label={$t(K + 'price', 'Price for one {u}, in rupees (optional)').replace('{u}', unit)} value={price} onChangeText={setPrice} keyboardType="decimal-pad" maxLength={11} />
    <View style={[wrap, { marginTop: S.md }]}><Btn small title={$t(K + 'save', 'Save')} disabled={busy} onPress={save} /><Btn small kind="ghost" title={$t(K + 'leave', 'Cancel')} onPress={() => setOn(false)} /></View></Card>;
}

function Choice({ id, v, busy, run, show, done }: Do & { id: string; v: Pantry; done: () => unknown }) {
  const [linked, setLinked] = useState(v.mode === 'linked'), [end, setEnd] = useState(v.endDays == null ? '' : String(v.endDays)), [count, setCount] = useState(v.countDays == null ? '' : String(v.countDays));
  const save = () => run(async () => { const a = toCount(end), b = toCount(count); if (a === undefined || b === undefined || b === 0 || (a ?? 0) > 365 || (b ?? 0) > 365) return show($t(K + 'days_bad', 'Write days from 1 to 365, or leave it empty'), 'err'); await keep.pantrySet(id, { mode: linked ? 'linked' : 'hand', endDays: a, countDays: b }); show($t(K + 'saved', 'Saved')); done(); });
  return <Section title={$t(K + 'how', 'How it works in your store')}><Card><ToggleRow label={$t(K + 'linked', 'Orders use up the ingredients')} value={linked} onChange={setLinked} /><Text style={T.small}>{$t(K + 'linked_sub', 'A dish turns itself off when an ingredient it needs runs out')}</Text>
    <Field label={$t(K + 'end_days', 'Tell me so many days before a date ends (optional)')} value={end} onChangeText={setEnd} keyboardType="number-pad" maxLength={3} /><Field label={$t(K + 'count_days', 'Ask for a new count after so many days (optional)')} value={count} onChangeText={setCount} keyboardType="number-pad" maxLength={3} />
    <Btn small style={{ marginTop: S.md, alignSelf: 'flex-start' }} title={$t(K + 'save', 'Save')} disabled={busy} onPress={save} /></Card></Section>;
}

function One({ id, v, one, err, load, may, manager, busy, run, show, close, done }: Do & { id: string; v: Pantry; one: PantryOne | null; err: any; load: () => unknown; may: boolean; manager: boolean; close: () => void; done: () => Promise<void> }) {
  const [kind, setKind] = useState<Kind>('counted'), [qty, setQty] = useState(''), [cost, setCost] = useState(''), [ends, setEnds] = useState(''), [why, setWhy] = useState(''), [note, setNote] = useState(''), [low, setLow] = useState<string | null>(null); const key = useRef(newKey());
  const back = <Btn small kind="ghost" style={{ alignSelf: 'flex-start', marginBottom: S.md }} title={$t(K + 'back', 'All ingredients')} onPress={close} />;
  if (!one) return <>{back}<Wait v={one} err={err} load={load} /></>;
  const u = one.unit, WORD: Record<string, string> = { in: $t(K + 'm_in', 'Goods came'), wasted: $t(K + 'm_waste', 'Thrown away'), counted: $t(K + 'm_count', 'Counted'), used: $t(K + 'm_used', 'Used for an order'), back: $t(K + 'm_back', 'Back from an order'), new: $t(K + 'm_new', 'Put on the list') };
  const save = () => run(async () => { const n = toMilli(qty), c = toPaise(cost); if (n == null || (kind !== 'counted' && !n) || c === undefined) return show($t(K + 'num_bad', 'Write numbers like 2 or 1.5'), 'err'); if (kind === 'wasted' && !why) return show($t(K + 'why_bad', 'Choose why it was thrown away'), 'err'); if (kind === 'in' && ends && !goodDay(ends)) return show($t(K + 'day_bad', 'Write the day like 2027-01-14'), 'err');
    await keep.pantryMove(id, one.id, { kind, qty: n, key: key.current, ...(kind === 'in' ? { cost: c, endsOn: ends || null } : {}), ...(kind === 'wasted' ? { why, note: note.trim() } : {}) }); key.current = newKey(); setQty(''); setCost(''); setEnds(''); setWhy(''); setNote(''); show($t(K + 'saved', 'Saved')); await done(); });
  const setMark = () => run(async () => { const n = toMilli(low ?? ''); if (n === undefined) return show($t(K + 'num_bad', 'Write numbers like 2 or 1.5'), 'err'); await keep.pantryPatch(id, one.id, { low: n }); setLow(null); show($t(K + 'saved', 'Saved')); await done(); });
  const drop = () => run(async () => { if (!(await confirm({ title: $t(K + 'drop', 'Take {n} off the list?').replace('{n}', one.name), message: $t(K + 'drop_m', 'What was written about it stays in your records.'), ok: $t(K + 'remove', 'Remove'), destructive: true }))) return; await keep.pantryDrop(id, one.id); close(); await done(); });
  return <>{back}<Card><Text style={T.h3}>{one.name}</Text><Text style={[T.body, { marginTop: 4 }]}>{amount(one.qty, u)}{one.price != null ? ` · ${$t(K + 'per', '{p} for one {u}').replace('{p}', inr(one.price)).replace('{u}', u)}` : ''}</Text>
    {one.batches.map(b => <Text key={b.ends} style={[T.small, b.over || b.soon ? { color: C.danger } : null]}>{(b.over ? $t(K + 'is_over', '{n} is past its date, {d}') : $t(K + 'is_soon', '{n} ends on {d}')).replace('{n}', amount(b.qty, u)).replace('{d}', b.ends)}</Text>)}
    {may ? <View style={[wrap, { marginTop: S.sm }]}><Btn small kind="ghost" title={one.low == null ? $t(K + 'set_low', 'Tell me when it runs low') : $t(K + 'low_at', 'Low at {n}').replace('{n}', amount(one.low, u))} onPress={() => setLow(one.low == null ? '' : String(one.low / 1000))} />{manager ? <Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} disabled={busy} onPress={drop} /> : null}</View> : null}
    {low !== null ? <><Field label={$t(K + 'low', 'Tell me when it is down to (optional)')} value={low} onChangeText={setLow} keyboardType="decimal-pad" maxLength={13} /><Btn small style={{ alignSelf: 'flex-start' }} title={$t(K + 'save', 'Save')} disabled={busy} onPress={setMark} /></> : null}</Card>
    {may ? <Section title={$t(K + 'write', 'Write down')}><Card><Segmented<Kind> value={kind} onChange={setKind} options={[{ key: 'counted', label: $t(K + 'k_count', 'Count') }, { key: 'in', label: $t(K + 'k_in', 'Goods came') }, { key: 'wasted', label: $t(K + 'k_waste', 'Waste') }]} style={{ marginBottom: S.sm }} />
      <Field label={(kind === 'counted' ? $t(K + 'on_shelf', 'On the shelf now, in {u}') : $t(K + 'how_much', 'How much, in {u}')).replace('{u}', u)} value={qty} onChangeText={setQty} keyboardType="decimal-pad" maxLength={13} />
      {kind === 'in' ? <><Field label={$t(K + 'cost', 'What all of it cost, in rupees (optional)')} value={cost} onChangeText={setCost} keyboardType="decimal-pad" maxLength={11} /><Field label={$t(K + 'ends', 'Good until (optional)')} value={ends} onChangeText={setEnds} placeholder={isoDay()} maxLength={10} /></> : null}
      {kind === 'wasted' ? <><Text style={T.small}>{$t(K + 'why', 'Why?')}</Text><View style={[wrap, { marginVertical: S.sm }]}>{v.reasons.map(r => <Chip key={r.id} label={r.name} active={why === r.id} onPress={() => setWhy(r.id)} />)}</View><Field label={$t(K + 'words', 'A few words (optional)')} value={note} onChangeText={setNote} maxLength={100} /></> : null}
      <Btn small style={{ marginTop: S.sm, alignSelf: 'flex-start' }} title={$t(K + 'save', 'Save')} disabled={busy} onPress={save} /></Card></Section> : null}
    {one.dishes.length ? <Section title={$t(K + 'used_in', 'Used in')}><Card>{one.dishes.map(d => <Row key={d.id} icon="shop" title={d.name} sub={amount(d.qty, u)} />)}</Card></Section> : null}
    {one.moves.length ? <Section title={$t(K + 'book', 'What happened')}><Card>{one.moves.map((m, i) => <Row key={`${m.at}${i}`} icon="clock" title={`${WORD[m.kind] ?? m.kind}: ${m.qty > 0 && m.kind !== 'new' ? '+' : ''}${amount(m.qty, u)}`} sub={[dateTime(m.at, { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }), $t(K + 'left', '{n} left').replace('{n}', amount(m.left, u)), m.kind === 'wasted' ? reason(v, m.why) : m.why, m.cost != null ? inr(m.cost) : ''].filter(Boolean).join(' · ')} />)}</Card></Section> : null}</>;
}
const reason = (v: Pantry, why: string) => { const [k, ...more] = why.split(':'); return [v.reasons.find(r => r.id === k)?.name ?? k, more.join(':').trim()].filter(Boolean).join(': '); };

function Dishes({ id, items, linked, may, busy, run, show }: Do & { id: string; items: PantryItem[]; linked: boolean; may: boolean }) {
  const l = useLoad(() => keep.pantryDishes(id), [id]), [d, setD] = useState<PantryDish | null>(null), [parts, setParts] = useState<Record<string, string>>({});
  const start = (x: PantryDish) => { setD(x); setParts(Object.fromEntries(x.parts.map(p => [p.itemId, String(p.qty / 1000)]))); };
  const save = () => run(async () => { if (!d) return; const out: { itemId: string; qty: number }[] = []; for (const [itemId, t] of Object.entries(parts)) { const n = toMilli(t); if (!n) return show($t(K + 'num_bad', 'Write numbers like 2 or 1.5'), 'err'); out.push({ itemId, qty: n }); } await keep.pantryDish(id, d.id, out); setD(null); show($t(K + 'saved', 'Saved')); l.load(); });
  if (!l.v) return <Wait v={l.v} err={l.err} load={l.load} />;
  if (d) return <Card><Text style={T.h3}>{d.name}</Text><Text style={[T.small, { marginBottom: S.sm }]}>{$t(K + 'needs', 'What one portion needs')}</Text><View style={wrap}>{items.map(x => <Chip key={x.id} label={x.name} active={x.id in parts} onPress={() => setParts(p => { const n = { ...p }; if (x.id in n) delete n[x.id]; else n[x.id] = ''; return n; })} />)}</View>
    {items.filter(x => x.id in parts).map(x => <Field key={x.id} label={`${x.name}, ${x.unit}`} value={parts[x.id]} onChangeText={t => setParts(p => ({ ...p, [x.id]: t }))} keyboardType="decimal-pad" maxLength={10} />)}
    <View style={[wrap, { marginTop: S.md }]}><Btn small title={$t(K + 'save', 'Save')} disabled={busy} onPress={save} /><Btn small kind="ghost" title={$t(K + 'leave', 'Cancel')} onPress={() => setD(null)} /></View></Card>;
  return <><Text style={[T.small, { marginBottom: S.sm }]}>{linked ? $t(K + 'dish_note', 'A dish is off while one of its ingredients is not enough. A dish without a list is never turned off.') : $t(K + 'dish_hand', 'You turn dishes on and off yourself. The list only helps you to see what is short.')}</Text>
    {!l.v.items.length ? <LoadState empty={$t(K + 'no_dishes', 'Add products to your store first.')} offline={!online()} /> : <Card>{l.v.items.map(x => <Row key={x.id} icon="shop" title={x.name} sub={x.parts.length ? x.parts.map(p => `${p.name} ${amount(p.qty, p.unit)}${p.short ? ` (${$t(K + 'short', 'not enough')})` : ''}`).join(', ') : $t(K + 'no_parts', 'Nothing written yet')} {...(x.off ? { right: <Tag label={$t(K + 'off', 'Off now')} color={C.danger} /> } : {})} {...(may ? { onPress: () => start(x) } : {})} />)}</Card>}</>;
}

function Waste({ id }: { id: string }) {
  const [days, setDays] = useState(30), l = useLoad(() => keep.pantryWaste(id, days), [id, days]), v: PantryWaste | null = l.v;
  return <><View style={[wrap, { marginBottom: S.sm }]}>{[7, 30, 90].map(n => <Chip key={n} label={$t(K + 'n_days', '{n} days').replace('{n}', String(n))} active={days === n} onPress={() => setDays(n)} />)}</View><Wait v={v} err={l.err} load={l.load} />
    {v && !v.items.length ? <LoadState empty={$t(K + 'no_waste', 'Nothing was thrown away in this time.')} offline={!online()} /> : null}
    {v && v.items.length ? <><Card><Text style={T.h3}>{v.cost == null ? $t(K + 'no_cost', 'No price was written') : inr(v.cost)}</Text>{v.withoutPrice && v.cost != null ? <Text style={T.small}>{$t(K + 'without', 'Without {n} lines that have no price').replace('{n}', String(v.withoutPrice))}</Text> : null}{v.why.map(w => <Row key={w.id} icon="flag" title={w.name} sub={[$t(K + 'times', '{n} times').replace('{n}', String(w.times)), w.cost == null ? '' : inr(w.cost)].filter(Boolean).join(' · ')} />)}</Card>
      <Card style={{ marginTop: S.md }}>{v.items.map(x => <Row key={x.id} icon="layers" title={x.name} sub={[amount(x.qty, x.unit), x.cost == null ? '' : inr(x.cost)].filter(Boolean).join(' · ')} />)}</Card></> : null}</>;
}
