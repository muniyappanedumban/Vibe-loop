// Part of an order taken out, and an order that comes in two packets (features.orderSplit, OFF). Server: backend/app/shop_order_split.py.
// What was cut or split is always shown; only new cuts and splits need the switch. The server decides what may still be changed and sends paid money back through the refunds page.
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { Btn, Card, Chip, Field } from '../components/UI';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { confirm } from '../lib/dialog';
import { date, inr } from '../lib/locale';
import { C, S, T } from '../theme/tokens';
import { failed, wrap } from './storeKit';

const K = 'app.shop.packets.'; const enc = encodeURIComponent; const gap = { marginTop: S.sm };
type Ship = { n: number; lines: { id: string; name: string; qty: number }[]; state: string; by?: number; why?: string };
export type Packets = { ships: Ship[]; cut: { name: string; qty: number; paise: number; by: string; why: string; at: number }[] };
type Part = { id: string; state: string; lines: { id: string; name: string; qty: number }[]; packets?: Packets };
const LATER = (s: string, by?: number) => (s === 'sent' ? $t(K + 'sent', 'On the way') : s === 'brought' ? $t(K + 'brought', 'It has come') : by ? $t(K + 'by', 'Comes by {d}').replace('{d}', date(by)) : $t(K + 'later', 'Comes later'));

function Seen({ p }: { p?: Packets }) {
  if (!p) return null; const two = p.ships[1];
  return <View style={gap}>{two ? <><Text style={T.h3}>{$t(K + 'two', 'Two packets')}</Text>
      {p.ships.map(s => <Text key={s.n} style={T.small}>{`${s.n}. ${s.lines.map(l => `${l.name} × ${l.qty}`).join(', ')}${s.n === 2 ? `. ${LATER(s.state, s.by)}` : ''}`}</Text>)}{two.why ? <Text style={T.small}>{two.why}</Text> : null}</> : null}
    {p.cut.map((c, i) => <Text key={i} style={T.small}>{[(c.by === 'S' ? $t(K + 'cut_store', 'Taken out by the store: {n}') : $t(K + 'cut_buyer', 'Taken out by the buyer: {n}')).replace('{n}', `${c.name} × ${c.qty}`), inr(c.paise), c.why].filter(Boolean).join(', ')}</Text>)}</View>;
}
function useSend(onDone: () => void) {
  const [busy, setBusy] = useState(false), [err, setErr] = useState<string | null>(null);
  return { busy, err, send: async (path: string, body: object, after?: () => void) => { if (busy) return; setBusy(true); setErr(null); try { await call('POST', path, body); after?.(); onDone(); } catch (e) { setErr(failed(e)); } finally { setBusy(false); } } };
}
const Bad = ({ t }: { t: string | null }) => (t ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{t}</Text> : null);

/** The buyer: what comes when, and a product taken out before the store packs it. */
export function BuyerPackets({ order, part, onDone }: { order: string; part: Part; onDone: () => void }) {
  const on = useSwitch('orderSplit'), [open, setOpen] = useState(false); const { busy, err, send } = useSend(onDone);
  const may = on && ['placed', 'accepted'].includes(part.state) && part.lines.reduce((n, l) => n + l.qty, 0) > 1; if (!may && !part.packets) return null;
  const out = async (l: Part['lines'][0]) => { if (await confirm({ title: $t(K + 'ask', 'Take one {n} out of the order?').replace('{n}', l.name), message: $t(K + 'ask_sub', 'If you paid already, that money comes back to you.') })) send(`/shop/orders/${enc(order)}/parts/${enc(part.id)}/lines/${enc(l.id)}/cancel`, { qty: 1 }); };
  return <View><Seen p={part.packets} />
    {may ? <View style={[wrap, gap]}>{open ? part.lines.filter(l => l.qty > 0).map(l => <Chip key={l.id} icon="close" label={`${l.name} × ${l.qty}`} onPress={() => { if (!busy) out(l); }} />) : <Chip icon="close" label={$t(K + 'take_out', 'Take something out')} onPress={() => setOpen(true)} />}</View> : null}<Bad t={err} /></View>;
}

/** The store: send some products later, take one out, and say how far the second packet is. */
export function StorePackets({ sid, part, onDone }: { sid: string; part: Part; onDone: () => void }) {
  const on = useSwitch('orderSplit'), [pick, setPick] = useState<string[]>([]), [why, setWhy] = useState(''), [days, setDays] = useState('1'), [open, setOpen] = useState(false); const { busy, err, send } = useSend(onDone);
  const u = `/shop/stores/${enc(sid)}/parts/${enc(part.id)}`, two = part.packets?.ships[1], ls = part.lines.filter(l => l.qty > 0), n = Number(days);
  const canSplit = on && !two && ls.length > 1 && ['placed', 'accepted'].includes(part.state), canCut = on && ls.reduce((a, l) => a + l.qty, 0) > 1 && ['placed', 'accepted', 'packed'].includes(part.state); if (!canSplit && !canCut && !part.packets) return null;
  const clear = () => { setPick([]); setWhy(''); setOpen(false); }, said = why.trim().length > 2;
  return <Card style={{ marginTop: S.md }}><Seen p={part.packets} />
    {two && two.state !== 'brought' && !['refused', 'cancelled', 'came_back'].includes(part.state) ? <Btn small style={gap} disabled={busy} title={two.state === 'waiting' ? $t(K + 'do_sent', 'The second packet is on the way') : $t(K + 'do_brought', 'The buyer has the second packet')} onPress={() => send(`${u}/later`, { state: two.state === 'waiting' ? 'sent' : 'brought' })} /> : null}
    {(canSplit || canCut) && !open ? <Chip label={$t(K + 'change', 'Something isn’t here now')} onPress={() => setOpen(true)} /> : null}
    {(canSplit || canCut) && open ? <><Text style={[T.small, gap]}>{$t(K + 'which', 'Which products?')}</Text><View style={[wrap, gap]}>{ls.map(l => <Chip key={l.id} label={`${l.name} × ${l.qty}`} active={pick.includes(l.id)} onPress={() => setPick(x => (x.includes(l.id) ? x.filter(i => i !== l.id) : [...x, l.id]))} />)}</View>
      <Field label={$t(K + 'why', 'Why? The buyer reads it')} value={why} onChangeText={setWhy} maxLength={200} />
      {canSplit ? <Field label={$t(K + 'days', 'In how many days does it come? (1 to 30)')} value={days} onChangeText={setDays} keyboardType="number-pad" maxLength={2} /> : null}
      <View style={[wrap, gap]}>{canSplit ? <Btn small title={$t(K + 'send_later', 'Send these later')} disabled={busy || !said || !pick.length || pick.length >= ls.length || !(n >= 1 && n <= 30)} onPress={() => send(`${u}/split`, { lineIds: pick, why: why.trim(), days: n }, clear)} /> : null}
        {canCut ? <Btn small kind="ghost" title={$t(K + 'cut', 'Take one piece out, money back')} disabled={busy || !said || pick.length !== 1} onPress={() => send(`${u}/lines/${enc(pick[0])}/cancel`, { qty: 1, why: why.trim() }, clear)} /> : null}<Btn small kind="ghost" title={$t(K + 'close', 'Close')} onPress={clear} /></View></> : null}<Bad t={err} /></Card>;
}
