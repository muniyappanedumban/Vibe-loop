// Send a parcel (server shop_parcels.py; shop, shopParcels, OFF): by a LoopVib driver, a store's own person, a courier or the post.
// A courier's price is theirs and never guessed. Addresses are sealed on the server and go some days after the end.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AppState, Text, View } from 'react-native';
import { PhoneField } from '../components/PhoneField';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Toggle, useToast } from '../components/UI';
import { call, useSession } from '../lib/api';
import { rupeeText } from '../lib/applyFee';
import { t as $t, useSwitch } from '../lib/config';
import { confirm } from '../lib/dialog';
import { openLink } from '../lib/guard';
import { S, T } from '../theme/tokens';
import { SIZES, STATE, grams, isCourier, missing, newKey, weight, type Ask, type Carry, type Parcel, type Size, type Spot, type Way } from './parcels';
import { aboutDays } from './send';
import { dateTime } from '../lib/locale';

const K = 'app.shop.Parcel.', gap = { marginBottom: S.sm }, line = { flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm } as const;
const when = (t: number) => dateTime(new Date(t), { weekday: 'short', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit', timeZone: 'Asia/Kolkata' });
const EMPTY: Spot = { name: '', phone: '', address: '', pin: '' };
const NEED: Record<string, string> = { from: 'From: name, phone, address and PIN code.', to: 'To: name, phone, address and PIN code.', weight: 'Weight: for example 800 g or 2 kg.', what: 'Write what is inside.' };

export function ShopParcels({ navigation }: any) {
  const [d, setD] = useState<{ items: Parcel[]; canBook: boolean } | null>(null), [err, setErr] = useState<string | null>(null), account = useSession(s => s.activeId);
  const load = useCallback(() => { call<{ items: Parcel[]; canBook: boolean }>('GET', '/shop/parcels').then(v => { setD(v); setErr(null); }).catch(e => setErr(e?.message ?? 'Try again')); }, []);
  useEffect(() => { setD(null); load(); return navigation.addListener?.('focus', load); }, [load, account, navigation]);
  const title = $t(K + 'list', 'Parcels'); if (!d) return <Screen><Header title={title} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  return <Screen><Header title={title} />{d.canBook ? <Btn style={gap} title={$t(K + 'new', 'Send a parcel')} onPress={() => navigation.navigate('ShopParcelNew')} /> : null}
    {d.items.length ? <Card>{d.items.map(p => <Row key={p.id} icon="layers" title={p.to ? $t(K + 'to_name', 'To {n}').replace('{n}', p.to.name) : p.name} sub={[$t(K + 'state_' + p.state, STATE[p.state]), p.name, when(p.at)].join(', ')} onPress={() => navigation.navigate('ShopParcel', { id: p.id })} />)}</Card> : <Card><Text style={T.body}>{$t(K + 'none', 'Nothing sent yet.')}</Text></Card>}</Screen>;
}

function SpotCard({ title, v, set }: { title: string; v: Spot; set: (v: Spot) => void }) {
  return <Card style={gap}><Text style={T.h3}>{title}</Text>
    <Field label={$t(K + 'name', 'Name')} value={v.name} onChangeText={name => set({ ...v, name })} maxLength={60} /><PhoneField label={$t(K + 'phone', 'Phone')} value={v.phone} onChange={phone => set({ ...v, phone })} />
    <Field label={$t(K + 'address', 'House, street and area')} value={v.address} onChangeText={address => set({ ...v, address })} multiline maxLength={240} /><Field label={$t(K + 'pin', 'PIN code')} value={v.pin} onChangeText={x => set({ ...v, pin: x.replace(/\D/g, '') })} keyboardType="number-pad" maxLength={6} /></Card>;
}

export function ShopParcelNew({ navigation, route }: any) {
  const again: Parcel | undefined = route?.params?.again, storeId: string | undefined = route?.params?.storeId, me = useSession(s => s.accounts.find(a => a.id === s.activeId)); const { toast, show } = useToast(), key = useRef(newKey()).current, turn = useRef(0);
  const [from, setFrom] = useState<Spot>(again?.from ?? { ...EMPTY, name: me?.name ?? '' }), [to, setTo] = useState<Spot>(again?.to ?? { ...EMPTY, name: String(route?.params?.toName ?? '').slice(0, 60) }), [size, setSize] = useState<Size>(again?.size ?? 'small'), [kg, setKg] = useState(again ? weight(again.grams) : ''), [fragile, setFragile] = useState(again?.fragile ?? false), [what, setWhat] = useState(again?.what ?? '');
  const [found, setFound] = useState<{ ways: Way[]; best: string | null; toCounter: Carry } | null>(null), [way, setWay] = useState<string | null>(null), [pickUp, setPickUp] = useState(false), [counter, setCounter] = useState(''), [counterPin, setCounterPin] = useState(''), [clean, setClean] = useState(false), [busy, setBusy] = useState(false);
  const sized = useSwitch('parcelSize'), [value, setValue] = useState('');
  const ask = (): Ask => ({ from: { ...from, phone: from.phone.trim() }, to: { ...to, phone: to.phone.trim() }, size, grams: grams(kg)!, fragile, what: what.trim(), ...(storeId ? { storeId } : {}) });
  const look = async () => { const m = missing({ from, to, what, weight: kg }); if (m) return show($t(K + 'need_' + m, NEED[m]), 'err'); if (busy) return; setBusy(true); const n = ++turn.current; try { const r = await call<NonNullable<typeof found>>('POST', '/shop/parcels/ways', ask()); if (n === turn.current) { setFound(r); setWay(r.best); setPickUp(false); } } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const w = found?.ways.find(x => x.id === way), courier = !!w && isCourier(w.id), price = !w ? null : courier ? (pickUp ? found!.toCounter.pricePaise : null) : w.pricePaise;
  const book = async () => {
    if (!w || busy) return; if (!clean) return show($t(K + 'clean_need', 'Say first that nothing forbidden is inside.'), 'err'); setBusy(true);
    try { const p = await call<Parcel>('POST', '/shop/parcels', { ...ask(), key, way: w.id, pricePaise: price, pickUp: courier && pickUp, counter: counter.trim(), counterPin: counterPin.trim(), allowed: true, ...(sized && +value > 0 ? { valuePaise: Math.round(+value * 100) } : {}) }); navigation.replace('ShopParcel', { id: p.id }); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  if (found) return <Screen><Header title={$t(K + 'compare', 'Compare')} sub={$t(K + 'compare_sub', '{n}, PIN code {p}').replace('{n}', weight(grams(kg)!)).replace('{p}', to.pin)} onBack={() => setFound(null)} />
    <Card style={gap}>{found.ways.map(x => <Row key={x.id} icon={isCourier(x.id) ? 'layers' : 'user'} title={x.name} sub={x.why ?? [x.days ? aboutDays(x.days) : isCourier(x.id) ? $t(K + 'days_unknown', 'Days not known') : $t(K + 'near', '{n} free near you').replace('{n}', String(x.free)), x.id === found.best ? $t(K + 'best', 'our choice') : ''].filter(Boolean).join(', ')}
      right={<View style={{ alignItems: 'flex-end', gap: 4 }}><Text style={T.h3}>{x.pricePaise == null ? (isCourier(x.id) ? $t(K + 'their_price', 'Their price') : '') : x.pricePaise ? rupeeText(x.pricePaise) : $t(K + 'free', 'Free')}</Text>{x.ready ? <Chip label={x.id === way ? $t(K + 'chosen', 'Chosen') : $t(K + 'choose', 'Choose')} active={x.id === way} onPress={() => { setWay(x.id); setPickUp(false); }} /> : null}</View>} />)}</Card>
    {courier ? <Card style={gap}><Text style={T.small}>{$t(K + 'cover', 'You pay them at their counter. Ask there about cover for loss.')}</Text>
      <Row icon="user" title={$t(K + 'pick_up', 'Pick it up from me')} sub={found.toCounter.ready ? $t(K + 'pick_up_sub', 'A LoopVib driver takes it to their counter. Pay the company first and put their label on.') : found.toCounter.why ?? ''} right={found.toCounter.ready ? <Toggle value={pickUp} onChange={setPickUp} label={$t(K + 'pick_up', 'Pick it up from me')} /> : undefined} />
      {pickUp ? <><Field label={$t(K + 'counter', 'Address of their counter')} value={counter} onChangeText={setCounter} maxLength={160} /><Field label={$t(K + 'pin', 'PIN code')} value={counterPin} onChangeText={v => setCounterPin(v.replace(/\D/g, ''))} keyboardType="number-pad" maxLength={6} /></> : null}</Card> : null}
    {w ? <Card style={gap}>{price ? <Text style={T.body}>{$t(K + 'pay', 'You pay {a} in cash when it is picked up.').replace('{a}', rupeeText(price))}</Text> : null}{!courier ? <Text style={T.small}>{$t(K + 'back_free', 'If nobody is there, it comes back to you. That costs nothing more.')}</Text> : null}
      <Row icon="shield" title={$t(K + 'clean', 'Nothing forbidden is inside')} sub={$t(K + 'clean_sub', 'No gas, fireworks, alcohol, medicine without a paper, animals, cash or gold.')} right={<Toggle value={clean} onChange={setClean} label={$t(K + 'clean', 'Nothing forbidden is inside')} />} /></Card> : <Card style={gap}><Text style={T.body}>{$t(K + 'no_way', 'No way is free right now. Try again later.')}</Text></Card>}
    <Btn title={busy ? $t(K + 'wait', 'One moment…') : courier && !pickUp ? $t(K + 'bring', 'I bring it there') : $t(K + 'book', 'Book')} disabled={busy || !w?.ready} onPress={book} />{toast}</Screen>;
  return <Screen><Header title={$t(K + 'new', 'Send a parcel')} /><SpotCard title={$t(K + 'from', 'From')} v={from} set={setFrom} /><SpotCard title={$t(K + 'to', 'To')} v={to} set={setTo} />
    <Card style={gap}><Text style={T.h3}>{$t(K + 'size', 'Size')}</Text><View style={[line, gap]}>{SIZES.map(([k, n]) => <Chip key={k} label={$t(K + 'size_' + k, n)} active={size === k} onPress={() => setSize(k)} />)}</View>
      <Field label={$t(K + 'weight', 'Weight, for example 800 g or 2 kg')} value={kg} onChangeText={setKg} maxLength={10} /><Field label={$t(K + 'what', 'What is inside')} value={what} onChangeText={setWhat} maxLength={80} />
      {sized ? <Field label={$t(K + 'value', 'What it is worth, in rupees (for a claim)')} value={value} onChangeText={v => setValue(v.replace(/\D/g, ''))} keyboardType="number-pad" maxLength={7} /> : null}
      <Row icon="shield" title={$t(K + 'fragile', 'Can break')} right={<Toggle value={fragile} onChange={setFragile} label={$t(K + 'fragile', 'Can break')} />} /></Card>
    <Btn title={busy ? $t(K + 'wait', 'One moment…') : $t(K + 'prices', 'See the ways')} disabled={busy} onPress={look} />{toast}</Screen>;
}

export function ShopParcel({ navigation, route }: any) {
  const id: string = route?.params?.id ?? '', url = `/shop/parcels/${encodeURIComponent(id)}`; const [p, setP] = useState<Parcel | null>(null), [err, setErr] = useState<string | null>(null), [n, setN] = useState(''), [busy, setBusy] = useState(false), [fix, setFix] = useState(false); const { toast, show } = useToast(); const returns = useSwitch('parcelReturns');
  const load = useCallback(() => { if (AppState.currentState === 'active') call<Parcel>('GET', url).then(v => { setP(v); setErr(null); }).catch(e => setErr(e?.message ?? 'Try again')); }, [url]); const over = !!p && ['got', 'back', 'cancelled'].includes(p.state);
  useEffect(() => { setP(null); load(); }, [load]); useEffect(() => { if (over) return; const t = setInterval(load, 20_000); return () => clearInterval(t); }, [load, over]);
  const title = $t(K + 'one', 'Parcel'); if (!p) return <Screen><Header title={title} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  const act = async (path: string, body: object = {}) => { if (busy) return; setBusy(true); try { setP(await call<Parcel>('POST', `${url}/${path}`, body)); setFix(false); setN(''); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const moving = p.job && ['open', 'taken', 'picked', 'at_door', 'going_back'].includes(p.job.state), number = p.canSend && !moving && (!p.number || fix);
  return <Screen><Header title={title} sub={p.name} />
    <Card style={gap}><Text style={T.h2} accessibilityLiveRegion="polite">{$t(K + 'state_' + p.state, STATE[p.state])}</Text><Text style={T.small}>{[p.to ? $t(K + 'to_name', 'To {n}').replace('{n}', p.to.name) : '', weight(p.grams), p.what, p.fragile ? $t(K + 'fragile', 'Can break') : ''].filter(Boolean).join(', ')}</Text>
      {p.state === 'booked' && p.job?.state === 'open' ? <Text style={T.small}>{$t(K + 'looking', 'We are asking the drivers near you.')}</Text> : null}{p.state === 'sent' && p.days ? <Text style={T.small}>{$t(K + 'about', 'It takes about {d}.').replace('{d}', aboutDays(p.days))}</Text> : null}
      {p.pricePaise ? <Row icon="cash" title={$t(K + 'cash', 'Cash at pick up')} right={<Text style={T.h3}>{rupeeText(p.pricePaise)}</Text>} /> : null}{p.number ? <Row icon="layers" title={p.number} sub={p.name} /> : null}
      <View style={line}>{moving && !p.courier ? <Btn small title={$t(K + 'where', 'Where it is, and the code')} onPress={() => navigation.navigate('ShopTrack', { id: p.id })} /> : null}{p.page ? <Btn small title={$t(K + 'their_page', 'See where it is')} onPress={() => openLink(p.page)} /> : null}{p.number && p.canSend && !fix ? <Btn small kind="ghost" title={$t(K + 'fix', 'The number is wrong')} onPress={() => setFix(true)} /> : null}</View>
      {moving && !p.courier ? <Text style={[T.small, { marginTop: S.xs }]}>{$t(K + 'code_note', 'Tell the code only to the person who gets it.')}</Text> : null}</Card>
    {number ? <Card style={gap}><Text style={T.h3}>{$t(K + 'slip', 'Handed over?')}</Text><Field label={$t(K + 'number', 'Number on the slip')} value={n} onChangeText={setN} autoCapitalize="characters" maxLength={40} /><Btn small title={$t(K + 'save', 'Save')} disabled={busy || n.trim().length < 4} onPress={() => act('sent', { number: n })} /></Card> : null}
    {p.pickCode ? <Card style={gap}><Text style={T.h3}>{$t(K + 'pick_code', 'Pick-up code')}</Text><Text style={T.h1} accessibilityLabel={p.pickCode.split('').join(' ')}>{p.pickCode}</Text><Text style={T.small}>{$t(K + 'pick_code_sub', 'Say it to the driver when they take the parcel.')}</Text></Card> : null}
    {p.proof?.length ? <Card style={gap}>{p.proof.map((x, i) => <Row key={i} icon="camera" title={x.stage === 'pick' ? $t(K + 'proof_pick', 'Picked up') : $t(K + 'proof_drop', 'Handed over')} sub={[x.takenBy, when(x.at)].filter(Boolean).join(', ')} />)}</Card> : null}
    {p.canAgain2 ? <Card style={gap}><Text style={T.h3}>{$t(K + 'try_again', 'Nobody took it. Try again?')}</Text><View style={line}>{[1, 2, 3].map(d => <Chip key={d} label={d === 1 ? $t(K + 'tomorrow', 'Tomorrow') : $t(K + 'in_days', 'In {n} days').replace('{n}', String(d))} onPress={() => act('again', { day: d })} />)}</View></Card> : null}
    {p.claim ? <Card style={gap}><Row icon="shield" title={$t(K + 'claim_' + p.claim.state, p.claim.state === 'open' ? 'Claim sent, LoopVib checks it' : p.claim.state === 'yes' ? 'Claim accepted' : 'Claim not accepted')} sub={[p.claim.paise ? rupeeText(p.claim.paise) : '', p.claim.answer].filter(Boolean).join(', ')} /></Card>
      : !p.courier && (p.state === 'got' || p.state === 'way') && returns ? <Btn kind="ghost" style={gap} title={p.state === 'got' ? $t(K + 'claim_broken', 'It arrived broken') : $t(K + 'claim_lost', 'It is lost')} disabled={busy} onPress={() => act('claim', { what: p.state === 'got' ? 'broken' : 'lost' })} /> : null}
    {p.canGot ? <Btn style={gap} title={$t(K + 'arrived', 'It arrived')} disabled={busy} onPress={() => act('got')} /> : null}
    <Card style={gap}>{p.steps.map((s, i) => <Row key={i} icon="check" title={$t(K + 'state_' + s.to, STATE[s.to] ?? s.to)} sub={when(s.at)} />)}</Card>
    {p.canAgain ? <Btn style={gap} title={$t(K + 'again', 'Send again')} onPress={() => navigation.navigate('ShopParcelNew', { again: p })} /> : null}
    {p.canCancel ? <Btn kind="ghost" title={$t(K + 'cancel', 'Cancel it')} disabled={busy} onPress={async () => { if (await confirm({ title: $t(K + 'cancel_ask', 'Cancel this parcel?'), ok: $t(K + 'cancel', 'Cancel it'), cancel: $t(K + 'keep', 'Keep it'), destructive: true })) await act('cancel'); }} /> : null}{toast}</Screen>;
}
