// vl8's preview parts (owner yes 21 Dec). Every part is OFF behind its own switch; server: backend/app/more_parts.py. No money moves in any of them.
// StoreMore (buyer, store page) · StoreOwnerMore (store dashboard) · ShopMeMore (My wishes) · LiftMeMore (Go) · LiftOrderMore (a lift) · LiftQueue (driver trips)
// HelperMore (a helper's page) · HelperOwnMore (the helper's own page) · BookingMore (one visit)
import { plainState } from '../lib/plainState';
import { DayField } from '../components/DayField';
import React, { useCallback, useEffect, useState } from 'react';
import { Image, Share, Text, View } from 'react-native';
import { Btn, Card, Chip, Field, LoadError, Row, Section } from '../components/UI';
import { call } from '../lib/api';
import { rupeeText } from '../lib/applyFee';
import { t as $t, useSwitch } from '../lib/config';
import { clockTime, dateTime } from '../lib/locale';
import { pickMedia, uploadPicked } from '../lib/media';
import { mediaUri } from '../lib/mediaUri';
import { parseWhen, showIsoDate } from '../lib/whenField';
import { S, T } from '../theme/tokens';
import { shop } from './api';
import { failed, wrap } from './storeKit';
import { KhataRemind } from './BizMoney';

const K = 'app.more.'; const enc = encodeURIComponent; const gap = { marginTop: S.sm };
type Show = (m: string, k?: any) => void;
const today = () => new Date(Date.now() + 19_800_000).toISOString().slice(0, 10);
const Raji = ({ t }: { t?: string | null }) => (t ? <Text style={[T.small, gap]}>{`RAJI: ${t}`}</Text> : null);

/** GET url while `on`; null url or off = nothing asked. */
function useGet<X>(on: boolean, url: string | null) {
  const [v, setV] = useState<X | null>(null), [no, setNo] = useState<string | null>(null);
  const load = useCallback(() => { setNo(null); if (on && url) call<X>('GET', url).then(setV).catch(e => { setV(null); if (e?.status !== 404) setNo(failed(e)); }); }, [on, url]);
  useEffect(load, [load]); return { v, no, load, set: setV };
}
function useRun(show: Show) {
  const [busy, setBusy] = useState(false);
  return { busy, run: async (f: () => Promise<unknown>, said?: string) => { if (busy) return; setBusy(true); try { await f(); if (said) show(said); } catch (e) { show(failed(e), 'err'); } finally { setBusy(false); } } };
}
const Head = ({ t }: { t: string }) => <Text style={T.h3}>{t}</Text>;
/** One plain line when a list has nothing yet, so no card stands empty. */
const Nothing = ({ n }: { n: number | undefined }) => (n !== 0 ? null : <Text style={T.small}>{$t(K + 'nothing_yet', 'Nothing here yet.')}</Text>);

// ---------------------------------------------------------------- one delivery fee for a street (shopStreetFee, OFF)
type Street = { needsPlace: boolean; phase: 'none' | 'gather' | 'order' | 'alone'; homes: number; until: number | null; joined: boolean; ordered: boolean; otherAddress?: boolean; gatherMin: number; orderMin: number; most: number };
function StreetRun({ id, show }: { id: string; show: Show }) {
  const list = useGet<{ id: string; label: string }[]>(true, '/shop/addresses'); const [chosen, setChosen] = useState<string | null>(null); const aid = chosen ?? list.v?.[0]?.id ?? null; const u = `/shop/stores/${enc(id)}/street`;
  const r = useGet<Street>(!!aid, aid ? `${u}?addressId=${enc(aid)}` : null); const { busy, run } = useRun(show); const v = r.v;
  if (!list.v || (list.v.length && !v)) return r.no ? <Card style={gap}><Text style={T.small}>{r.no}</Text></Card> : null;      // the store doesn't offer it
  const time = v?.until ? clockTime(v.until) : ''; const n = String(v?.homes ?? 0);
  const line = !v ? $t(K + 'st_address', 'Save an address with its place on the map first.') : v.needsPlace ? $t(K + 'st_place', 'This address has no place on the map yet.') : v.phase === 'alone' ? $t(K + 'st_alone', 'Nobody else joined. You can order as always.') : v.ordered ? $t(K + 'st_done', 'You ordered with this run.')
    : v.phase === 'order' ? $t(K + 'st_order', '{n} homes share the delivery. Order before {t}.').replace('{n}', n).replace('{t}', time) : v.phase === 'gather' ? $t(K + 'st_gather', 'Homes so far: {n}. They are counted at {t}, then everybody orders.').replace('{n}', n).replace('{t}', time)
      : $t(K + 'st_start', 'Neighbours can join for {a} minutes. Then you have {b} minutes to order, and the homes share one delivery fee.').replace('{a}', String(v.gatherMin)).replace('{b}', String(v.orderMin));
  return <Card style={gap}><Head t={$t(K + 'st_title', 'Share the delivery with your street')} />
    {list.v.length > 1 ? <View style={[wrap, gap]}>{list.v.map(a => <Chip key={a.id} label={a.label} active={a.id === aid} onPress={() => setChosen(a.id)} />)}</View> : null}
    <Text accessibilityLiveRegion="polite" style={[T.small, gap]}>{line}</Text>{v?.otherAddress ? <Text style={T.small}>{$t(K + 'st_other', 'You joined with another address. Order to that one.')}</Text> : null}
    {v && !v.needsPlace && !v.joined && (v.phase === 'none' || v.phase === 'gather') ? <Btn small style={gap} title={v.phase === 'none' ? $t(K + 'st_open', 'Ask my street') : $t(K + 'st_join', 'Join')} disabled={busy} onPress={() => run(async () => r.set(await call<Street>('POST', u, { addressId: aid })))} /> : null}
    {v?.joined && v.phase === 'gather' ? <Btn small kind="ghost" style={gap} title={$t(K + 'st_leave', 'Leave')} disabled={busy} onPress={() => run(async () => { await call('DELETE', u); r.load(); })} /> : null}
    <Text style={[T.small, gap]}>{$t(K + 'st_seen', 'Neighbours see only the number of homes. Each one pays for their own order.')}</Text></Card>;
}

