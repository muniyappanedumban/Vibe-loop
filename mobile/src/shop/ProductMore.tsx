// The store's side of one product, beside price and stock: choices of a dish and the hours it is made (shopMenu), a special edition (shopEditions). Both OFF; each part is drawn only when the server says it is on.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { Btn, Card, Chip, Field, Section, useToast } from '../components/UI';
import { FieldRow } from '../components/FieldRow';
import { t as $t } from '../lib/config';
import { S, T } from '../theme/tokens';
import { keep } from './storeApi';
import { failed, useLoad } from './storeKit';
import { dayText, fromPaise, isTime, readDay, toPaise } from './storeRules';
import type { ProductMore as More } from './storeTypes';

const K = 'app.shop.store.';
type Row = { id: string; name: string; price: string };
export function ProductMore({ id, product }: { id: string; product: string }) {
  const l = useLoad(() => keep.more(id, product), [id, product]); const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const [ch, setCh] = useState<Row[]>([]), [a, setA] = useState(''), [b, setB] = useState(''), [from, setFrom] = useState(''), [n, setN] = useState(''), [only, setOnly] = useState(''), [sec, setSec] = useState(''), [mins, setMins] = useState(''), [veg, setVeg] = useState<'veg' | 'egg' | 'nonveg' | null>(null);
  const take = (m: More) => { setCh(m.choices.map(c => ({ id: c.id, name: c.name, price: c.price ? fromPaise(c.price) : '' }))); setA(m.hours?.from ?? ''); setB(m.hours?.to ?? ''); setFrom(dayText(m.from)); setN(m.pieces == null ? '' : String(m.pieces)); setOnly(m.only.join(', ')); setSec(m.section ?? ''); setVeg(m.veg ?? null); setMins(m.makeMin == null ? '' : String(m.makeMin)); };
  useEffect(() => { if (l.v) take(l.v); }, [l.v]);
  const m = l.v; if (!m || (!m.menu && !m.editions && !m.times)) return null;
  const bad = (x: string) => show(x, 'err');
  const save = async () => {
    const day = from.trim() ? readDay(from) : null;
    if (ch.some(c => !c.name.trim() || (c.price.trim() !== '' && toPaise(c.price) === undefined))) return bad($t(K + 'choice_bad', 'Give each choice a name. The price can stay empty when it is free.'));
    if ((a || b) && !(isTime(a) && isTime(b))) return bad($t(K + 'hours_bad', 'Write both times like 07:00 and 11:00.'));
    if (day === undefined) return bad($t(K + 'day_bad', 'Write the first day like 2026-12-24 10:00.'));
    if (m.times && Number(mins) > 1440) return bad($t(K + 'make_bad', 'At most 1440 minutes, one day.'));
    setBusy(true);
    try {
      take(await keep.setMore(id, product, { ...(m.menu ? { choices: ch.map(c => ({ id: c.id, name: c.name.trim(), price: toPaise(c.price) || 0 })), hours: a ? { from: a, to: b } : null, section: sec.trim() || null, veg } : {}), ...(m.editions ? { from: day, pieces: Number(n) || null, only: m.ours ? only.split(',').map(x => x.trim()).filter(Boolean) : [] } : {}), ...(m.times ? { makeMin: Number(mins) || null } : {}) }));
      show($t(K + 'saved', 'Saved'));
    } catch (e) { bad(failed(e)); } finally { setBusy(false); }
  };
  return <View>
    {m.times ? <Section title={$t(K + 'make', 'Time to make it')}><Card><Field label={$t(K + 'make_min', 'Minutes')} value={mins} keyboardType="number-pad" onChangeText={x => setMins(x.replace(/\D/g, '').slice(0, 4))} /><Text style={T.small}>{$t(K + 'make_note', 'Buyers see this time. In an order the longest one counts. Empty: the usual time of your store.')}</Text></Card></Section> : null}
    {m.menu ? <Section title={$t(K + 'choices', 'Choices and hours')}><Card>
      <Field label={$t(K + 'section', 'Menu section, like Starters or Mains')} value={sec} onChangeText={setSec} maxLength={30} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.xs, marginBottom: S.sm }}>{([['veg', $t(K + 'veg', 'Veg')], ['egg', $t(K + 'egg', 'Egg')], ['nonveg', $t(K + 'nonveg', 'Non-veg')]] as const).map(([k, l]) => <Chip key={k} label={l} active={veg === k} onPress={() => setVeg(v => v === k ? null : k)} />)}</View>
      <Text style={T.small}>{$t(K + 'choices_note', 'Like “less spicy” or “extra cheese”. The kitchen sees what was chosen.')}</Text>
      {ch.map((c, i) => <FieldRow key={c.id || i}><View style={{ flex: 2 }}><Field label={$t(K + 'choice', 'Choice')} value={c.name} maxLength={24} onChangeText={name => setCh(x => x.map((y, j) => (j === i ? { ...y, name } : y)))} /></View><View style={{ flex: 1.2 }}><Field label={$t(K + 'choice_price', 'Extra, ₹')} value={c.price} keyboardType="decimal-pad" onChangeText={price => setCh(x => x.map((y, j) => (j === i ? { ...y, price } : y)))} /></View><Chip icon="close" label={$t(K + 'choice_out', 'Out')} onPress={() => setCh(x => x.filter((_, j) => j !== i))} /></FieldRow>)}
      {ch.length < 20 ? <View style={{ alignItems: 'flex-start', marginVertical: S.sm }}><Chip icon="plus" label={$t(K + 'choice_add', 'Add a choice')} onPress={() => setCh(x => [...x, { id: '', name: '', price: '' }])} /></View> : null}
      <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: S.sm }}><View style={{ flex: 1 }}><Field label={$t(K + 'made_from', 'Made from')} value={a} placeholder="07:00" onChangeText={setA} maxLength={5} /></View><View style={{ flex: 1 }}><Field label={$t(K + 'made_to', 'Until')} value={b} placeholder="11:00" onChangeText={setB} maxLength={5} /></View></View>
      <Text style={T.small}>{$t(K + 'hours_note', 'Empty: whenever the store is open.')}</Text></Card></Section> : null}
    {m.editions ? <Section title={$t(K + 'edition', 'Special edition')}><Card>
      <Field label={$t(K + 'first_day', 'On sale from')} value={from} placeholder="2026-12-24 10:00" onChangeText={setFrom} maxLength={16} />
      <Field label={$t(K + 'pieces_made', 'How many were made')} value={n} keyboardType="number-pad" onChangeText={x => setN(x.replace(/\D/g, '').slice(0, 7))} />
      {m.ours ? <Field label={$t(K + 'only', 'Only for these groups')} value={only} placeholder={$t("app.shop.ProductMore.list_friends", "list:friends")} onChangeText={setOnly} /> : null}
      <Text style={T.small}>{$t(K + 'edition_note', 'People can ask to be told on the first day. What is left to sell is the stock.')}</Text></Card></Section> : null}
    <Btn kind="ghost" style={{ marginTop: S.md }} title={$t(K + 'more_save', 'Save choices and edition')} disabled={busy} onPress={save} />{toast}</View>;
}
