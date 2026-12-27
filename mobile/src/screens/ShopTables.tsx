// Tables, the waiting list and the days of a store's bookings (server: shop_tables.py, shop_wait.py, shop_book_more.py; switches tablePlan, tableWait, bookDays, all OFF).
// ShopStoreTables: who sits where now, and the drawing. ShopStoreWaits: the store's line. ShopStoreBookDays: day and week. ShopWait: a person stands in line.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { C, R, S, T, vfs } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Segmented, useToast } from '../components/UI';
import { FieldRow } from '../components/FieldRow';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { inkOn } from '../lib/contrast';
import { onceKey } from '../lib/shopPrintRules';
import { dayOf, dayShort, timeOf, whenOf } from '../lib/shopBookRules';
import { change, floorsOf, fresh, join, MARKS, without, wrong, type Drawn } from '../lib/shopTableRules';
import { CountStep } from '../shop/ShopLook';
import { Frame, Num, useLoad, useStore, Wait as Loading } from '../shop/storeKit';

const K = 'app.screens.ShopTables.';
const failed = (e: any) => e?.message ?? $t(K + 'failed', 'Not done. Try again.');
const Wrap = ({ children }: { children: React.ReactNode }) => <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.sm }}>{children}</View>;
const Head = ({ children }: { children: string }) => <Text style={[T.h3, { marginTop: S.md, marginBottom: S.sm }]} accessibilityRole="header">{children}</Text>;
const fill = (s: string, v: Record<string, string | number>) => Object.entries(v).reduce((a, [k, x]) => a.replace(`{${k}}`, String(x)), s);
export const markWord = (m: string) => (({ family: $t(K + 'm_family', 'Family'), couple: $t(K + 'm_couple', 'For two'), group: $t(K + 'm_group', 'Big group'), private: $t(K + 'm_private', 'Private'), access: $t(K + 'm_access', 'Easy to reach with a wheelchair'), outdoor: $t(K + 'm_outdoor', 'Outdoors') }) as Record<string, string>)[m] ?? m;
const nowWord = (s: string) => (({ free: $t(K + 'n_free', 'Free'), kept: $t(K + 'n_kept', 'Booked'), seated: $t(K + 'n_seated', 'People sit here'), blocked: $t(K + 'n_blocked', 'Blocked'), repair: $t(K + 'n_repair', 'In repair') }) as Record<string, string>)[s] ?? s;
const peopleWord = (n: number) => (n === 1 ? $t(K + 'one_person', '1 person') : fill($t(K + 'n_people', '{n} people'), { n }));
const floorWord = (f: string) => f || $t(K + 'floor_none', 'Main floor');
const digits = (s: string) => s.replace(/\D/g, '');
function useRun(show: (m: string, k?: any) => void) { const [busy, setBusy] = useState(false); const run = async (f: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await f(); } catch (e) { show(failed(e), 'err'); } setBusy(false); }; return { busy, run }; }
/** Asks again every half minute while the page is open. */
function useAgain(load: () => void, nav: any) { useEffect(() => { const t = setInterval(() => { if (nav?.isFocused?.() !== false) load(); }, 30_000); return () => clearInterval(t); }, [load, nav]); }
export function Count({ n, lo = 1, hi, onN }: { n: number; lo?: number; hi: number; onN: (n: number) => void }) {
  return <CountStep value={n} least={lo} most={hi} less={$t(K + 'less', 'One less')} more={$t(K + 'more', 'One more')} onChange={onN}><View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, marginBottom: S.sm }}><Btn small kind="ghost" title={$t(K + 'less', 'One less')} disabled={n <= lo} onPress={() => onN(n - 1)} /><Text style={T.h3} accessibilityLiveRegion="polite">{n}</Text><Btn small kind="ghost" title={$t(K + 'more', 'One more')} disabled={n >= hi} onPress={() => onN(n + 1)} /></View></CountStep>;
}

type Who = { take: string; booking: string | null; name: string | null; walkIn: boolean; wait: string | null; people: number; from: number; until: number; state: string; with: string[] };
type Seat = Drawn & { id: string; state: string; until: number | null; why: string; now: string; who: Who | null; next: Who | null };
type Seating = { on: boolean; tables: Seat[]; free: number; seated: number; noTable: { id: string; at: number; people: number; what: string }[] };
type Drawing = { tables: (Drawn & { id: string })[]; mark: string; canEdit: boolean; noTable?: number };
const whoWord = (w: Who) => [w.name ?? (w.wait ? $t(K + 'from_line', 'From the waiting list') : w.walkIn ? $t(K + 'walked_in', 'Walked in') : $t(K + 'guest', 'Guest')), peopleWord(w.people), fill($t(K + 'until', 'until {t}'), { t: timeOf(w.until) }), w.with.length ? fill($t(K + 'with', 'together with {t}'), { t: w.with.join(', ') }) : ''].filter(Boolean).join(', ');

