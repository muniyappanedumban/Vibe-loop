// Gap part 9 quickStore (features.quickStore, OFF): a line the store can't find, and the swap the buyer answers. Server: backend/app/shop_quick.py.
// A swap is only at the same or a higher list price, for the price already paid; a no or "leave it out" goes to money back through LoopVib staff.
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { Btn, Field } from '../components/UI';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { C, S, T } from '../theme/tokens';

export type Miss = Record<string, { gone?: boolean; swap?: { id: string; name: string; state: 'asked' | 'yes' | 'no' } }>;
const say = (m: Miss[string] | undefined) => !m ? null : m.swap?.state === 'asked' ? $t('app.shop.miss.asked', 'Offered: {n}, waiting for the buyer').replace('{n}', m.swap.name)
  : m.swap?.state === 'yes' ? $t('app.shop.miss.yes', 'Swapped for {n}').replace('{n}', m.swap.name) : $t('app.shop.miss.gone', 'Not there: the money for it comes back');

/** The store's side, under one line of an accepted order. */
export function LineMissing({ sid, part, line, state, ifMissing, missing, onDone }: { sid: string; part: string; line: string; state: string; ifMissing?: string | null; missing?: Miss; onDone: () => void }) {
  const on = useSwitch('quickStore'); const [open, setOpen] = useState(false); const [q, setQ] = useState(''); const [found, setFound] = useState<{ id: string; name: string; price: number | null }[]>([]); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  if (!on) return null; const m = missing?.[line];
  if (m) return <Text style={[T.small, { color: C.inkSoft }]}>{say(m)}</Text>;
  if (state !== 'accepted') return null;
  const send = (swapId?: string) => { if (busy) return; setBusy(true); setErr(null); call('POST', `/shop/stores/${sid}/orders/${part}/lines/${line}/missing`, swapId ? { swapId } : {}).then(onDone).catch(e => setErr(e?.message ?? null)).finally(() => setBusy(false)); };
  const look = (t: string) => { setQ(t); if (t.trim().length > 1) call<{ items: { id: string; name: string; price: number | null }[] }>('GET', `/shop/stores/${sid}/products?state=live&q=${encodeURIComponent(t.trim())}`).then(r => setFound(r.items.slice(0, 6))).catch(() => setFound([])); };
  return <View style={{ marginTop: 4 }}>
    {!open ? <Btn small kind="ghost" title={busy ? '…' : $t('app.shop.miss.not_there', 'Not there')} disabled={busy} onPress={() => (ifMissing === 'similar' ? setOpen(true) : send())} /> : <>
      <Field label={$t('app.shop.miss.find', 'Offer something similar (same price or dearer)')} value={q} onChangeText={look} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>{found.map(f => <Btn key={f.id} small kind="ghost" title={f.name} disabled={busy} onPress={() => send(f.id)} />)}
        <Btn small kind="ghost" title={$t('app.shop.miss.none', 'Nothing similar')} disabled={busy} onPress={() => send()} /></View></>}
    {err ? <Text style={[T.small, { color: C.danger }]}>{err}</Text> : null}</View>;
}

/** The buyer's side: a swap to answer, or what happened to a line. */
export function SwapAnswer({ part, line, missing, onDone }: { part: string; line: string; missing?: Miss; onDone: () => void }) {
  const m = missing?.[line]; const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); if (!m) return null;
  const answer = (a: 'yes' | 'no') => { if (busy) return; setBusy(true); setErr(null); call('POST', `/shop/parts/${part}/lines/${line}/swap/${a}`).then(onDone).catch(e => setErr(e?.message ?? null)).finally(() => setBusy(false)); };
  if (m.swap?.state !== 'asked') return <Text style={[T.small, { color: C.inkSoft }]}>{m.swap?.state === 'yes' ? $t('app.shop.miss.you_yes', 'Swapped for {n}').replace('{n}', m.swap.name) : $t('app.shop.miss.you_gone', 'The store didn\u2019t have it; the money for it comes back')}</Text>;
  return <View style={{ marginTop: 4 }}><Text style={T.small}>{$t('app.shop.miss.offer', 'Not there. The store offers {n} for the price you paid.').replace('{n}', m.swap.name)}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: 4 }}><Btn small title={$t('app.shop.miss.ok', 'OK, swap')} disabled={busy} onPress={() => answer('yes')} /><Btn small kind="ghost" title={$t('app.shop.miss.no', 'No, money back')} disabled={busy} onPress={() => answer('no')} /></View>
    {err ? <Text style={[T.small, { color: C.danger }]}>{err}</Text> : null}</View>;
}