// ---------------------------------------------------------------- the store page, for a buyer
type Story = { story: { text: string; productId?: string | null } | null }; type Badge = { level: string; why: string };
type Live = { live: { at: number; minutes: number; title: string } | null }; type Book = { open: number; rows: { amount: number; note: string; at: number }[] };
type Match = { items: { line: string; productId: string | null; name: string | null; price: number | null; qty: number }[]; raji: string };
export function StoreMore({ id, show, products }: { id: string; show: Show; products: { id: string; name: string }[] }) {
  const on = { story: useSwitch('shopStory'), badge: useSwitch('storeLevel'), live: useSwitch('storeLive'), khata: useSwitch('shopKhata'), bottles: useSwitch('shopBottles'), pool: useSwitch('shopPool'), street: useSwitch('shopStreetFee'), match: useSwitch('shopListMatch'), tryOn: useSwitch('storeTryHome') };
  const u = `/shop/stores/${enc(id)}`; const story = useGet<Story>(on.story, `${u}/story`).v, badge = useGet<Badge>(on.badge, `${u}/badge`).v, live = useGet<Live>(on.live, `${u}/live-hour`).v;
  const khata = useGet<Book>(on.khata, `${u}/khata/mine`).v, bottles = useGet<Book>(on.bottles, `${u}/bottles/mine`).v;
  const [pin, setPin] = useState(''); const [pool, setPool] = useState<{ count: number; joined: boolean; raji?: string | null } | null>(null);
  const [list, setList] = useState(''); const [m, setM] = useState<Match | null>(null);
  const [pick, setPick] = useState<string[]>([]); const [day, setDay] = useState(today()); const [slot, setSlot] = useState('evening');
  const { busy, run } = useRun(show);
  if (!Object.values(on).some(Boolean)) return null;
  const level = badge ? ({ gold: $t(K + 'gold', 'Gold store'), silver: $t(K + 'silver', 'Silver store'), bronze: $t(K + 'bronze', 'Bronze store') } as Record<string, string>)[badge.level] : null;
  return <Section title={$t(K + 'store_more', 'From this store')}>
    {story?.story || level || live?.live ? <Card>
      {story?.story ? <Row icon="bolt" title={story.story.text} sub={$t(K + 'today_only', 'Today only')} /> : null}
      {level ? <Row icon="star" title={level} sub={badge!.why} /> : null}
      {live?.live ? <Row icon="play" title={live.live.title} sub={$t(K + 'live_at', 'Live {t}').replace('{t}', dateTime(live.live.at))} /> : null}</Card> : null}
    {khata && khata.open ? <Card style={gap}><Row icon="book" title={$t(K + 'khata_open', 'In the store’s credit book: {a}').replace('{a}', rupeeText(khata.open))} sub={$t(K + 'notes_only', 'The store’s notes. Nothing is paid here.')} /></Card> : null}
    {bottles && bottles.open ? <Card style={gap}><Row icon="undo" title={$t(K + 'bottles_open', '{n} bottles or cans to bring back').replace('{n}', String(bottles.open))} /></Card> : null}
    {on.street ? <StreetRun id={id} show={show} /> : null}
    {on.pool ? <Card style={gap}><Head t={$t(K + 'pool', 'Street delivery run')} /><View style={[wrap, { alignItems: 'center' }]}><Field label={$t(K + 'pin', 'Your PIN')} value={pin} maxLength={6} keyboardType="number-pad" onChangeText={setPin} />
      <Btn small title={pool?.joined ? $t(K + 'joined', 'Joined') : $t(K + 'join_run', 'Join the run')} disabled={busy || !/^\d{6}$/.test(pin) || !!pool?.joined} onPress={() => run(async () => setPool(await call('POST', `${u}/pool`, { pin })))} /></View>
      {pool ? <Text style={[T.small, gap]}>{$t(K + 'pool_n', '{n} neighbours on this run').replace('{n}', String(pool.count))}</Text> : null}<Raji t={pool?.raji} /></Card> : null}
    {on.match ? <Card style={gap}><Head t={$t(K + 'list', 'Paste your list')} /><Field label={$t(K + 'list_l', 'One item a line, e.g. 2 rice')} value={list} multiline maxLength={2000} onChangeText={setList} />
      <Btn small style={gap} title={$t(K + 'find', 'Find in this store')} disabled={busy || !list.trim()} onPress={() => run(async () => setM(await call('POST', `${u}/match`, { lines: list.split('\n').map(x => x.trim()).filter(Boolean).slice(0, 60) })))} />
      {m ? <>{m.items.map((x, i) => <Row key={i} icon={x.productId ? 'check' : 'close'} title={x.line} sub={x.name ? `${x.qty} × ${x.name}${x.price ? `, ${rupeeText(x.price)}` : ''}` : $t(K + 'not_found', 'Not found here')} />)}<Raji t={m.raji} />
        <Btn small style={gap} title={$t(K + 'add_found', 'Add what was found to my cart')} disabled={busy || !m.items.some(x => x.productId)} onPress={() => run(async () => { for (const x of m.items) if (x.productId) await shop.line(x.productId, null, x.qty); }, $t(K + 'in_cart', 'Put in your cart'))} /></> : null}</Card> : null}
    {on.tryOn && products.length ? <Card style={gap}><Head t={$t(K + 'try', 'Try at home')} /><View style={[wrap, gap]}>{products.slice(0, 30).map(p => <Chip key={p.id} label={p.name} active={pick.includes(p.id)} onPress={() => setPick(pick.includes(p.id) ? pick.filter(x => x !== p.id) : [...pick, p.id].slice(0, 6))} />)}</View>
      <View style={[wrap, gap, { alignItems: 'center' }]}><DayField label={$t(K + 'day_in', 'Day (DD-MM-YYYY)')} value={day} onDay={setDay} />{['morning', 'afternoon', 'evening'].map(s => <Chip key={s} label={$t(K + s, s)} active={slot === s} onPress={() => setSlot(s)} />)}</View>
      <Btn small style={gap} title={$t(K + 'try_ask', 'Ask the store')} disabled={busy || !pick.length || !/^\d{4}-\d{2}-\d{2}$/.test(day)} onPress={() => run(async () => { await call('POST', `${u}/try`, { productIds: pick, day, slot }); setPick([]); }, $t(K + 'asked', 'Asked. The store answers in your alerts.'))} /></Card> : null}
  </Section>;
}