/** One floor from above. Every table is a button with its words, and the same tables stand in a list below: nothing is told by the picture alone. */
const FREE = '#C8F04A', DARK = '#14101C', FRAME = '#FFB21E';
/** What the colours mean, new look only. Every table says it in words too. */
export function RoomKey({ mine }: { mine?: boolean }) {
  if (!useSwitch('loopLook')) return null;
  const dot = (color: string, w: string, edge?: string) => <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}><View style={{ width: 16, height: 16, borderRadius: 8, backgroundColor: color, borderWidth: edge ? 3 : 0, borderColor: edge }} /><Text style={T.small}>{w}</Text></View>;
  return <Wrap>{dot(FREE, $t(K + 'n_free', 'Free'))}{dot(C.violet, mine ? $t(K + 'yours', 'Yours') : $t(K + 'picked', 'Chosen'), FRAME)}</Wrap>;
}
export function Plan({ tables, picked, word, tone, onPick, onPlace }: { tables: Drawn[]; picked: number | null; word: (i: number) => string; tone?: (i: number) => 'free' | 'busy'; onPick: (i: number) => void; onPlace?: (x: number, y: number) => void }) {
  const [w, setW] = useState(0); const loop = useSwitch('loopLook');
  const look = (t: Drawn, i: number) => { const on = i === picked, free = tone?.(i) === 'free'; return { ink: on ? inkOn(C.violet) : free ? DARK : C.ink, box: { borderRadius: t.seats <= 2 ? 999 : 18, borderWidth: on ? 4 : 1, borderColor: on ? FRAME : C.line, backgroundColor: on ? C.violet : free ? FREE : C.violetSoft } }; };
  return <Pressable accessible={false} onLayout={e => setW(e.nativeEvent.layout.width)} onPress={e => { if (onPlace && w) onPlace((e.nativeEvent.locationX / w) * 100, (e.nativeEvent.locationY / w) * 100); }} style={{ width: '100%', maxWidth: 560, aspectRatio: 1, borderRadius: loop ? 32 : R.lg, borderWidth: 1, borderColor: C.line, backgroundColor: C.surface, marginBottom: S.md, overflow: 'hidden' }}>
    {tables.map((t, i) => { const n = loop ? look(t, i) : null; return <Pressable key={i} accessibilityRole="button" accessibilityLabel={`${fill($t(K + 'table_n', 'Table {n}'), { n: t.no })}, ${word(i)}`} accessibilityState={{ selected: i === picked }} onPress={() => onPick(i)}
      style={[{ position: 'absolute', left: `${t.x}%`, top: `${t.y}%`, width: `${t.w}%`, height: `${t.h}%`, borderRadius: R.md, borderWidth: i === picked ? 3 : 1, borderColor: i === picked ? C.violet : C.line, backgroundColor: C.violetSoft, alignItems: 'center', justifyContent: 'center' }, n?.box]}>
      <Text style={[T.small, { fontWeight: '700' }, n && { color: n.ink }]} numberOfLines={1} adjustsFontSizeToFit>{t.no}</Text><Text style={[T.small, n && { color: n.ink }]} numberOfLines={1} adjustsFontSizeToFit>{word(i)}</Text></Pressable>; })}
  </Pressable>;
}
function Floors({ all, floor, onFloor }: { all: string[]; floor: string; onFloor: (f: string) => void }) { return all.length > 1 ? <Wrap>{all.map(f => <Chip key={f} label={floorWord(f)} active={f === floor} onPress={() => onFloor(f)} />)}</Wrap> : null; }

