// Live bids (shopBids, OFF): one thing goes to the person who offers the most. The card on the product page, the list, and the store's page. Server: backend/app/shop_bids.py.
// No money moves here. Every price comes from the server; the ring only counts the time between two looks.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AppState, Pressable, Text, View } from 'react-native';
import Svg, { Circle } from 'react-native-svg';
import { useIsFocused } from '@react-navigation/native';
import { Btn, Card, Chip, Field, Header, Screen, Section, useToast } from '../components/UI';
import { MissingParam } from '../components/RouteGuard';
import { Head, Note, Page, Sure, useDo, useRead, wrap } from '../ideas/kit';
import { call, online } from '../lib/api';
import { buzz } from '../lib/comfort';
import { t as $t, useSwitch } from '../lib/config';
import { dateTime, inr, num } from '../lib/locale';
import { C, R, S, T, vfs } from '../theme/tokens';
import { Off, Pic, Wait, failed, useLoad } from './storeKit';
import { bidSay, clockLeft, keepsBuy, limitOf, partLeft, type Bid, type BidRow } from './bidRules';

const K = 'app.shop.bids.';
const when = (t: number) => dateTime(new Date(t), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
/** The time as a ring. The words beside it say the same, so a screen reader leaves it out. */
function TimeRing({ part, text, late, size = 84 }: { part: number; text: string; late: boolean; size?: number }) {
  const w = 7, r = (size - w) / 2, round = 2 * Math.PI * r;
  return <View accessible={false} importantForAccessibility="no-hide-descendants" style={{ width: size, height: size, alignItems: 'center', justifyContent: 'center' }}><Svg width={size} height={size} style={{ position: 'absolute' }}><Circle cx={size / 2} cy={size / 2} r={r} stroke={C.line} strokeWidth={w} fill="none" /><Circle cx={size / 2} cy={size / 2} r={r} stroke={late ? C.danger : C.violet} strokeWidth={w} fill="none" strokeLinecap="round" strokeDasharray={`${round * part} ${round}`} transform={`rotate(-90 ${size / 2} ${size / 2})`} /></Svg><Text maxFontSizeMultiplier={1.2} style={{ color: C.ink, fontWeight: '700', fontSize: vfs(14), fontVariant: ['tabular-nums'] }}>{text}</Text></View>;
}
const HEAD = (b: Bid, now: number): string => ({ soon: $t(K + 'soon', 'The bidding starts on {t}').replace('{t}', when(b.from)), first: $t(K + 'first', 'You are first'), out: $t(K + 'out', 'Somebody offers more'), join: $t(K + 'join', 'What would you pay?'), yours: $t(K + 'yours', 'It is yours'), mine: $t(K + 'mine_done', 'You won it and ordered it'), other: $t(K + 'other', 'Somebody else won it'), sold: $t(K + 'sold', 'Somebody else won it'), none: $t(K + 'none', 'Nobody offered a price'), over: $t(K + 'over', 'The bidding is over') })[bidSay(b, now)];

/** On the product page. `onChange`: the price is another one for this person now; `onKept`: the usual price and buy buttons make room. */
export function BidCard({ pid, onChange, onKept }: { pid: string; onChange: () => void; onKept: (yes: boolean) => void }) { const on = useSwitch('shopBids'); return on ? <Live key={pid} pid={pid} onChange={onChange} onKept={onKept} /> : null; }
function Live({ pid, onChange, onKept }: { pid: string; onChange: () => void; onKept: (yes: boolean) => void }) {
  const p = `/shop/products/${encodeURIComponent(pid)}/bid`, here = useIsFocused(), { toast, show } = useToast(); const [b, setB] = useState<Bid | null>(null), [busy, setBusy] = useState(false), [most, setMost] = useState(''), [, tick] = useState(0); const off = useRef(0), was = useRef('');
  const take = useCallback((x: Bid) => { off.current = x.now - Date.now(); setB(x); const s = x.open ? `${x.state}:${x.mine}` : ''; if (was.current && was.current !== s) { if (x.state === 'won' && x.mine === 'first') buzz(); if (x.state !== 'open') onChange(); } was.current = s; }, [onChange]);
  const look = useCallback(async () => { if (!online() || AppState.currentState !== 'active') return; try { take(await call<Bid>('GET', p)); } catch { /* the page itself says when there is no network */ } }, [p, take]);
  useEffect(() => { if (here) void look(); }, [here, look]); const live = !!b?.open && (b.state === 'open' || b.state === 'won');
  // asked as often as the server says; a page that is not in front does not ask at all
  useEffect(() => { if (!live || !here) return; const a = setInterval(() => { void look(); }, Math.max(2, b!.again) * 1000), s = setInterval(() => tick(x => x + 1), 1000); return () => { clearInterval(a); clearInterval(s); }; }, [live, b?.again, here, look]);
  const now = Date.now() + off.current, kept = keepsBuy(b, now); useEffect(() => { onKept(kept); }, [kept, onKept]);
  if (!b?.open) return null; const s = bidSay(b, now), left = b.until - now, limit = limitOf(most, b.mine === 'first' ? (b.most ?? b.next) : b.next); const can = !b.seller && (s === 'first' || s === 'out' || s === 'join');
  const send = async (paise: number) => { if (busy) return; setBusy(true); try { const x = await call<Bid>('POST', p, { most: paise }); take(x); setMost(''); show(x.mine === 'first' ? $t(K + 'sent', 'You are first') : $t(K + 'sent_out', 'Somebody would pay more. Go higher if you want'), x.mine === 'first' ? 'ok' : 'err'); } catch (e) { show(failed(e), 'err'); void look(); } finally { setBusy(false); } };
  return <Card style={{ gap: S.md, marginTop: S.md, borderWidth: 2, borderColor: s === 'first' || s === 'yours' ? C.violet : C.line }}>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md }}>{b.state === 'open' && s !== 'soon' ? <TimeRing part={partLeft(b, now)} text={clockLeft(left)} late={left < b.moreS * 1000} /> : null}<View style={{ flex: 1, minWidth: 0 }}><Text accessibilityLiveRegion="polite" style={T.h3}>{HEAD(b, now)}</Text>
      <Text style={[T.h2, { fontVariant: ['tabular-nums'] }]}>{inr(b.price ?? b.start)}</Text><Text style={T.small}>{b.price == null ? $t(K + 'starts_at', 'It starts at this price') : b.people === 1 ? $t(K + 'people_1', '1 person bids') : $t(K + 'people', '{n} people bid').replace('{n}', num(b.people))}</Text></View></View>
    {s === 'yours' && b.payBy ? <Text style={T.body}>{$t(K + 'yours_w', 'Order it here until {t}. The price is kept for you.').replace('{t}', when(b.payBy))}</Text> : null}
    {b.most && s === 'first' ? <Text style={T.small}>{$t(K + 'my_most', 'You would pay up to {p}. Nobody else sees this.').replace('{p}', inr(b.most))}</Text> : null}
    {can ? <>{s !== 'first' ? <Btn title={$t(K + 'bid', 'Bid {p}').replace('{p}', inr(b.next))} disabled={busy} onPress={() => send(b.next)} /> : null}
      <Field label={$t(K + 'most', 'The most I would pay, ₹')} value={most} onChangeText={x => setMost(x.replace(/\D/g, '').slice(0, 8))} keyboardType="number-pad" />
      <Btn kind="ghost" title={s === 'first' ? $t(K + 'raise', 'Go higher') : $t(K + 'limit', 'Bid for me up to this')} disabled={busy || limit === null} onPress={() => limit !== null && send(limit)} /></> : null}
    {b.seller && b.state === 'open' ? <Text style={T.small}>{$t(K + 'seller', 'You work in this store, so you can only watch.')}</Text> : null}
    {b.state === 'open' ? <Text style={T.small}>{$t(K + 'rules', 'We bid for you one step at a time, never over your limit. A bid in the last {n} seconds gives everybody {n} more. Nothing is charged by a bid: if you win, you order it as usual.').split('{n}').join(num(b.moreS))}</Text> : null}{toast}</Card>;
}

