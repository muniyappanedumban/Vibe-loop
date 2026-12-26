// Waiting room in front of a flash sale (features.fairQueue, OFF; owner yes 26 Dec 2026), for the buyer on the product page and for the store. Server: backend/app/fair_queue.py on top of shop_flash.py.
// Everybody who comes before the start has the same chance. The app shows a place in the line, never a number that moves by itself: every number here comes from the server.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Animated, AppState, Easing, Text, View } from 'react-native';
import { useIsFocused } from '@react-navigation/native';
import { call, online } from '../lib/api';
import { buzz } from '../lib/comfort';
import { t as $t, useSwitch } from '../lib/config';
import { clockTime, dateTime, inr, num } from '../lib/locale';
import { useReduceMotion } from '../lib/motion';
import { Btn, Card, Chip, Field, ToggleRow, useToast } from '../components/UI';
import { Head, Note, Page, Sure, useDo, useRead, wrap, wordsOf } from '../ideas/kit';
import { MissingParam } from '../components/RouteGuard';
import { DUR } from '../theme/motionTokens';
import { C, S, T, vfs } from '../theme/tokens';
import { CurtainDoor } from '../components/engines/live27/shop';
import { leftWords } from './Draw';
import { roomSay, type Room } from './roomRules';

const K = 'app.engines.Room.';
/** On the product page. `onTurn`: the price changed for this person, so the page reads the product again. */
export function RoomCard({ pid, onTurn, navigation }: { pid: string; onTurn: () => void; navigation?: any }) {
  const on = useSwitch('fairQueue'), flash = useSwitch('shopFlash'); return on && flash ? <Line key={pid} pid={pid} onTurn={onTurn} navigation={navigation} /> : null;
}
function Line({ pid, onTurn, navigation }: { pid: string; onTurn: () => void; navigation?: any }) {
  const p = `/shop/products/${encodeURIComponent(pid)}/room`, here = useIsFocused(), rm = useReduceMotion(); const { toast, show } = useToast(); const [r, setR] = useState<Room | null>(null), [busy, setBusy] = useState(false), [why, setWhy] = useState(false), [, tick] = useState(0); const was = useRef<string>(''), off = useRef(0);
  const take = useCallback((x: Room, at: number) => { off.current = x.now ? x.now - at : 0; setR(x); const s = x.open ? x.state : ''; if (was.current && was.current !== s && (s === 'turn' || was.current === 'turn')) { if (s === 'turn') buzz(); onTurn(); } was.current = s; }, [onTurn]);
  const look = useCallback(async () => { if (!online() || AppState.currentState !== 'active') return; try { const x = await call<Room>('GET', p); take(x, Date.now()); } catch { /* the page itself says when there is no network */ } }, [p, take]);
  useEffect(() => { if (here) void look(); }, [here, look]);
  // asked again as often as the server says; a page that is not in front does not ask at all
  useEffect(() => { if (!r?.open || !here) return; const t = setInterval(() => { void look(); }, Math.max(3, r.again) * 1000), s = setInterval(() => tick(x => x + 1), 1000); return () => { clearInterval(t); clearInterval(s); }; }, [r?.open, r?.again, here, look]);
  const act = async (how: 'POST' | 'DELETE') => { if (busy) return; setBusy(true); try { const x = await call<Room>(how, p); if (how === 'POST') take(x, Date.now()); else await look(); } catch (e) { show(wordsOf(e), 'err'); } finally { setBusy(false); } };
  if (!r?.open) return null; const now = Date.now() + off.current, s = roomSay(r, now); const left = (to: number) => leftWords(Math.max(0, to - now));
  const HEAD: Record<typeof s, string> = { soon: $t(K + 'soon', 'The waiting room opens at {t}').replace('{t}', clockTime(r.opens)), join: r.started ? $t(K + 'join_late', 'The sale is on') : $t(K + 'join', 'The sale starts in {t}').replace('{t}', left(r.from)), early: $t(K + 'early', 'You are in. It starts in {t}').replace('{t}', left(r.from)), line: r.ahead === 0 ? $t(K + 'next', 'You are next') : $t(K + 'ahead', '{n} people before you').replace('{n}', num(r.ahead ?? r.waiting)), mix: $t(K + 'mix', 'The line is being made…'), turn: $t(K + 'turn', 'It is your turn'), missed: $t(K + 'missed', 'Your turn is over'), done: $t(K + 'done', 'You had your turn. Enjoy it!'), over: $t(K + 'over', 'Everything is sold') };
  const WORDS: Record<typeof s, string> = { soon: $t(K + 'soon_w', 'Whoever comes before the start has the same chance. Being first by a second changes nothing.'), join: r.started ? $t(K + 'join_late_w', 'A few people at a time can buy at {p}. Stand in line for your turn.').replace('{p}', inr(r.price)) : $t(K + 'join_w', '{n} people wait already. The order is mixed at the start, so everybody has the same chance.').replace('{n}', num(r.waiting)), early: $t(K + 'early_w', 'At the start the order is mixed for everybody. You can close the app: we tell you when it is your turn.'), line: $t(K + 'line_w', 'You can close the app. We tell you when it is your turn.'), mix: '', turn: $t(K + 'turn_w', 'The sale price is yours for {t}. Tap Buy now.').replace('{t}', left(r.turnUntil ?? now)), missed: $t(K + 'missed_w', 'You can stand in line once more, at its end.'), done: '', over: $t(K + 'over_w', 'All pieces at the sale price are gone.') };
  return <Card style={{ gap: S.sm, borderWidth: 2, borderColor: s === 'turn' ? C.violet : C.line }}>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.md }}><Dots n={s === 'turn' ? 0 : r.ahead ?? r.waiting} mine={s === 'early' || s === 'line' || s === 'turn'} still={rm} /><View style={{ flex: 1, minWidth: 0 }}><Text accessibilityLiveRegion="polite" style={[T.h3, s === 'turn' && { color: C.violet, fontSize: vfs(19) }]}>{HEAD[s]}</Text>{WORDS[s] ? <Text style={T.small}>{WORDS[s]}</Text> : null}</View></View>
    {navigation && s !== 'over' && s !== 'done' ? <View style={wrap}><CurtainDoor id={pid} navigation={navigation} /></View> : null}
    {s === 'join' || s === 'missed' ? <Btn title={s === 'missed' ? $t(K + 'again', 'Stand in line again') : $t(K + 'stand', 'Stand in line')} disabled={busy} onPress={() => act('POST')} /> : null}
    {s === 'early' || s === 'line' ? <Btn small kind="ghost" title={$t(K + 'leave', 'Leave the line')} disabled={busy} onPress={() => act('DELETE')} style={{ alignSelf: 'flex-start' }} /> : null}
    {r.code ? <Btn small kind="ghost" title={why ? $t(K + 'why_less', 'Close') : $t(K + 'why', 'Why this line is fair')} onPress={() => setWhy(!why)} style={{ alignSelf: 'flex-start' }} /> : null}
    {why && r.code ? <><Note>{$t(K + 'why_1', 'Each account stands in the line once. The order of everybody who came early is mixed with a secret that was locked before. This code of it was shown from the beginning:')}</Note><Text selectable style={[T.small, { fontFamily: 'monospace', color: C.ink }]}>{r.code}</Text>{r.secret ? <><Note>{$t(K + 'why_2', 'And this is the secret. Anybody can check that it makes the code above:')}</Note><Text selectable style={[T.small, { fontFamily: 'monospace', color: C.ink }]}>{r.secret}</Text></> : null}</> : null}{toast}</Card>;
}
/** A little line of people; mine is the coloured one. It says the same as the words, so a screen reader leaves it out. */
function Dots({ n, mine, still }: { n: number; mine: boolean; still: boolean }) {
  const before = Math.min(3, n), t = useRef(new Animated.Value(0)).current; useEffect(() => { if (still) return; const a = Animated.loop(Animated.sequence([Animated.timing(t, { toValue: 1, duration: DUR.gentle, easing: Easing.inOut(Easing.quad), useNativeDriver: true }), Animated.timing(t, { toValue: 0, duration: DUR.gentle, easing: Easing.inOut(Easing.quad), useNativeDriver: true })])); a.start(); return () => a.stop(); }, [still]);
  const one = (c: string, up: boolean, i: number) => <Animated.View key={i} style={{ alignItems: 'center', transform: up ? [{ translateY: t.interpolate({ inputRange: [0, 1], outputRange: [0, -4] }) }] : [] }}><View style={{ width: 10, height: 10, borderRadius: 5, backgroundColor: c }} /><View style={{ width: 14, height: 14, borderTopLeftRadius: 7, borderTopRightRadius: 7, marginTop: 1, backgroundColor: c }} /></Animated.View>;
  return <View accessible={false} importantForAccessibility="no-hide-descendants" style={{ flexDirection: 'row', gap: 3, width: 66, justifyContent: 'flex-end' }}>{Array.from({ length: before }, (_, i) => one('#B9C3E3', false, i))}{mine ? one(C.violet, true, 9) : one('#D9DFF2', false, 9)}</View>;
}