/** Who sits where now. */
function Now({ sid, nav }: { sid: string; nav: any }) {
  const url = `/shop/stores/${encodeURIComponent(sid)}`; const { toast, show } = useToast(); const { busy, run } = useRun(show); const l = useLoad(() => call<Seating>('GET', `${url}/seating`), [url]); useAgain(l.load, nav); const d = l.v;
  const [floor, setFloor] = useState<string | null>(null); const [id, setId] = useState<string | null>(null); const [people, setPeople] = useState(2); const [how, setHow] = useState<'' | 'block' | 'move' | 'sit'>(''); const [state, setState] = useState<'blocked' | 'repair'>('blocked'); const [hours, setHours] = useState(''); const [why, setWhy] = useState(''); const [to, setTo] = useState<string[]>([]); const [mover, setMover] = useState<string | null>(null); const key = useRef(onceKey());
  if (!d) return <Loading v={d} err={l.err} load={l.load} />;
  const floors = floorsOf(d.tables), f = floor !== null && floors.includes(floor) ? floor : floors[0] ?? ''; const here = d.tables.filter(t => t.floor === f); const t = d.tables.find(x => x.id === id) ?? null; const shut = () => { setHow(''); setTo([]); setMover(null); setWhy(''); setHours(''); };
  const seats = async (path: string, body: object) => { l.set(await call<Seating>('POST', `${url}/seating${path}`, body)); shut(); setId(null); };
  const put = (st: string) => run(async () => { const r = await call<{ stuck: { booking: string; at: number; people: number }[] }>('POST', `${url}/tables/${id}/state`, { state: st, until: st !== 'open' && hours ? Date.now() + +hours * 3_600_000 : null, why }); shut(); l.load(); if (r.stuck.length) show(fill($t(K + 'stuck', '{n} bookings need another table'), { n: r.stuck.length }), 'err'); });
  const free = (but?: string) => d.tables.filter(x => x.now === 'free' && x.id !== but);
  const Pick = ({ but }: { but?: string }) => free(but).length ? <Wrap>{free(but).map(x => <Chip key={x.id} label={fill($t(K + 'table_seats', 'Table {n}, {s} seats'), { n: x.no, s: x.seats })} active={to.includes(x.id)} onPress={() => setTo(to.includes(x.id) ? to.filter(y => y !== x.id) : [...to, x.id].slice(-4))} />)}</Wrap> : <Text style={T.small}>{$t(K + 'none_free', 'No other table is free now.')}</Text>;
  const back = <Btn small kind="ghost" title={$t(K + 'back', 'Back')} onPress={shut} />;
  return <><Wrap><Num big={String(d.free)} small={$t(K + 'c_free', 'free')} /><Num big={String(d.seated)} small={$t(K + 'c_seated', 'with people')} /></Wrap>
    {!d.tables.length ? <Text style={T.body}>{$t(K + 'no_tables', 'You have no tables yet. Open Drawing and add them.')}</Text> : <>
      <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{$t(K + 'walk_in', 'People at the door')}</Text><Count n={people} hi={100} onN={setPeople} /><Btn small title={$t(K + 'best', 'Give them the best free table')} disabled={busy} style={{ alignSelf: 'flex-start' }} onPress={() => run(async () => { await seats('/sit', { key: key.current, people }); key.current = onceKey(); })} /></Card>
      <Floors all={floors} floor={f} onFloor={setFloor} /><Plan tables={here} picked={here.findIndex(x => x.id === id)} word={i => nowWord(here[i].now)} tone={i => (here[i].now === 'free' ? 'free' : 'busy')} onPick={i => { shut(); setId(here[i].id); }} /><RoomKey />
      {t ? <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{fill($t(K + 'table_n', 'Table {n}'), { n: t.no })}</Text><Text style={T.body}>{[nowWord(t.now), peopleWord(t.seats), t.area, ...t.marks.map(markWord)].filter(Boolean).join(', ')}</Text>
        {t.who ? <Text style={T.body}>{whoWord(t.who)}</Text> : null}{t.next ? <Text style={T.small}>{fill($t(K + 'next', 'Next: {t}, {p}'), { t: whenOf(t.next.from), p: peopleWord(t.next.people) })}</Text> : null}{t.why || t.until ? <Text style={T.small}>{[t.why, t.until ? fill($t(K + 'until', 'until {t}'), { t: whenOf(t.until) }) : ''].filter(Boolean).join(', ')}</Text> : null}
        {how === 'block' ? <><Wrap><Chip label={$t(K + 'n_blocked', 'Blocked')} active={state === 'blocked'} onPress={() => setState('blocked')} /><Chip label={$t(K + 'n_repair', 'In repair')} active={state === 'repair'} onPress={() => setState('repair')} /></Wrap><Field label={$t(K + 'hours', 'For how many hours? (empty: until you open it)')} value={hours} keyboardType="number-pad" maxLength={4} onChangeText={v => setHours(digits(v))} /><Field label={$t(K + 'why', 'Why? (only your people see it)')} value={why} maxLength={200} onChangeText={setWhy} /><Wrap><Btn small title={$t(K + 'close_it', 'Close this table')} disabled={busy || (!!hours && !(+hours >= 1 && +hours <= 8760))} onPress={() => put(state)} />{back}</Wrap></>
          : how === 'move' ? <><Pick but={t.id} /><Wrap><Btn small title={$t(K + 'move_ok', 'Move them')} disabled={busy || !to.length} onPress={() => run(() => seats('/move', { take: t.who!.take, tables: to }))} />{back}</Wrap></>
          : <Wrap>{t.now === 'free' ? <Btn small title={fill($t(K + 'sit_here', 'Seat {p} here'), { p: peopleWord(people) })} disabled={busy || people > t.seats} onPress={() => run(async () => { await seats('/sit', { key: key.current, people, tables: [t.id] }); key.current = onceKey(); })} /> : null}
            {t.now === 'seated' && t.who ? <Btn small title={$t(K + 'left', 'They left')} disabled={busy} onPress={() => run(() => seats(`/${t.who!.take}/left`, {}))} /> : null}{t.who ? <Btn small kind="ghost" title={$t(K + 'move', 'Move to another table')} onPress={() => setHow('move')} /> : null}{t.who?.booking ? <Btn small kind="ghost" title={$t(K + 'booking', 'Open the booking')} onPress={() => nav.navigate('ShopBookings', { storeId: sid, id: t.who!.booking })} /> : null}
            {t.state === 'open' ? <Btn small kind="ghost" title={$t(K + 'block', 'Block or repair')} onPress={() => setHow('block')} /> : <Btn small title={$t(K + 'open_again', 'Open it again')} disabled={busy} onPress={() => put('open')} />}</Wrap>}</Card> : null}
      {d.noTable.length ? <><Head>{$t(K + 'without', 'Bookings today without a table')}</Head>{d.noTable.map(b => <Card key={b.id} style={{ marginBottom: S.sm }}><Row title={`${timeOf(b.at)}, ${peopleWord(b.people)}`} sub={b.what} />{mover === b.id ? <><Pick /><Wrap><Btn small title={$t(K + 'give', 'Give this table')} disabled={busy || !to.length} onPress={() => run(() => seats('/move', { booking: b.id, tables: to }))} />{back}</Wrap></> : <Btn small kind="ghost" title={$t(K + 'choose', 'Choose a table')} style={{ alignSelf: 'flex-start' }} onPress={() => { shut(); setMover(b.id); }} />}</Card>)}</> : null}
      <Head>{$t(K + 'list', 'All tables')}</Head><Card>{here.map(x => <Row key={x.id} title={fill($t(K + 'table_seats', 'Table {n}, {s} seats'), { n: x.no, s: x.seats })} sub={x.who ? `${nowWord(x.now)}, ${whoWord(x.who)}` : nowWord(x.now)} onPress={() => { shut(); setId(x.id); }} />)}</Card></>}
    {toast}</>;
}