/** Route: ShopBids. What runs now, and what I bid on. */
export function ShopBids({ navigation }: any) {
  const on = useSwitch('shopBids'), l = useLoad<{ items: BidRow[]; mine: BidRow[]; now: number }>(on ? () => call('GET', '/shop/bids') : null, [on]); const [, tick] = useState(0), seen = useRef(Date.now()); const title = $t(K + 'title', 'Live bids'); const load = l.load;
  useEffect(() => { seen.current = Date.now(); }, [l.v]); useEffect(() => navigation.addListener?.('focus', load), [load]);      // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (!on) return; const a = setInterval(() => tick(x => x + 1), 1000), b = setInterval(() => { if (AppState.currentState === 'active' && navigation.isFocused?.() !== false) load(); }, 20_000); return () => { clearInterval(a); clearInterval(b); }; }, [on, load]);      // eslint-disable-line react-hooks/exhaustive-deps
  if (!on) return <Off title={title} />; const v = l.v, now = v ? v.now + (Date.now() - seen.current) : 0;
  const row = (x: BidRow) => <Pressable key={x.id} accessibilityRole="button" accessibilityLabel={[x.name, inr(x.price ?? x.start), HEAD(x, now)].join(', ')} onPress={() => navigation.navigate('ShopProduct', { id: x.id })}><Card style={{ flexDirection: 'row', alignItems: 'center', gap: S.md, marginBottom: S.sm }}><Pic uri={x.picture} size={72} /><View style={{ flex: 1, minWidth: 0 }}><Text style={T.h3} numberOfLines={2}>{x.name}</Text><Text style={T.small} numberOfLines={1}>{x.store}</Text><Text style={[T.body, { fontWeight: '700' }]}>{inr(x.price ?? x.start)}</Text><Text style={T.small}>{HEAD(x, now)}</Text></View>{x.state === 'open' && now >= x.from ? <TimeRing part={partLeft(x, now)} text={clockLeft(x.until - now)} late={x.until - now < x.moreS * 1000} size={72} /> : null}</Card></Pressable>;
  return <Screen onRefresh={load}><Header title={title} sub={$t(K + 'sub', 'One thing goes to the person who offers the most')} /><Wait v={v} err={l.err} load={load} />{v ? <>
    {v.mine.length ? <Section title={$t(K + 'my_bids', 'My bids')}>{v.mine.map(row)}</Section> : null}
    <Section title={$t(K + 'now', 'Running now')}>{v.items.length ? v.items.map(row) : <Card><Text style={T.body}>{$t(K + 'empty', 'Nothing else is up for bids now. Look again later.')}</Text></Card>}</Section></> : null}</Screen>;
}