// ---------------------------------------------------------------- the store's own dashboard
type BookRows = { items: { buyer: string; name: string; open: number }[]; raji?: string | null };
type TryRows = { items: { id: string; products: string[]; day: string; slot: string; state: string }[] };
export function StoreOwnerMore({ id, show }: { id: string; show: Show }) {
  const on = { khata: useSwitch('shopKhata'), bottles: useSwitch('shopBottles'), story: useSwitch('shopStory'), live: useSwitch('storeLive'), maker: useSwitch('makerCorner'), points: useSwitch('shopLoyalty'), tryOn: useSwitch('storeTryHome') };
  const u = `/shop/stores/${enc(id)}`; const kb = useGet<BookRows>(on.khata, `${u}/khata`), bb = useGet<BookRows>(on.bottles, `${u}/bottles`), tr = useGet<TryRows>(on.tryOn, `${u}/try`), pt = useGet<{ loyalty: boolean; per100: number; days: number }>(on.points, `${u}/loyalty`);
  const [who, setWho] = useState(''); const [amt, setAmt] = useState(''); const [note, setNote] = useState(''); const [kind, setKind] = useState<'khata' | 'bottles'>('khata');
  const [story, setStory] = useState(''); const [lt, setLt] = useState(''); const [lat, setLat] = useState(''); const [craft, setCraft] = useState('');
  const { busy, run } = useRun(show);
  if (!Object.values(on).some(Boolean)) return null;
  const add = (sign: 1 | -1) => run(async () => { const n = Number(amt); const v = kind === 'khata' ? Math.round(n * 100) : Math.round(n); await call('POST', `${u}/${kind}`, { buyer: who.trim(), amount: sign * v, note }); setAmt(''); setNote(''); (kind === 'khata' ? kb : bb).load(); }, $t(K + 'saved', 'Saved'));
  const rows = kind === 'khata' ? kb.v : bb.v;
  return <Section title={$t(K + 'owner_more', 'More for your store')}>
    {on.khata || on.bottles ? <Card><View style={wrap}>{on.khata ? <Chip label={$t(K + 'khata', 'Credit book')} active={kind === 'khata'} onPress={() => setKind('khata')} /> : null}{on.bottles ? <Chip label={$t(K + 'bottles', 'Bottle returns')} active={kind === 'bottles'} onPress={() => setKind('bottles')} /> : null}</View>
      {(rows?.items ?? []).slice(0, 30).map(r => <Row key={r.buyer} icon="user" title={r.name} right={<View style={wrap}><Text style={T.body}>{kind === 'khata' ? rupeeText(r.open) : String(r.open)}</Text>{kind === 'khata' && r.open > 0 ? <KhataRemind id={id} buyer={r.buyer} show={show} /> : null}</View>} onPress={() => setWho(r.buyer)} />)}<Raji t={rows?.raji} />
      <Field label={$t(K + 'buyer', 'Buyer (@ID or tap a row)')} value={who} maxLength={40} autoCapitalize="none" onChangeText={setWho} />
      <View style={[wrap, { alignItems: 'center' }]}><Field label={kind === 'khata' ? $t(K + 'amount', 'Amount in ₹') : $t(K + 'count', 'How many')} value={amt} keyboardType="decimal-pad" maxLength={10} onChangeText={setAmt} /><Field label={$t(K + 'note', 'Note')} value={note} maxLength={120} onChangeText={setNote} /></View>
      <View style={[wrap, gap]}><Btn small title={kind === 'khata' ? $t(K + 'owes', 'Owes') : $t(K + 'took', 'Took')} disabled={busy || !who || !(Number(amt) > 0)} onPress={() => add(1)} /><Btn small kind="ghost" title={kind === 'khata' ? $t(K + 'settled', 'Settled') : $t(K + 'returned', 'Returned')} disabled={busy || !who || !(Number(amt) > 0)} onPress={() => add(-1)} /></View>
      <Text style={[T.small, gap]}>{$t(K + 'notes_only', 'The store’s notes. Nothing is paid here.')}</Text></Card> : null}
    {on.story ? <Card style={gap}><Head t={$t(K + 'story', 'Offer of the day (24 hours)')} /><Field label={$t(K + 'story_l', 'One line')} value={story} maxLength={140} onChangeText={setStory} /><Raji t={$t(K + 'story_hint', 'Short works best: what, how much off, until when.')} />
      <Btn small style={gap} title={$t(K + 'show', 'Show it')} disabled={busy || story.trim().length < 3} onPress={() => run(() => call('PUT', `${u}/story`, { text: story.trim() }), $t(K + 'saved', 'Saved'))} /></Card> : null}
    {on.live ? <Card style={gap}><Head t={$t(K + 'live', 'Next live hour')} /><Field label={$t(K + 'live_title', 'What you show')} value={lt} maxLength={80} onChangeText={setLt} /><Field label={$t(K + 'live_when_day', 'When (DD-MM-YYYY HH:MM)')} value={lat} maxLength={16} onChangeText={setLat} />
      <Btn small style={gap} title={$t(K + 'save', 'Save')} disabled={busy || lt.trim().length < 3 || isNaN(parseWhen(lat, 18))} onPress={() => run(() => call('PUT', `${u}/live-hour`, { title: lt.trim(), at: parseWhen(lat, 18), minutes: 60 }), $t(K + 'saved', 'Saved'))} /></Card> : null}
    {on.maker ? <Card style={gap}><Head t={$t(K + 'maker', 'Handmade corner')} /><Field label={$t(K + 'craft', 'Your craft, e.g. pottery')} value={craft} maxLength={60} onChangeText={setCraft} />
      <View style={[wrap, gap]}><Btn small title={$t(K + 'maker_on', 'Show my store there')} disabled={busy} onPress={() => run(() => call('PUT', `${u}/maker`, { on: true, craft }), $t(K + 'saved', 'Saved'))} /><Btn small kind="ghost" title={$t(K + 'maker_off', 'Take it off')} disabled={busy} onPress={() => run(() => call('PUT', `${u}/maker`, { on: false, craft }), $t(K + 'saved', 'Saved'))} /></View></Card> : null}
    {on.points && pt.v ? <Card style={gap}><Head t={$t(K + 'points', 'Points for your buyers')} /><Text style={T.small}>{$t(K + 'points_how', 'Buyers get {n} points for each ₹100 that was delivered, kept for {d} days. They use them in your store.').replace('{n}', String(pt.v.per100)).replace('{d}', String(pt.v.days))}</Text>
      <Btn small style={gap} kind={pt.v.loyalty ? 'ghost' : undefined} title={pt.v.loyalty ? $t(K + 'points_off', 'Stop giving points') : $t(K + 'points_on', 'Give points')} disabled={busy} onPress={() => run(async () => { await call('PUT', `${u}/loyalty`, { on: !pt.v!.loyalty }); pt.load(); }, $t(K + 'saved', 'Saved'))} /></Card> : null}
    {on.tryOn && tr.v?.items.length ? <Card style={gap}><Head t={$t(K + 'try_asks', 'Try at home asks')} />{tr.v.items.slice(0, 20).map(x => <Row key={x.id} icon="gift" title={`${showIsoDate(x.day)}, ${x.slot}`} sub={$t(K + 'n_products', '{n} products').replace('{n}', String(x.products.length))}
      right={x.state === 'asked' ? <View style={wrap}><Chip label={$t(K + 'yes', 'Yes')} onPress={() => run(async () => { await call('POST', `/shop/stores/${enc(id)}/try/${enc(x.id)}/answer`, { yes: true }); tr.load(); })} /><Chip label={$t(K + 'no', 'No')} onPress={() => run(async () => { await call('POST', `/shop/stores/${enc(id)}/try/${enc(x.id)}/answer`, { yes: false }); tr.load(); })} /></View> : <Text style={T.small}>{plainState(x.state, $t)}</Text>} />)}</Card> : null}
  </Section>;
}