/** The drawing: tap a table to change it, tap an empty place to put the chosen table there. */
function Draw({ sid }: { sid: string }) {
  const url = `/shop/stores/${encodeURIComponent(sid)}/tables`; const { toast, show } = useToast(); const { busy, run } = useRun(show); const l = useLoad(() => call<Drawing>('GET', url), [url]); const [ts, setTs] = useState<Drawn[] | null>(null); const [mark, setMark] = useState(''); const [at, setAt] = useState<number | null>(null); const [floor, setFloor] = useState(''); const [more, setMore] = useState('');
  const take = useCallback((d: Drawing) => { setTs(d.tables.map(({ id, no, floor: f, area, seats, least, marks, joins, x, y, w, h }) => ({ id, no, floor: f, area, seats, least, marks, joins, x, y, w, h }))); setMark(d.mark); setAt(null); setFloor(o => (floorsOf(d.tables).includes(o) ? o : floorsOf(d.tables)[0] ?? '')); }, []);
  const had = useRef(false); useEffect(() => { if (l.v && !had.current) { had.current = true; take(l.v); } }, [l.v, take]);      // a second answer never overwrites what is being drawn
  if (!ts || !l.v) return <Loading v={l.v} err={l.err} load={l.load} />;
  const idx = ts.map((t, i) => i).filter(i => ts[i].floor === floor); const here = idx.map(i => ts[i]); const t = at === null ? null : ts[at]; const may = l.v.canEdit; const put = (v: Partial<Drawn>) => setTs(change(ts, at!, v)); const bad = wrong(ts); const floors = [...new Set([...floorsOf(ts), floor])].sort();
  const save = () => run(async () => { const r = await call<Drawing>('PUT', url, { was: mark, tables: ts.map(x => ({ ...x, no: x.no.trim(), joins: x.joins.map(j => j.trim()) })) }); take(r); show(r.noTable ? fill($t(K + 'saved_n', 'Saved. {n} bookings have no table yet'), { n: r.noTable }) : $t(K + 'saved', 'Saved')); });
  const step = (name: string, v: Partial<Drawn>) => <Btn small kind="ghost" title={name} onPress={() => put(v)} />;
  return <><Floors all={floors} floor={floor} onFloor={f => { setFloor(f); setAt(null); }} />
    {may ? <FieldRow style={{ gap: S.sm }}><Field label={$t(K + 'new_floor', 'Another floor or hall')} value={more} maxLength={40} onChangeText={setMore} /><Btn small kind="ghost" title={$t(K + 'add_floor', 'Open')} disabled={!more.trim()} onPress={() => { setFloor(more.trim()); setMore(''); setAt(null); }} /></FieldRow> : null}
    {may ? <Text style={[T.small, { marginBottom: S.sm }]}>{$t(K + 'how', 'Tap a table to change it. Then tap an empty place to put it there.')}</Text> : null}
    <Plan tables={here} picked={at === null ? null : idx.indexOf(at)} word={i => peopleWord(here[i].seats)} onPick={i => setAt(idx[i])} onPlace={may && t ? (x, y) => put({ x: x - t.w / 2, y: y - t.h / 2 }) : undefined} />
    {may && ts.length < 300 ? <Btn small icon="plus" kind="ghost" title={$t(K + 'add', 'Add a table')} style={{ alignSelf: 'flex-start', marginBottom: S.md }} onPress={() => { setTs([...ts, fresh(ts, floor)]); setAt(ts.length); }} /> : null}
    {may && t ? <Card style={{ marginBottom: S.md }}><Field label={$t(K + 'no', 'Table number')} value={t.no} maxLength={8} onChangeText={no => put({ no })} />
      <Text style={T.small}>{$t(K + 'seats', 'Seats')}</Text><Count n={t.seats} hi={100} onN={seats => put({ seats, least: Math.min(t.least, seats) })} /><Text style={T.small}>{$t(K + 'least', 'Fewest people at this table')}</Text><Count n={t.least} hi={t.seats} onN={least => put({ least })} />
      <Field label={$t(K + 'area', 'Area, like Window or Garden (optional)')} value={t.area} maxLength={40} onChangeText={area => put({ area })} />
      <Text style={T.small}>{$t(K + 'good_for', 'Good for')}</Text><Wrap>{MARKS.map(m => <Chip key={m} label={markWord(m)} active={t.marks.includes(m)} onPress={() => put({ marks: t.marks.includes(m) ? t.marks.filter(x => x !== m) : [...t.marks, m] })} />)}</Wrap>
      {here.length > 1 ? <><Text style={T.small}>{$t(K + 'joins', 'Can be put together with')}</Text><Wrap>{here.filter(x => x !== t && x.no).map(x => <Chip key={x.no} label={x.no} active={t.joins.includes(x.no)} onPress={() => setTs(join(ts, at!, x.no))} />)}</Wrap></> : null}
      {floors.length > 1 ? <><Text style={T.small}>{$t(K + 'on_floor', 'It stands on')}</Text><Wrap>{floors.map(f => <Chip key={f} label={floorWord(f)} active={f === t.floor} onPress={() => { put({ floor: f }); setFloor(f); }} />)}</Wrap></> : null}
      <Wrap>{step($t(K + 'l', 'Left'), { x: t.x - 4 })}{step($t(K + 'r', 'Right'), { x: t.x + 4 })}{step($t(K + 'u', 'Up'), { y: t.y - 4 })}{step($t(K + 'd', 'Down'), { y: t.y + 4 })}{step($t(K + 'wider', 'Wider'), { w: t.w + 4 })}{step($t(K + 'narrower', 'Narrower'), { w: t.w - 4 })}{step($t(K + 'longer', 'Longer'), { h: t.h + 4 })}{step($t(K + 'shorter', 'Shorter'), { h: t.h - 4 })}</Wrap>
      <Btn small kind="danger" title={$t(K + 'gone', 'Take this table away')} style={{ alignSelf: 'flex-start' }} onPress={() => { setTs(without(ts, at!)); setAt(null); }} /></Card> : null}
    {may ? <><Btn title={$t(K + 'save', 'Save the drawing')} disabled={busy || bad !== null} onPress={save} />{bad !== null ? <Text style={T.small}>{fill($t(K + 'bad', 'Look at table {n}: its number is empty or there twice, or its seats are not right.'), { n: bad })}</Text> : null}
      <Btn small kind="ghost" title={$t(K + 'again', 'Start again from the saved one')} disabled={busy} style={{ alignSelf: 'flex-start', marginTop: S.sm }} onPress={() => run(async () => take(await call<Drawing>('GET', url)))} /></> : <Text style={T.small}>{$t(K + 'only_boss', 'Only the owner or a manager can change the drawing.')}</Text>}{toast}</>;
}