// ---------------------------------------------------------------- the store's page: the flash sale and its waiting room
type Sale = { price: number; from: number; until: number; pieces: number; sold: number };
/** Route: ShopFlash { id (store), product, name? }. */
export function ShopFlash({ route, navigation }: any) {
  const id = String(route?.params?.id ?? ''), pid = String(route?.params?.product ?? ''); const at = `/shop/stores/${encodeURIComponent(id)}/products/${encodeURIComponent(pid)}`, room = useSwitch('fairQueue');
  const read = useRead<{ on: boolean; sale: Sale | null; live: boolean }>(id && pid ? `${at}/flash` : null), q = useRead<{ on: boolean; atOnce: number; minutes: number; waiting: number }>(id && pid && room ? `${at}/room` : null); const { run, busy, toast, show } = useDo(); const [ask, setAsk] = useState(false);
  const [price, setPrice] = useState(''), [pieces, setPieces] = useState('20'), [start, setStart] = useState(1), [long, setLong] = useState(60);
  if (!id || !pid) return <MissingParam navigation={navigation} what={$t(K + 'flash', 'Flash sale')} />;
  const sale = read.d?.sale && read.d.sale.until > Date.now() && read.d.sale.sold < read.d.sale.pieces ? read.d.sale : null; const hour = (h: number, day = 0) => { const x = new Date(); x.setDate(x.getDate() + day); x.setHours(h, 0, 0, 0); return x.getTime(); };
  const starts: [string, () => number][] = [[$t(K + 'now', 'Now'), () => Date.now()], [$t(K + 'in_hour', 'In one hour'), () => Date.now() + 3600_000], [$t(K + 'tonight', 'Today, 8 in the evening'), () => hour(20)], [$t(K + 'tomorrow', 'Tomorrow, 10 in the morning'), () => hour(10, 1)]];
  const paise = Math.round(Number(price.replace(',', '.')) * 100), many = Math.floor(Number(pieces)), good = paise >= 100 && many >= 1;
  const go = () => { const from = starts[start][1](); if (from < Date.now() - 60_000) return show($t(K + 'past', 'This time is over for today. Choose another start.'), 'err'); void run(() => call('PUT', `${at}/flash`, { price: paise, from, until: from + long * 60_000, pieces: many }), $t(K + 'started', 'The flash sale is set'), () => { void read.load(); void q.load(); }); };
  const set = (x: { on: boolean; atOnce: number; minutes: number }) => run(() => call<typeof x & { waiting: number }>('PUT', `${at}/room`, x), undefined, q.setD); const r = q.d;
  return <Page title={$t(K + 'flash', 'Flash sale')} sub={route?.params?.name} read={read} toast={toast}>{read.d && !read.d.on ? <Card><Text style={T.body}>{$t(K + 'not_open', 'Flash sales are not open for your store now.')}</Text></Card> : read.d ? <>
    {sale ? <Card style={{ gap: S.sm }}><Head>{read.d.live ? $t(K + 'runs', 'The sale is running') : $t(K + 'starts', 'It starts on {d}').replace('{d}', dateTime(sale.from))}</Head><Text style={T.body}>{$t(K + 'state', '{p} each, {s} of {n} sold. It ends on {d}.').replace('{p}', inr(sale.price)).replace('{s}', num(sale.sold)).replace('{n}', num(sale.pieces)).replace('{d}', dateTime(sale.until))}</Text>
        {ask ? <Sure words={$t(K + 'end_q', 'End this sale? The usual price comes back at once.')} yes={$t(K + 'end', 'End the sale')} busy={busy} onNo={() => setAsk(false)} onYes={() => run(() => call('PUT', `${at}/flash`, {}), undefined, () => { setAsk(false); void read.load(); void q.load(); })} /> : <Btn small kind="ghost" title={$t(K + 'end', 'End the sale')} onPress={() => setAsk(true)} style={{ alignSelf: 'flex-start' }} />}</Card>
      : <Card style={{ gap: S.md }}><Note>{$t(K + 'flash_w', 'Sell one product for less, for a short time and a set number of pieces. Orders keep the price they were made with.')}</Note>
        <Field label={$t(K + 'price', 'Sale price, ₹')} value={price} onChangeText={setPrice} keyboardType="decimal-pad" maxLength={9} /><Field label={$t(K + 'pieces', 'How many pieces?')} value={pieces} onChangeText={setPieces} keyboardType="number-pad" maxLength={6} />
        <Head>{$t(K + 'when', 'When does it start?')}</Head><View style={wrap}>{starts.map(([l], i) => <Chip key={l} label={l} active={start === i} onPress={() => setStart(i)} />)}</View>
        <Head>{$t(K + 'long', 'How long?')}</Head><View style={wrap}>{([[30, $t(K + 'm30', '30 minutes')], [60, $t(K + 'h1', '1 hour')], [180, $t(K + 'h3', '3 hours')], [1440, $t(K + 'd1', '1 day')]] as [number, string][]).map(([v, l]) => <Chip key={v} label={l} active={long === v} onPress={() => setLong(v)} />)}</View>
        <Btn title={$t(K + 'set', 'Set the sale')} disabled={busy || !good} onPress={go} /></Card>}
    {room && r ? <Card style={{ gap: S.sm }}><ToggleRow label={$t(K + 'room', 'Waiting room')} value={r.on} onChange={on => set({ on, atOnce: r.atOnce, minutes: r.minutes })} /><Note>{$t(K + 'room_w', 'For a sale with many visitors. A few people at a time get their turn to buy, everybody who came early has the same chance, and one account gets one place. Set it before the sale starts.')}</Note>
      {r.on ? <><Head>{$t(K + 'at_once', 'People at the same time')}</Head><View style={wrap}>{[5, 20, 50, 200].map(v => <Chip key={v} label={num(v)} active={r.atOnce === v} onPress={() => set({ on: true, atOnce: v, minutes: r.minutes })} />)}</View><Head>{$t(K + 'each', 'Minutes for each turn')}</Head><View style={wrap}>{[3, 5, 10].map(v => <Chip key={v} label={num(v)} active={r.minutes === v} onPress={() => set({ on: true, atOnce: r.atOnce, minutes: v })} />)}</View>{r.waiting ? <Note>{$t(K + 'wait_n', '{n} people stand in line now').replace('{n}', num(r.waiting))}</Note> : null}</> : null}</Card> : null}</> : null}</Page>;
}
