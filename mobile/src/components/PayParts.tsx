// Pay in parts (payParts, OFF): the offer under a price, and on the payment page what is paid, what is open, the next part and the way to end it. Nothing is taken by itself. Server: pay_parts.py.
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { t as $t, useConfig } from '../lib/config';
import { call, online } from '../lib/api';
import { date, rupees } from '../lib/locale';
import { sayWith } from '../lib/sayWith';
import { usePayShown, type PayKind } from '../lib/payShown';
import { isOffer, isParts, partState, type Offer, type Part, type Parts } from '../lib/payParts';
import { checkout } from '../screens/Money2';
import { Btn, Card } from './UI';

const K = 'app.components.PayParts.'; type Show = (m: string, k?: 'ok' | 'err') => void;
const Line = ({ p, word, strong }: { p: Part; word: string; strong?: boolean }) => <View accessible style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', gap: 8, paddingVertical: 4 }}><Text style={[T.body, strong && { fontWeight: '700' }]}>{rupees(p.amount)}</Text><Text style={[T.small, { flexShrink: 1, textAlign: 'right' }]}>{word}</Text></View>;

export function PartsOffer({ kind, amount, path, body, show, done }: { kind: PayKind; amount: number; path: string; body: object; show: Show; done?: () => unknown }) {
  const on = useConfig(x => (x.cfg.features as any).payParts === true), shown = usePayShown(kind); const [d, setD] = useState<Offer | null>(null); const [open, setOpen] = useState(false); const [busy, setBusy] = useState(false); const going = useRef(false);
  useEffect(() => { let live = true; setD(null); if (on && shown && amount >= 100 && online()) call<any>('GET', `/money/parts?kind=${kind}&amount=${amount}`).then(r => { if (live && isOffer(r)) setD(r); }).catch(() => {}); return () => { live = false; }; }, [on, shown, kind, amount]);
  if (!on || !shown || !d) return null;
  const go = async () => { if (going.current) return; going.current = true; setBusy(true); try { await checkout(path, body, show, { 'X-Pay-Parts': '1' }); await done?.(); } finally { going.current = false; setBusy(false); } };
  return !open ? <Btn small kind="ghost" style={{ marginTop: S.sm }} title={sayWith($t(K + 'or', 'Or pay in {x} parts'), d.parts.length)} onPress={() => setOpen(true)} /> : <Card style={{ marginTop: S.sm }}>
    <Text style={T.h3}>{sayWith($t(K + 'in', 'In {x} parts'), d.parts.length)}</Text>
    {d.parts.map(p => <Line key={p.n} p={p} word={p.n === 1 ? $t(K + 'today', 'today') : date(p.due)} />)}
    <Text style={[T.small, { marginVertical: 8 }]}>{$t(K + 'rule', 'No extra cost. You begin each part yourself, nothing is taken by itself. What you buy opens when all parts are paid.')} {sayWith($t(K + 'wait', 'If a part is more than {x} days late, the order ends and you get all your money back.'), d.wait)}</Text>
    <Btn disabled={busy} title={sayWith($t(K + 'begin', 'Pay {x} now'), rupees(d.parts[0].amount))} onPress={() => void go()} /><Btn small kind="ghost" style={{ marginTop: S.sm }} title={$t('app.components.PlanPause.no', 'Not now')} onPress={() => setOpen(false)} /></Card>;
}

export function PartsCard({ parts, show, onDone }: { parts: unknown; show: Show; onDone: () => unknown }) {
  const [sure, setSure] = useState(false); const [busy, setBusy] = useState(false); const going = useRef(false);
  if (!isParts(parts)) return null; const x: Parts = parts;
  const word = (p: Part) => ({ paid: `${$t(K + 'paid', 'Paid')}, ${date(p.paidAt ?? p.due)}`, late: $t(K + 'late', 'Late'), next: sayWith($t(K + 'by', 'by {x}'), date(p.due)), later: sayWith($t(K + 'by', 'by {x}'), date(p.due)), none: $t(K + 'none', 'Not paid') })[partState(p, x)];
  const run = async (f: () => Promise<unknown>) => { if (going.current) return; going.current = true; setBusy(true); try { await f(); setSure(false); await onDone(); } catch (e: any) { show(e?.message ?? '', 'err'); } finally { going.current = false; setBusy(false); } };
  const at = `/me/orders/${encodeURIComponent(x.id)}/parts`;
  return <Card style={{ marginTop: 12 }}>
    <Text style={T.h3} accessibilityRole="header">{x.state === 'done' ? $t(K + 'all', 'All parts are paid') : x.state === 'ended' ? $t(K + 'ended', 'This order has ended') : sayWith($t(K + 'sofar', '{y} of {x} paid'), rupees(x.total), rupees(x.paid))}</Text>
    {x.parts.map(p => <Line key={p.n} p={p} word={word(p)} strong={x.next?.n === p.n} />)}
    {x.state === 'ended' && x.paid ? <Text style={[T.small, { marginTop: 4 }]}>{$t(K + 'back', 'All you paid goes back to you. We tell you when it is sent.')}</Text> : null}
    {x.next ? <><Text style={[T.small, { marginVertical: 8 }]}>{sayWith($t(K + 'ends', 'Not paid by {x}: the order ends and all you paid goes back to you.'), date(x.next.endsAt))}</Text>
      <Btn disabled={busy} title={sayWith($t(K + 'begin', 'Pay {x} now'), rupees(x.next.amount))} onPress={() => void run(() => checkout(`${at}/pay`, {}, show))} /></> : null}
    {x.canStop ? sure ? <View style={{ marginTop: S.sm, gap: S.sm }}><Text style={T.body}>{$t(K + 'sure', 'End this order? You get back all you paid. It can’t be started again, but you can buy anew.')}</Text>
      <Btn kind="danger" disabled={busy} title={$t(K + 'yes', 'Yes, end it')} onPress={() => void run(() => call('POST', `${at}/stop`))} /><Btn kind="ghost" title={$t(K + 'keep', 'Keep it')} onPress={() => setSure(false)} /></View>
      : <Btn small kind="ghost" style={{ marginTop: S.sm }} title={$t(K + 'stop', 'End it and get my money back')} onPress={() => setSure(true)} /> : null}</Card>;
}