export function ShopStoreTables({ navigation, route }: any) {
  const id = String(route?.params?.id ?? ''); const { store } = useStore(id); const [tab, setTab] = useState<'now' | 'draw'>('now');
  return <Frame id={id} page="ShopStoreTables" store={store} title={$t(K + 'title', 'Tables')} sub={store?.name}><Segmented value={tab} onChange={setTab} style={{ marginBottom: S.md }} options={[{ key: 'now', label: $t(K + 'tab_now', 'Now') }, { key: 'draw', label: $t(K + 'tab_draw', 'Drawing') }]} />{tab === 'now' ? <Now sid={id} nav={navigation} /> : <Draw sid={id} />}</Frame>;
}

// ---------------------------------------------------------------- the waiting list
type Place = { id: string; store: { id: string; name: string }; people: number; marks: string[]; state: string; at: number; coming: boolean; until: number | null; why: string; table: string | null; place: number | null; about: number | null; name?: string | null; note?: string };
const aboutWord = (n: number | null) => (n === null ? $t(K + 'about_none', 'We can’t say how long yet.') : n === 0 ? $t(K + 'about_0', 'A table should be free now.') : fill($t(K + 'about', 'About {n} minutes.'), { n }));
const placeWord = (p: Place) => (p.state === 'waiting' ? fill($t(K + 'place', 'Number {n} in line.'), { n: p.place ?? 1 }) : p.state === 'offered' ? (p.coming ? fill($t(K + 'coming', 'Coming. The table is kept until {t}.'), { t: timeOf(p.until ?? 0) }) : fill($t(K + 'offered', 'A table is free. It is kept until {t}.'), { t: timeOf(p.until ?? 0) })) : p.state === 'seated' ? $t(K + 'sat', 'You got your table.') : p.state === 'left' ? $t(K + 'you_left', 'You left the line.') : p.why || $t(K + 'over', 'This is over.'));

