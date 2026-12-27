// "Came from": the first door of a buyer, one question after an order, and the word on the store's order (server: shop_doors.py; leadDoors OFF).
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { Card, Chip, useToast } from '../components/UI';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { S, T } from '../theme/tokens';
import { failed, wrap } from './storeKit';
import { ASKED, doorOf, type Door } from './growRules';

const K = 'app.shop.from.'; const enc = encodeURIComponent;
export const doorWord = (d: Door): string => ({ shop: $t(K + 'shop', 'Found it in the LoopVib shop'), chat: $t(K + 'chat', 'From a chat'), group: $t(K + 'group', 'From a Hood or a group'), post: $t(K + 'post', 'From a post or video'), qr: $t(K + 'qr', 'Scanned a QR code'), web: $t(K + 'web', 'Opened a link'), company: $t(K + 'company', 'From the business page'),
  ad: $t(K + 'ad', 'Saw an ad'), friend: $t(K + 'friend', 'A friend told me'), passed: $t(K + 'passed', 'Walked past the store'), before: $t(K + 'before', 'Bought there before'), other: $t(K + 'other', 'Something else') }[d]);

/** A store or product was opened through a door. Told once for each page; the server keeps the first for 90 days. */
export function useCameFrom(store: string | null | undefined, door: unknown) {
  const on = useSwitch('leadDoors'), d = doorOf(door);
  useEffect(() => { if (on && store && d) call('POST', `/shop/stores/${enc(store)}/door`, { door: d }).catch(() => {}); }, [on, store, d]);      // it never stands in the way of the page
}

/** One question after an order, for each store once. "Rather not" is an answer too. */
export function AskFrom({ order }: { order: string }) {
  const on = useSwitch('leadDoors'); const [items, setItems] = useState<{ part: string; store: string }[]>([]), [busy, setBusy] = useState(false); const { toast, show } = useToast();
  useEffect(() => { let live = true; setItems([]); if (on && order && !order.startsWith('biz-')) call<{ items: { part: string; store: string }[] }>('GET', `/shop/orders/${enc(order)}/door`).then(r => { if (live) setItems(r.items); }).catch(() => {}); return () => { live = false; }; }, [on, order]);
  const x = items[0]; if (!x) return toast ?? null;
  const say = async (door: Door | null) => { if (busy) return; setBusy(true); try { await call('POST', `/shop/orders/${enc(order)}/parts/${enc(x.part)}/door`, { door }); setItems(l => l.slice(1)); if (door) show($t(K + 'thanks', 'Thank you')); } catch (e: any) { if (e?.status === 404) setItems(l => l.slice(1)); else show(failed(e), 'err'); } finally { setBusy(false); } };
  return <><Card style={{ marginBottom: S.md }}><Text style={T.h3}>{$t(K + 'ask', 'How did you find {s}?').replace('{s}', x.store)}</Text><Text style={T.small}>{$t(K + 'ask_sub', 'If you like to say. The store sees only this one answer.')}</Text>
    <View style={[wrap, { marginTop: S.sm }]}>{ASKED.map(d => <Chip key={d} label={doorWord(d)} onPress={() => say(d)} />)}<Chip label={$t(K + 'no', 'Rather not')} onPress={() => say(null)} /></View></Card>{toast}</>;
}

/** The store's side of one order. Nothing is shown when nothing is known. */
export function CameFromLine({ store, part }: { store: string; part: string }) {
  const on = useSwitch('leadDoors'); const [d, setD] = useState<Door | null>(null);
  useEffect(() => { let live = true; setD(null); if (on && store && part) call<{ door: string | null }>('GET', `/shop/stores/${enc(store)}/orders/${enc(part)}/door`).then(r => { if (live) setD(doorOf(r.door)); }).catch(() => {}); return () => { live = false; }; }, [on, store, part]);
  return d ? <Text style={[T.small, { marginBottom: S.sm }]}>{$t(K + 'came', 'Came from: {d}').replace('{d}', doorWord(d))}</Text> : null;
}