// ---------------------------------------------------------------- the Handmade corner on the shop's front page (makerCorner, OFF)
export function MakersCorner({ navigation }: { navigation: any }) {
  const on = useSwitch('makerCorner'); const r = useGet<{ items: { id: string; name: string; town: string | null; craft: string }[] }>(on, '/shop/makers'); const [all, setAll] = useState(false);
  if (!on || !r.v?.items.length) return null; const l = r.v.items;
  return <Section title={$t(K + 'maker', 'Handmade corner')}><Card>{(all ? l : l.slice(0, 4)).map(s => <Row key={s.id} icon="shop" title={s.name} sub={[s.craft, s.town].filter(Boolean).join(', ')} onPress={() => navigation.navigate('ShopStorePage', { id: s.id, door: 'shop' })} />)}
    {l.length > 4 && !all ? <Chip label={$t(K + 'see_all_n', 'See all {n}').replace('{n}', String(l.length))} onPress={() => setAll(true)} /> : null}</Card></Section>;
}

// ---------------------------------------------------------------- My wishes: sizes, looks, a shared list, the weekly quest
type Looks = { items: { id: string; name: string; items: { id: string; name: string }[]; total: number }[] };
export function ShopMeMore({ show, wishes }: { show: Show; wishes: { id: string; name: string }[] }) {
  const on = { sizes: useSwitch('sizePassport'), looks: useSwitch('shopLooks'), share: useSwitch('wishShare'), quest: useSwitch('passportQuest') };
  const sz = useGet<{ sizes: Record<string, string>; fields: string[]; raji: string }>(on.sizes, '/shop/me/sizes'), lk = useGet<Looks>(on.looks, '/shop/me/looks');
  const q = useGet<{ done: number; need: number; won: boolean; raji?: string | null }>(on.quest, '/shop/me/quest').v;
  const [mine, setMine] = useState<Record<string, string> | null>(null); const [name, setName] = useState(''); const [pick, setPick] = useState<string[]>([]);
  const { busy, run } = useRun(show);
  useEffect(() => { if (sz.v) setMine(sz.v.sizes); }, [sz.v]);
  if (!Object.values(on).some(Boolean)) return null;
  return <Section title={$t(K + 'me_more', 'For you')}>
    {q ? <Card><Row icon="star" title={q.won ? $t(K + 'quest_won', 'This week’s quest is done') : $t(K + 'quest', 'Weekly quest: {d} of {n} stores').replace('{d}', String(q.done)).replace('{n}', String(q.need))} /><Raji t={q.raji} /></Card> : null}
    {on.sizes && sz.v && mine ? <Card style={gap}><Head t={$t(K + 'sizes', 'My sizes')} /><View style={wrap}>{sz.v.fields.map(f => <Field key={f} label={$t(K + 'size_' + f, f)} value={mine[f] ?? ''} maxLength={12} onChangeText={x => setMine({ ...mine, [f]: x })} />)}</View><Raji t={sz.v.raji} />
      <Btn small style={gap} title={$t(K + 'save', 'Save')} disabled={busy} onPress={() => run(() => call('PUT', '/shop/me/sizes', { sizes: mine }), $t(K + 'saved', 'Saved'))} /></Card> : null}
    {on.looks ? <Card style={gap}><Head t={$t(K + 'looks', 'My looks')} />{lk.no ? <LoadError msg={lk.no} onRetry={lk.load} style={gap} /> : null}<Nothing n={lk.v?.items.length} />{(lk.v?.items ?? []).map(l => <Row key={l.id} icon="layers" title={l.name} sub={`${l.items.map(i => i.name).join(', ')} · ${rupeeText(l.total)}`} right={<Chip label={$t(K + 'remove', 'Remove')} onPress={() => run(async () => { await call('DELETE', `/shop/me/looks/${enc(l.id)}`); lk.load(); })} />} />)}
      {wishes.length > 1 ? <><View style={[wrap, gap]}>{wishes.slice(0, 30).map(w => <Chip key={w.id} label={w.name} active={pick.includes(w.id)} onPress={() => setPick(pick.includes(w.id) ? pick.filter(x => x !== w.id) : [...pick, w.id].slice(0, 8))} />)}</View>
        <Field label={$t(K + 'look_name', 'Name of the look')} value={name} maxLength={40} onChangeText={setName} /><Btn small style={gap} title={$t(K + 'save_look', 'Save the look')} disabled={busy || pick.length < 2 || name.trim().length < 2} onPress={() => run(async () => { await call('POST', '/shop/me/looks', { name: name.trim(), productIds: pick }); setPick([]); setName(''); lk.load(); })} /></>
        : <Text style={T.small}>{$t(K + 'look_hint', 'Add two or more wishes to make a look.')}</Text>}</Card> : null}
    {on.share ? <Card style={gap}><Row icon="send" title={$t(K + 'share_wishes', 'Share my wish list with family')} sub={$t(K + 'share_sub', 'They can see it. They can’t change it.')} />
      <View style={[wrap, gap]}><Btn small title={$t(K + 'share', 'Share')} disabled={busy} onPress={() => run(async () => { const r = await call<{ token: string }>('POST', '/shop/me/wishes/share'); await Share.share({ message: $t(K + 'share_msg', 'My LoopVib wish list: code {c}').replace('{c}', r.token) }); })} />
        <Btn small kind="ghost" title={$t(K + 'stop', 'Stop sharing')} disabled={busy} onPress={() => run(() => call('POST', '/shop/me/wishes/share?off=true'), $t(K + 'stopped', 'Stopped'))} /></View></Card> : null}
  </Section>;
}