export function ShopStoreWaits({ navigation, route }: any) {
  const id = String(route?.params?.id ?? ''); const url = `/shop/stores/${encodeURIComponent(id)}/wait`; const { store } = useStore(id); const { toast, show } = useToast(); const { busy, run } = useRun(show); const l = useLoad(id ? () => call<{ open: boolean; items: Place[] }>('GET', `${url}/list`) : null, [url]); useAgain(l.load, navigation); const [name, setName] = useState(''); const [people, setPeople] = useState(2); const key = useRef(onceKey().slice(0, 30));
  const go = (p: Place, step: string) => run(async () => l.set(await call('POST', `${url}/${p.id}/${step}`, {})));
  return <View style={{ flex: 1 }}><Frame id={id} page="ShopStoreWaits" store={store} title={$t(K + 'line', 'Waiting list')} sub={store?.name}><Loading v={l.v} err={l.err} load={l.load} />
    {l.v ? <><Card style={{ marginBottom: S.md }}><Text style={T.h3}>{$t(K + 'add_door', 'Add people at the door')}</Text><Field label={$t(K + 'name', 'Name to call')} value={name} maxLength={60} onChangeText={setName} /><Count n={people} hi={100} onN={setPeople} /><Btn small title={$t(K + 'add_line', 'Put them in line')} disabled={busy || !name.trim() || !l.v.open} style={{ alignSelf: 'flex-start' }} onPress={() => run(async () => { l.set(await call('POST', `${url}/add`, { key: key.current, name: name.trim(), people })); key.current = onceKey().slice(0, 30); setName(''); })} />{!l.v.open ? <Text style={T.small}>{$t(K + 'shut', 'The store is closed now.')}</Text> : null}</Card>
      {!l.v.items.length ? <Text style={T.small}>{$t(K + 'line_empty', 'Nobody is waiting.')}</Text> : null}
      {l.v.items.map(p => <Card key={p.id} style={{ marginBottom: S.sm }}><Row title={`${p.name ?? $t(K + 'guest', 'Guest')}, ${peopleWord(p.people)}`} sub={[placeWord(p), p.state === 'waiting' ? aboutWord(p.about) : '', p.table ? fill($t(K + 'table_n', 'Table {n}'), { n: p.table }) : '', ...p.marks.map(markWord), p.note].filter(Boolean).join(' ')} />
        <Wrap>{p.state === 'offered' ? <Btn small title={$t(K + 'seat', 'They sit now')} disabled={busy} onPress={() => go(p, 'seat')} /> : <Btn small title={$t(K + 'offer', 'Offer a free table')} disabled={busy} onPress={() => go(p, 'offer')} />}<Btn small kind="ghost" title={$t(K + 'off_list', 'Take off the list')} disabled={busy} onPress={() => go(p, 'no')} /></Wrap></Card>)}</> : null}</Frame>{toast}</View>;
}