type Lot = { on: boolean; moreS: number; hours: number; lot: { start: number; step: number; from: number; until: number; state: NonNullable<Bid['state']>; n: number; payBy: number | null; price: number | null; ordered: boolean } | null };
/** Route: ShopBidSetup { id (store), product, name? }. */
export function ShopBidSetup({ route, navigation }: any) {
  const id = String(route?.params?.id ?? ''), pid = String(route?.params?.product ?? ''), at = `/shop/stores/${encodeURIComponent(id)}/products/${encodeURIComponent(pid)}/bid`; const read = useRead<Lot>(id && pid ? at : null), { run, busy, toast } = useDo(); const [start, setStart] = useState(''), [step, setStep] = useState(''), [long, setLong] = useState(60), [ask, setAsk] = useState(false); const title = $t(K + 'title', 'Live bids');
  if (!id || !pid) return <MissingParam navigation={navigation} what={title} />;
  const d = read.d, v = d?.lot, runs = v?.state === 'open' || (v?.state === 'won' && !v.ordered), from = limitOf(start, 100), by = limitOf(step, 100);
  const last = !v ? '' : v.state === 'open' ? (v.n ? (v.n === 1 ? $t(K + 'st_open_1', '1 person bids. It ends on {t}.') : $t(K + 'st_open', '{n} people bid. It ends on {t}.')) : $t(K + 'st_open_0', 'Nobody has bid yet. It ends on {t}.')).replace('{n}', num(v.n)).replace('{t}', when(v.until)) : v.state === 'won' && !v.ordered ? $t(K + 'st_won', 'The winner can order until {t}.').replace('{t}', when(v.payBy ?? v.until)) : v.state === 'won' || v.state === 'sold' ? $t(K + 'st_sold', 'The winner ordered it.') : v.state === 'unsold' ? $t(K + 'none', 'Nobody offered a price') : v.state === 'unpaid' ? $t(K + 'st_unpaid', 'The winner did not order. Your usual price counts again.') : $t(K + 'st_stopped', 'The bidding was stopped.');
  return <Page title={title} sub={route?.params?.name} read={read} toast={toast}>{d && !d.on && !runs ? <Card><Text style={T.body}>{$t(K + 'not_open', 'Live bids are not open for your store now.')}</Text></Card> : d ? <>
    {v ? <Card style={{ gap: S.sm }}><Text style={T.h2}>{inr(v.price ?? v.start)}</Text><Text style={T.body}>{last}</Text>{v.state === 'open' && !v.n ? ask ? <Sure words={$t(K + 'back_q', 'Take it back? The usual price counts at once.')} yes={$t(K + 'back', 'Take it back')} busy={busy} onNo={() => setAsk(false)} onYes={() => run(() => call<Lot>('PUT', at, {}), undefined, x => { read.setD(x); setAsk(false); })} /> : <Btn small kind="ghost" title={$t(K + 'back', 'Take it back')} onPress={() => setAsk(true)} style={{ alignSelf: 'flex-start' }} /> : null}</Card> : null}
    {!runs ? <Card style={{ gap: S.md }}><Note>{$t(K + 'set_w', 'One piece goes to the person who offers the most. While it runs, nobody can buy this product at the usual price. The winner has {h} hours to order it. You and your people can’t bid.').replace('{h}', num(d.hours))}</Note>
      <Field label={$t(K + 'f_start', 'It starts at, ₹')} value={start} onChangeText={x => setStart(x.replace(/\D/g, '').slice(0, 8))} keyboardType="number-pad" /><Field label={$t(K + 'f_step', 'One step, ₹')} value={step} onChangeText={x => setStep(x.replace(/\D/g, '').slice(0, 7))} keyboardType="number-pad" />
      <Head>{$t(K + 'long', 'How long?')}</Head><View style={wrap}>{([[10, $t(K + 'm10', '10 minutes')], [60, $t(K + 'h1', '1 hour')], [1440, $t(K + 'd1', '1 day')], [4320, $t(K + 'd3', '3 days')]] as [number, string][]).map(([n, w]) => <Chip key={n} label={w} active={long === n} onPress={() => setLong(n)} />)}</View>
      <Btn title={$t(K + 'begin', 'Start the bidding')} disabled={busy || from === null || by === null} onPress={() => run(() => call<Lot>('PUT', at, { start: from, step: by, minutes: long }), $t(K + 'begun', 'The bidding runs'), read.setD)} /></Card> : null}</> : null}</Page>;
}