// ---------------------------------------------------------------- Lift
export function LiftMeMore() {
  const on = { commute: useSwitch('liftCommute'), green: useSwitch('liftGreen') };
  const c = useGet<{ commute: { days: number[]; at: string; fromName: string; toName: string } | null; raji?: string | null }>(on.commute, '/lift/me/commute');
  const g = useGet<{ shared: number; co2Kg: number | null; raji: string }>(on.green, '/lift/me/green').v;
  const [msg, setMsg] = useState(''); const show: Show = m => setMsg(m); const { busy, run } = useRun(show);
  const [f, setF] = useState({ days: [0, 1, 2, 3, 4] as number[], at: '09:00', fromName: '', toName: '' });
  useEffect(() => { if (c.v?.commute) setF(c.v.commute); }, [c.v]);
  if (!on.commute && !on.green) return null;
  const D = [$t(K + 'mon', 'Mon'), $t(K + 'tue', 'Tue'), $t(K + 'wed', 'Wed'), $t(K + 'thu', 'Thu'), $t(K + 'fri', 'Fri'), $t(K + 'sat', 'Sat'), $t(K + 'sun', 'Sun')];
  return <View style={{ marginBottom: S.md }}>
    {g ? <Card><Row icon="globe" title={$t(K + 'shared_n', '{n} shared lifts').replace('{n}', String(g.shared))} sub={g.co2Kg != null ? $t(K + 'co2', 'About {k} kg CO2 saved').replace('{k}', String(g.co2Kg)) : undefined} /><Raji t={g.raji} /></Card> : null}
    {on.commute && c.v ? <Card style={gap}><Head t={$t(K + 'commute', 'My daily route')} /><View style={[wrap, gap]}>{D.map((d, i) => <Chip key={i} label={d} active={f.days.includes(i)} onPress={() => setF({ ...f, days: f.days.includes(i) ? f.days.filter(x => x !== i) : [...f.days, i] })} />)}</View>
      <Field label={$t(K + 'from', 'From')} value={f.fromName} maxLength={120} onChangeText={x => setF({ ...f, fromName: x })} /><Field label={$t(K + 'to', 'To')} value={f.toName} maxLength={120} onChangeText={x => setF({ ...f, toName: x })} /><Field label={$t(K + 'time', 'Time (HH:MM)')} value={f.at} maxLength={5} onChangeText={x => setF({ ...f, at: x })} />
      <Raji t={c.v.raji} /><Btn small style={gap} title={$t(K + 'save', 'Save')} disabled={busy || !/^\d{2}:\d{2}$/.test(f.at) || f.fromName.length < 2 || f.toName.length < 2} onPress={() => run(async () => { await call('PUT', '/lift/me/commute', f); c.load(); }, $t(K + 'saved', 'Saved'))} />
      {msg ? <Text style={[T.small, gap]}>{msg}</Text> : null}</Card> : null}
  </View>;
}

type Order = { id: string; state: string; notes?: { bag?: string; pet?: boolean; spot?: string }; parts?: string[] };
export function LiftOrderMore({ order, show, reload }: { order: Order; show: Show; reload: () => void }) {
  const on = { bag: useSwitch('liftLuggage'), pet: useSwitch('liftPets'), spot: useSwitch('liftSpot'), check: useSwitch('liftCheck') };
  const here = (p: string) => !order.parts || order.parts.includes(p);      // closed in this place by the admin: no button that only says no
  const { busy, run } = useRun(show); const [ask, setAsk] = useState(false); const over = ['done', 'cancelled', 'not_there', 'ended'].includes(order.state);
  const u = `/lift/orders/${enc(order.id)}`;
  useEffect(() => {
    if (!on.check || order.state !== 'riding') return; let live = true;
    const look = () => call<{ ask: boolean }>('GET', `${u}/check`).then(r => { if (live) setAsk(r.ask); }).catch(() => {});
    look(); const t = setInterval(look, 60_000); return () => { live = false; clearInterval(t); };
  }, [on.check, order.state, u]);
  if (over || !(on.bag || on.pet || on.spot || on.check)) return null;
  const done = order.state === 'asking' || order.state === 'paying' ? $t(K + 'kept', 'Saved. Your driver will see it') : $t(K + 'told', 'The driver is told');
  const note = (b: object) => run(async () => { await call('POST', `${u}/notes`, b); reload(); }, done);
  const n = order.notes ?? {}, bag = on.bag && here('liftLuggage'), pet = on.pet && here('liftPets'), spot = on.spot && here('liftSpot');
  return <>
    {ask ? <Card style={gap}><Head t={$t(K + 'ok_q', 'Are you OK?')} /><Text style={T.small}>{$t(K + 'ok_sub', 'The lift has not moved for a while.')}</Text>
      <View style={[wrap, gap]}><Btn small title={$t(K + 'im_ok', 'I am OK')} disabled={busy} onPress={() => run(async () => { await call('POST', `${u}/check`, { ok: true }); setAsk(false); })} />
        <Btn small kind="danger" title={$t(K + 'help', 'Help')} disabled={busy} onPress={() => run(async () => { const r = await call<{ said: string }>('POST', `${u}/check`, { ok: false }); setAsk(false); show(r.said, 'err'); })} /></View></Card> : null}
    {order.state !== 'riding' && (bag || pet || spot) ? <Card style={gap}><Head t={$t(K + 'for_driver', 'For the driver')} />
      {bag ? <View style={[wrap, gap]}><Text style={T.small}>{$t(K + 'bag', 'Bag')}</Text>{(['S', 'M', 'L'] as const).map(b => <Chip key={b} label={b} active={n.bag === b} onPress={() => note({ bag: b })} />)}</View> : null}
      {pet ? <View style={[wrap, gap]}><Chip icon="heart" label={$t(K + 'pet', 'A pet comes with me')} active={!!n.pet} onPress={() => note({ pet: !n.pet })} /></View> : null}
      {spot && n.spot ? <Image source={{ uri: mediaUri(n.spot) ?? n.spot }} accessibilityLabel={$t(K + 'spot', 'Photo of the pick-up spot')} style={{ width: 96, height: 72, borderRadius: 12, marginTop: S.sm }} /> : null}
      {spot ? <Btn small kind="ghost" icon="camera" style={gap} title={n.spot ? $t(K + 'spot_again', 'Change the pick-up photo') : $t(K + 'spot', 'Photo of the pick-up spot')} disabled={busy} onPress={() => run(async () => { const p = await pickMedia('camera', 'images'); if (!p) return; const up = await uploadPicked(p); await call('POST', `${u}/notes`, { spot: up.url }); reload(); }, done)} /> : null}
    </Card> : null}
  </>;
}