/** The place in line, large, on light blue. The words beside it say the same, so it is not read twice. */
function LineTile({ n }: { n: number | null }) {
  if (!useSwitch('loopLook') || !n) return null;
  return <View accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={{ alignSelf: 'flex-start', minWidth: 78, minHeight: 78, borderRadius: 22, paddingHorizontal: S.md, marginBottom: S.sm, backgroundColor: '#8FD3FF', alignItems: 'center', justifyContent: 'center' }}><Text style={{ color: DARK, fontSize: vfs(34), fontWeight: '800' }}>{n}</Text></View>;
}
type Look = { store: { id: string; name: string }; open: boolean; full: boolean; ahead: number; about: number | null; answerMin: number; most: number; marks: string[]; mine: Place | null };
/** A person: my places in line, and with storeId the line of that store. The answer to an offered table is given here. */
export function ShopWait({ navigation, route }: any) {
  const sid: string | undefined = route?.params?.storeId; const on = useSwitch('tableWait'); const { toast, show } = useToast(); const { busy, run } = useRun(show); const [people, setPeople] = useState(2); const [marks, setMarks] = useState<string[]>([]); const [note, setNote] = useState(''); const key = useRef(onceKey().slice(0, 30));
  const mine = useLoad(() => call<{ items: Place[] }>('GET', '/shop/waits'), []); const look = useLoad(sid && on ? () => call<Look>('GET', `/shop/stores/${encodeURIComponent(sid)}/wait/look?people=${people}`) : null, [sid, on, people]); const { load } = mine, again = look.load; const both = useCallback(() => { load(); again(); }, [load, again]); useAgain(both, navigation);
  const go = (p: Place, step: string) => run(async () => { try { await call('POST', `/shop/waits/${p.id}/${step}`, {}); } finally { both(); } }); const v = look.v;
  return <View style={{ flex: 1 }}><Screen onRefresh={async () => both()}><Header title={$t(K + 'line', 'Waiting list')} sub={v?.store.name} />
    {!mine.v ? <LoadState loading={!mine.err} err={mine.err ?? undefined} onRetry={mine.load} /> : mine.v.items.map(p => <Card key={p.id} style={{ marginBottom: S.md }}><LineTile n={p.state === 'waiting' ? p.place : null} /><Row title={p.store.name} sub={peopleWord(p.people)} /><Text style={[T.body, { fontWeight: '700' }]} accessibilityLiveRegion="polite">{placeWord(p)}</Text>{p.state === 'waiting' ? <Text style={T.body}>{aboutWord(p.about)}</Text> : null}{p.table ? <Text style={T.body}>{fill($t(K + 'table_n', 'Table {n}'), { n: p.table })}</Text> : null}
      {p.state === 'offered' && !p.coming ? <><View style={{ height: S.sm }} /><Wrap><Btn small title={$t(K + 'yes', 'Yes, we come')} disabled={busy} onPress={() => go(p, 'yes')} /><Btn small kind="ghost" title={$t(K + 'no_thanks', 'No, thank you')} disabled={busy} onPress={() => go(p, 'no')} /></Wrap></> : p.state === 'waiting' || p.state === 'offered' ? <Btn small kind="ghost" title={$t(K + 'leave', 'Leave the line')} disabled={busy} style={{ alignSelf: 'flex-start' }} onPress={() => go(p, 'leave')} /> : null}</Card>)}
    {mine.v && !mine.v.items.length && !sid ? <Text style={T.small}>{$t(K + 'not_waiting', 'You are not waiting for a table. Open a restaurant’s page to stand in line.')}</Text> : null}
    {sid && on ? <><Loading v={v} err={look.err} load={look.load} />{v && !v.mine ? <Card><LineTile n={v.ahead + 1} /><Text style={T.body}>{v.ahead === 0 ? $t(K + 'ahead_0', 'Nobody is in front of you.') : v.ahead === 1 ? $t(K + 'ahead_1', '1 party is in front of you.') : fill($t(K + 'ahead_n', '{n} parties are in front of you.'), { n: v.ahead })} {aboutWord(v.about)}</Text>
      <Head>{$t(K + 'how_many', 'How many people?')}</Head><Count n={people} hi={100} onN={setPeople} />{v.marks.length ? <Wrap>{v.marks.map(m => <Chip key={m} label={markWord(m)} active={marks.includes(m)} onPress={() => setMarks(marks.includes(m) ? marks.filter(x => x !== m) : [...marks, m])} />)}</Wrap> : null}
      <Field label={$t(K + 'note', 'A note for the store (optional)')} value={note} maxLength={200} onChangeText={setNote} /><Text style={[T.small, { marginBottom: S.sm }]}>{fill($t(K + 'rule', 'When a table is free we tell you. Say yes within {n} minutes, or it goes to the next in line.'), { n: v.answerMin })}</Text>
      <Btn title={!v.open ? $t(K + 'shut', 'The store is closed now.') : v.full ? $t(K + 'line_full', 'The line is full now') : $t(K + 'stand', 'Stand in line')} disabled={busy || !v.open || v.full} onPress={() => run(async () => { await call('POST', `/shop/stores/${encodeURIComponent(sid)}/wait`, { key: key.current, people, marks, note: note.trim() }); key.current = onceKey().slice(0, 30); both(); })} /></Card> : null}</> : null}
  </Screen>{toast}</View>;
}

