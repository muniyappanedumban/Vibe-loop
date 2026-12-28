// Owner audit 20 Dec (vl5): weighed lines, best-before dates. Each behind its own switch, OFF: nothing shows while it is off.
// Server: backend/app/shop_gap20.py.
import { rupees } from '../lib/locale';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { Btn, Field } from '../components/UI';
import { FieldRow } from '../components/FieldRow';
import { call } from '../lib/api';
import { showIsoDate, toIsoDate } from '../lib/whenField';
import { t as $t, useSwitch } from '../lib/config';
import { C, S, T } from '../theme/tokens';

const K = 'app.shop.g20.';

/** The store's side, under a line of an order not yet packed: weigh a loose product. Less than ordered: the difference goes back. */
export function LineWeigh({ sid, part, line, state }: { sid: string; part: string; line: string; state: string }) {
  const on = useSwitch('shopWeighed'); const [g, setG] = useState(''); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  if (!on || !['placed', 'accepted'].includes(state)) return null;
  if (msg) return <Text style={[T.small, { color: C.inkSoft }]}>{msg}</Text>;
  const send = () => { setBusy(true); call<{ grams: number; ordered: number; back: number }>('POST', `/shop/stores/${sid}/parts/${part}/lines/${line}/weighed`, { grams: Number(g) })
    .then(r => setMsg(r.back ? $t(K + 'back', 'Weighed {g} g of {o} g: {m} goes back to the buyer').replace('{g}', String(r.grams)).replace('{o}', String(r.ordered)).replace('{m}', rupees(r.back))
      : $t(K + 'same', 'Weighed {g} g: the price stays').replace('{g}', String(r.grams)))).catch(e => setMsg(e?.message ?? null)).finally(() => setBusy(false)); };
  return <FieldRow style={{ gap: S.sm, marginTop: 4 }}>
    <View style={{ flex: 1 }}><Field label={$t(K + 'grams', 'Weighed, grams')} value={g} onChangeText={setG} keyboardType="number-pad" maxLength={8} /></View>
    <Btn small kind="ghost" title={busy ? $t(K + 'saving', 'Saving…') : $t(K + 'weigh', 'Save weight')} disabled={busy || !(Number(g) > 0)} onPress={send} />
  </FieldRow>;
}

/** The store's product page: the best-before date. */
export function BestBeforeEdit({ sid, pid }: { sid: string; pid: string }) {
  const on = useSwitch('shopBestBefore'); const [d, setD] = useState(''); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  if (!on) return null;
  const save = () => { setBusy(true); call('PUT', `/shop/stores/${sid}/products/${pid}/best-before`, { date: d.trim() ? toIsoDate(d.trim()) ?? d.trim() : '' }).then(() => setMsg($t(K + 'saved', 'Saved'))).catch(e => setMsg(e?.message ?? null)).finally(() => setBusy(false)); };
  return <View style={{ marginTop: S.md }}>
    <Field label={$t(K + 'bb', 'Best before (DD-MM-YYYY)')} value={d} onChangeText={setD} maxLength={10} />
    <Btn small kind="ghost" title={busy ? $t(K + 'saving', 'Saving…') : $t(K + 'bb_save', 'Save the date')} disabled={busy} onPress={save} style={{ marginTop: S.sm }} />
    {msg ? <Text style={T.small}>{msg}</Text> : null}
  </View>;
}

/** The buyer's product page: the date, and a short-date sign. */
export function BestBeforeLine({ pid }: { pid: string }) {
  const on = useSwitch('shopBestBefore'); const [b, setB] = useState<{ date: string | null; short?: boolean } | null>(null); const [err, setErr] = useState<string | null>(null);
  useEffect(() => { if (on) call<{ on: boolean; date: string | null; short?: boolean }>('GET', `/shop/products/${pid}/best-before`).then(r => setB(r.on ? r : null)).catch(e => setErr(e?.message ?? $t(K + 'bb_failed', 'Could not load the best-before date'))); }, [on, pid]);
  if (!on) return null;
  if (err) return <Text style={[T.small, { color: C.inkSoft, marginTop: S.xs }]}>{err}</Text>;
  if (!b?.date) return null;
  return <Text style={[T.small, { color: b.short ? C.danger : C.inkSoft, marginTop: S.xs }]}>
    {(b.short ? $t(K + 'short', 'Short date: best before {d}') : $t(K + 'bb_line', 'Best before {d}')).replace('{d}', showIsoDate(b.date))}</Text>;
}