export function LiftQueue({ show }: { show: Show }) {
  const on = useSwitch('liftQueue'); const q = useGet<{ items: { id: string; name: string; waiting: number; mine: number | null }[] }>(on, '/lift/queues'); const { busy, run } = useRun(show);
  if (!on || !q.v?.items.length) return null;
  return <Card style={{ marginBottom: S.md }}><Head t={$t(K + 'queues', 'Driver queues')} /><Nothing n={q.v.items.length} />{q.v.items.map(x => <Row key={x.id} icon="users" title={x.name} sub={x.mine ? $t(K + 'you_are', 'You are number {n}').replace('{n}', String(x.mine)) : $t(K + 'waiting', '{n} waiting').replace('{n}', String(x.waiting))}
    right={<Chip label={x.mine ? $t(K + 'leave', 'Leave') : $t(K + 'join', 'Join')} active={!!x.mine} onPress={() => run(async () => { await call('POST', `/lift/queues/${enc(x.id)}/${x.mine ? 'leave' : 'join'}`); q.load(); })} />} />)}{busy ? null : null}</Card>;
}

// ---------------------------------------------------------------- home services
type Card_ = { name: string; town: string; since?: number | null; kinds: string[]; languages: string[]; done: number; checked: boolean; number: string; raji: string };
const DAYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun'];
/** A helper's page: the ID card and skills for anybody; days, leave, menu, groceries and gifts for somebody who booked them (others get 404 and see nothing). */
export function HelperMore({ id, show }: { id: string; show: Show }) {
  const on = { card: useSwitch('homeCard'), skills: useSwitch('homeSkills'), days: useSwitch('homeDays'), leave: useSwitch('homeLeave'), menu: useSwitch('homeMenu'), needs: useSwitch('homeNeeds'), gifts: useSwitch('homeGifts') };
  const u = `/home/helpers/${enc(id)}`; const month = today().slice(0, 7);
  const card = useGet<Card_>(on.card, `${u}/card`).v, skills = useGet<{ items: { name: string; seen: boolean }[]; raji: string }>(on.skills, `${u}/skills`).v;
  const days = useGet<{ days: Record<string, boolean>; came: number; missed: number; raji: string }>(on.days, `${u}/days?month=${month}`), leave = useGet<{ items: { id: string; day: string; why: string; mine?: string }[]; side: string; raji?: string | null }>(on.leave, `${u}/leave`);
  const menu = useGet<{ menu: { days?: Record<string, string[]>; diet?: string }; side: string; raji?: string | null }>(on.menu, `${u}/menu`), needs = useGet<{ items: string[]; side: string }>(on.needs, `${u}/needs`), gifts = useGet<{ items: { what: string; day: string }[]; raji: string }>(on.gifts, `${u}/gifts`);
  const [m, setM] = useState<Record<string, string>>({}); const [gift, setGift] = useState(''); const { busy, run } = useRun(show);
  useEffect(() => { if (menu.v?.menu?.days) setM(Object.fromEntries(Object.entries(menu.v.menu.days).map(([d, x]) => [d, x.join(', ')]))); }, [menu.v]);
  if (!Object.values(on).some(Boolean)) return null;
  return <View>
    {card ? <Card style={gap}><Head t={$t(K + 'id_card', 'ID card')} /><Row icon={card.checked ? 'check' : 'flag'} title={card.name} sub={[card.town, card.languages.join(', '), (card.done === 1 ? $t(K + 'visit_one', '1 visit') : $t(K + 'visits_n', '{n} visits')).replace('{n}', String(card.done)), `#${card.number}`].filter(Boolean).join(' · ')} /><Raji t={card.raji} /></Card> : null}
    {skills?.items.length ? <Card style={gap}><Head t={$t(K + 'skills', 'Skills')} /><View style={[wrap, gap]}>{skills.items.map(s => <Chip key={s.name} icon={s.seen ? 'check' : undefined} label={s.name} active={s.seen} />)}</View><Raji t={skills.raji} /></Card> : null}
    {days.v ? <Card style={gap}><Head t={$t(K + 'days', 'Days this month')} /><Text style={T.small}>{days.v.raji}</Text>
      <View style={[wrap, gap]}><Btn small title={$t(K + 'came_today', 'Came today')} disabled={busy} onPress={() => run(async () => { await call('POST', `${u}/days`, { day: today(), came: true }); days.load(); })} /><Btn small kind="ghost" title={$t(K + 'not_today', 'Didn’t come today')} disabled={busy} onPress={() => run(async () => { await call('POST', `${u}/days`, { day: today(), came: false }); days.load(); })} /></View></Card> : null}
    {leave.v?.items.length ? <Card style={gap}><Head t={$t(K + 'leave_asks', 'Day off asked')} />{leave.v.items.map(l => <Row key={l.id} icon="calendar" title={l.day} sub={l.why || undefined}
      right={leave.v!.side === 'customer' ? <View style={wrap}><Chip label={$t(K + 'ok', 'OK')} active={l.mine === 'yes'} onPress={() => run(async () => { await call('POST', `${u}/leave/${enc(l.id)}/answer`, { yes: true }); leave.load(); })} /><Chip label={$t(K + 'please_come', 'Please come')} active={l.mine === 'no'} onPress={() => run(async () => { await call('POST', `${u}/leave/${enc(l.id)}/answer`, { yes: false }); leave.load(); })} /></View> : undefined} />)}<Raji t={leave.v.raji} /></Card> : null}
    {menu.v && menu.v.side === 'customer' ? <Card style={gap}><Head t={$t(K + 'menu', 'Menu for the week')} />{DAYS.map(d => <Field key={d} label={$t(K + d, d[0]!.toUpperCase() + d.slice(1))} value={m[d] ?? ''} maxLength={200} onChangeText={x => setM({ ...m, [d]: x })} />)}<Raji t={menu.v.raji} />
      <Btn small style={gap} title={$t(K + 'save', 'Save')} disabled={busy} onPress={() => run(() => call('PUT', `${u}/menu`, { days: Object.fromEntries(Object.entries(m).map(([d, x]) => [d, x.split(',').map(y => y.trim()).filter(Boolean).slice(0, 6)])) }), $t(K + 'saved', 'Saved'))} /></Card> : null}
    {needs.v?.items.length ? <Card style={gap}><Head t={$t(K + 'needs', 'The cook asks for')} /><Text style={T.body}>{needs.v.items.join(', ')}</Text>
      <Btn small style={gap} title={$t(K + 'approve', 'Approve and copy the list')} disabled={busy} onPress={() => run(async () => { const r = await call<{ lines: string[] }>('POST', `${u}/needs/approve`); await Share.share({ message: r.lines.join('\n') }); needs.load(); }, $t(K + 'list_hint', 'Paste it in a store’s list to find each item'))} /></Card> : null}
    {gifts.v ? <Card style={gap}><Head t={$t(K + 'gifts', 'Festival gifts given')} /><Nothing n={gifts.v.items.length} />{gifts.v.items.map((g, i) => <Row key={i} icon="gift" title={g.what} sub={g.day} />)}<Field label={$t(K + 'gift', 'What you gave')} value={gift} maxLength={80} onChangeText={setGift} /><Raji t={gifts.v.raji} />
      <Btn small style={gap} title={$t(K + 'add', 'Add')} disabled={busy || gift.trim().length < 2} onPress={() => run(async () => { await call('POST', `${u}/gifts`, { what: gift.trim(), day: today() }); setGift(''); gifts.load(); })} /></Card> : null}
  </View>;
}