// ---------------------------------------------------------------- day and week
type DayRow = { day: string; open: { from: number; until: number }[]; notice: string; names: string[]; bookings: number; people: number; missed: number; items: { id: string; at: number; with: string | null; what: string; people: number; state: string; table?: { no: string } }[] };
const stateWord = (s: string) => (({ asked: $t(K + 's_asked', 'Waits for your yes'), pay: $t(K + 's_pay', 'Waits for the fee'), yes: $t(K + 's_yes', 'Booked'), no: $t(K + 's_no', 'Refused'), came: $t(K + 's_came', 'Came'), missed: $t(K + 's_missed', 'Didn’t come'), cancelled: $t(K + 's_off', 'Called off') }) as Record<string, string>)[s] ?? s;
export function ShopStoreBookDays({ navigation, route }: any) {
  const id = String(route?.params?.id ?? ''); const { store } = useStore(id); const [span, setSpan] = useState<'1' | '7'>('1'); const [from, setFrom] = useState(dayOf(Date.now())); const l = useLoad(id ? () => call<{ days: DayRow[] }>('GET', `/shop/stores/${encodeURIComponent(id)}/booking/days?from=${from}&days=${span}`) : null, [id, from, span]);
  const move = (n: number) => setFrom(dayOf(Date.parse(`${from}T06:30:00Z`) + n * +span * 86_400_000));
  return <Frame id={id} page="ShopStoreBookDays" store={store} title={$t(K + 'days', 'Booking days')} sub={store?.name}><Segmented value={span} onChange={setSpan} style={{ marginBottom: S.md }} options={[{ key: '1', label: $t(K + 'day', 'Day') }, { key: '7', label: $t(K + 'week', 'Week') }]} />
    <Wrap><Btn small kind="ghost" title={$t(K + 'before', 'Before')} onPress={() => move(-1)} /><Btn small kind="ghost" title={$t(K + 'today', 'Today')} onPress={() => setFrom(dayOf(Date.now()))} /><Btn small kind="ghost" title={$t(K + 'after', 'After')} onPress={() => move(1)} /></Wrap><Loading v={l.v} err={l.err} load={l.load} />
    {l.v?.days.map(d => <View key={d.day}><Head>{dayShort(d.day)}</Head><Text style={T.small}>{[d.open.length ? d.open.map(o => `${timeOf(o.from)} – ${timeOf(o.until)}`).join(', ') : $t(K + 'closed', 'Closed'), d.bookings === 1 ? $t(K + 'one_booking', '1 booking') : fill($t(K + 'n_bookings', '{n} bookings'), { n: d.bookings }), peopleWord(d.people), ...d.names, d.notice].filter(Boolean).join(', ')}</Text>
      {d.items.length ? <Card style={{ marginTop: S.sm }}>{d.items.map(b => <Row key={b.id} title={`${timeOf(b.at)}, ${b.with ?? $t(K + 'guest', 'Guest')}`} sub={[peopleWord(b.people), b.what, b.table ? fill($t(K + 'table_n', 'Table {n}'), { n: b.table.no }) : '', stateWord(b.state)].filter(Boolean).join(', ')} onPress={() => navigation.navigate('ShopBookings', { storeId: id, id: b.id })} />)}</Card> : null}</View>)}</Frame>;
}