/** The helper's own page: ask for a day off, name skills. */
export function HelperOwnMore({ id, show }: { id: string; show: Show }) {
  const on = { leave: useSwitch('homeLeave'), skills: useSwitch('homeSkills'), menu: useSwitch('homeMenu') }; const u = `/home/helpers/${enc(id)}`;
  const sk = useGet<{ items: { name: string; seen: boolean }[] }>(on.skills, `${u}/skills`), menus = useGet<{ items: { customer: string; days?: Record<string, string[]> }[] }>(on.menu, `${u}/menu`).v;
  const [day, setDay] = useState(''); const [why, setWhy] = useState(''); const [skills, setSkills] = useState(''); const { busy, run } = useRun(show);
  useEffect(() => { if (sk.v) setSkills(sk.v.items.map(s => s.name).join(', ')); }, [sk.v]);
  if (!on.leave && !on.skills && !on.menu) return null;
  return <View>
    {on.leave ? <Card style={gap}><Head t={$t(K + 'ask_leave', 'Ask for a day off')} /><DayField label={$t(K + 'day_in', 'Day (DD-MM-YYYY)')} value={day} onDay={setDay} /><Field label={$t(K + 'why', 'Why (optional)')} value={why} maxLength={160} onChangeText={setWhy} />
      <Btn small style={gap} title={$t(K + 'send', 'Send to my customers')} disabled={busy || !/^\d{4}-\d{2}-\d{2}$/.test(day)} onPress={() => run(() => call('POST', `${u}/leave`, { day, why }), $t(K + 'sent', 'Sent'))} /></Card> : null}
    {on.skills ? <Card style={gap}><Head t={$t(K + 'my_skills', 'My skills')} /><Field label={$t(K + 'skills_l', 'Comma between, e.g. South Indian cooking, deep clean')} value={skills} maxLength={400} onChangeText={setSkills} />
      <Text style={T.small}>{(sk.v?.items ?? []).filter(s => s.seen).map(s => s.name).join(', ') ? $t(K + 'seen', 'Seen by LoopVib: {s}').replace('{s}', sk.v!.items.filter(s => s.seen).map(s => s.name).join(', ')) : ''}</Text>
      <Btn small style={gap} title={$t(K + 'save', 'Save')} disabled={busy} onPress={() => run(async () => { await call('PUT', `${u}/skills`, { skills: skills.split(',').map(x => x.trim()).filter(Boolean).slice(0, 12) }); sk.load(); }, $t(K + 'saved', 'Saved'))} /></Card> : null}
    {menus?.items.length ? <Card style={gap}><Head t={$t(K + 'menus', 'Menus from customers')} />{menus.items.map((x, i) => <Row key={i} icon="book" title={x.customer || $t(K + 'customer', 'Customer')} sub={DAYS.filter(d => x.days?.[d]?.length).map(d => `${d}: ${x.days![d].join(', ')}`).join(' · ')} />)}</Card> : null}
  </View>;
}

/** One visit: the checklist, the care diary, groceries the cook asks for. */
export function BookingMore({ id, store, helper, over, show }: { id: string; store: string; helper: boolean; over: boolean; show: Show }) {
  const on = { check: useSwitch('homeChecklist'), log: useSwitch('homeCareLog'), needs: useSwitch('homeNeeds') }; const u = `/home/bookings/${enc(id)}`;
  const ck = useGet<{ items: { text: string; done: boolean }[]; raji?: string | null }>(on.check, `${u}/checklist`), lg = useGet<{ items: { text: string; at: number }[]; raji?: string | null }>(on.log, `${u}/diary`);
  const [tasks, setTasks] = useState(''); const [note, setNote] = useState(''); const [need, setNeed] = useState(''); const { busy, run } = useRun(show);
  if (!on.check && !on.log && !on.needs) return null;
  // Once the visit is over nothing new is asked for: the list and the diary stay to be read when something is in them.
  return <View>
    {ck.v && (!over || ck.v.items.length) ? <Card style={gap}><Head t={$t(K + 'checklist', 'Checklist')} /><Nothing n={ck.v.items.length} />{ck.v.items.map((x, i) => <Row key={i} icon={x.done ? 'check' : 'plus'} title={x.text} onPress={helper && !over ? () => run(async () => { await call('POST', `${u}/checklist/${i}`); ck.load(); }) : undefined} />)}{over ? null : <Raji t={ck.v.raji} />}
      {!helper && !over ? <><Field label={$t(K + 'tasks', 'Tasks, one a line')} value={tasks} multiline maxLength={1200} onChangeText={setTasks} /><Btn small style={gap} title={$t(K + 'save', 'Save')} disabled={busy || !tasks.trim()} onPress={() => run(async () => { await call('PUT', `${u}/checklist`, { items: tasks.split('\n').map(x => x.trim()).filter(Boolean).slice(0, 20) }); setTasks(''); ck.load(); })} /></> : null}</Card> : null}
    {lg.v && (!over || helper || lg.v.items.length) ? <Card style={gap}><Head t={$t(K + 'care_log', 'Visit diary')} />{lg.v.items.slice(-10).map((x, i) => <Row key={i} icon="book" title={x.text} sub={dateTime(x.at)} />)}<Raji t={lg.v.raji} />
      {helper ? <><Field label={$t(K + 'log_note', 'How was today?')} value={note} multiline maxLength={400} onChangeText={setNote} /><Btn small style={gap} title={$t(K + 'add', 'Add')} disabled={busy || note.trim().length < 2} onPress={() => run(async () => { await call('POST', `${u}/diary/new`, { text: note.trim() }); setNote(''); lg.load(); })} /></> : null}</Card> : null}
    {on.needs && helper && !over ? <Card style={gap}><Head t={$t(K + 'ask_groceries', 'Ask for groceries')} /><Field label={$t(K + 'items_comma', 'Items, comma between')} value={need} maxLength={600} onChangeText={setNeed} />
      <Btn small style={gap} title={$t(K + 'send_now', 'Send')} disabled={busy || !need.trim()} onPress={() => run(async () => { await call('POST', `/home/helpers/${enc(store)}/needs`, { booking: id, items: need.split(',').map(x => x.trim()).filter(Boolean).slice(0, 30) }); setNeed(''); }, $t(K + 'sent', 'Sent'))} /></Card> : null}
  </View>;
}

// ---------------------------------------------------------------- the store's growth numbers (shop_growth.py; shopFeed, shopFunnel, shopSales OFF)
type Funnel = { cartsNow: number; cartsWaiting: number; orders: number; delivered: number; cancelled: number; deliveredShare: number | null; note: string };
type Sales = { total: number; orders: number; top: { productId: string; name: string; qty: number; total: number }[]; buyers: number; returning: number; byDay: { day: string; orders: number; total: number }[] };
export function StoreGrowth({ id, show }: { id: string; show: Show }) {
  const on = { feed: useSwitch('shopFeed'), funnel: useSwitch('shopFunnel'), sales: useSwitch('shopSales') }; const [days, setDays] = useState(30); const u = `/shop/stores/${enc(id)}`;
  const f = useGet<Funnel>(on.funnel, `${u}/funnel?days=${days}`).v, s = useGet<Sales>(on.sales, `${u}/sales?days=${days}`).v; const { busy, run } = useRun(show);
  if (!on.feed && !on.funnel && !on.sales) return null;
  const best = s?.byDay.reduce((a, b) => (b.total > a.total ? b : a), s.byDay[0]);
  return <Section title={$t(K + 'growth', 'Sales and growth')}>
    {on.funnel || on.sales ? <View style={wrap}>{[7, 30, 90].map(d => <Chip key={d} label={$t(K + 'days_n', '{n} days').replace('{n}', String(d))} active={days === d} onPress={() => setDays(d)} />)}</View> : null}
    {s ? <Card style={gap}><Head t={$t(K + 'sales', 'Sales')} /><Row icon="cash" title={rupeeText(s.total)} sub={$t(K + 'sales_sub', '{o} delivered orders · {b} buyers · {r} came back').replace('{o}', String(s.orders)).replace('{b}', String(s.buyers)).replace('{r}', String(s.returning))} />
      {s.top.length ? s.top.slice(0, 5).map(t => <Row key={t.productId} icon="gift" title={t.name} sub={`${t.qty} · ${rupeeText(t.total)}`} />) : <Text style={T.small}>{$t(K + 'no_sales', 'No delivered orders in these days yet.')}</Text>}
      <Raji t={best && best.total ? $t(K + 'best_day', 'Your best day was {d}. An offer on a slow day can bring buyers back.').replace('{d}', best.day) : null} /></Card> : null}
    {f ? <Card style={gap}><Head t={$t(K + 'funnel', 'From cart to order')} /><Row icon="chart" title={$t(K + 'carts', '{n} carts hold your products now').replace('{n}', String(f.cartsNow))} sub={$t(K + 'waiting_long', '{n} waiting for a while').replace('{n}', String(f.cartsWaiting))} />
      <Row icon="check" title={$t(K + 'orders_n', '{o} orders, {d} delivered, {c} cancelled').replace('{o}', String(f.orders)).replace('{d}', String(f.delivered)).replace('{c}', String(f.cancelled))} sub={f.deliveredShare != null ? $t(K + 'share_done', '{p}% delivered').replace('{p}', String(f.deliveredShare)) : undefined} />
      <Raji t={f.cartsWaiting ? $t(K + 'carts_hint', 'People who turned on cart reminders are reminded once. An offer can help the rest.') : null} /></Card> : null}
    {on.feed ? <Card style={gap}><Row icon="layers" title={$t(K + 'feed', 'Product feed for your ads')} sub={$t(K + 'feed_sub', 'Your live products, prices and stock, used by product ads.')} />
      <Btn small style={gap} title={$t(K + 'feed_share', 'Share the feed (CSV)')} disabled={busy} onPress={() => run(async () => { const r = await call<{ items: { title: string; price: number; stock: number | null }[] }>('GET', `${u}/feed`); await Share.share({ message: r.items.map(x => `${x.title}, ${rupeeText(x.price)}${x.stock != null ? `, ${x.stock}` : ''}`).join('\n') }); })} /></Card> : null}
  </Section>;
}
