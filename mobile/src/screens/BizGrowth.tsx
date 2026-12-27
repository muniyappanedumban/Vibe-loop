// Growth for a business on LoopVib only (backend/app/biz_growth.py; bizReferral, bizBuyers, bizAutomation; all OFF). Each part hides while
// the server answers 404. Rewards are given by the owner by hand; messages go in Hush from the owner's account, never SMS or another app.
import { rupees } from '../lib/locale';
import React, { useEffect, useRef, useState } from 'react';
import { Share, Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Chip, Field } from '../components/UI';
import { FieldRow } from '../components/FieldRow';
import { Card } from '../components/CompactCard';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { showIsoDate } from '../lib/whenField';

const K = 'app.screens.BizGrowth.';
const said = (e: any) => e?.message ?? $t(K + 'failed', 'Not done. Try again.');
const WHEN: [string, string][] = [['order_accepted', $t(K + 'w_acc', 'Order accepted')], ['order_delivered', $t(K + 'w_del', 'Order delivered')], ['referral_joined', $t(K + 'w_ref', 'A friend joined by a code')]];

/** On a business page: a customer gets a code to share, or uses a friend's code. */
export function FriendOffer({ oid }: { oid: string }) {
  const on = useSwitch('bizReferral'); const [code, setCode] = useState(''); const [msg, setMsg] = useState<string | null>(null);
  if (!on) return null;
  return <View style={{ gap: S.sm, marginTop: S.sm }}>
    <Btn small kind="ghost" title={$t(K + 'get', 'Get a friend code')} onPress={() => call<any>('POST', `/biz-referral/${encodeURIComponent(oid)}/code`).then(x => { setMsg(x.offer); Share.share({ message: `${x.offer}\n${$t(K + 'code', 'Code')}: ${x.code}` }).catch(() => {}); }, e => setMsg(said(e)))} />
    <FieldRow><View style={{ flex: 1 }}><Field label={$t(K + 'have', 'Have a friend code?')} value={code} onChangeText={setCode} autoCapitalize="characters" maxLength={12} /></View>
      <Btn small title={$t(K + 'use', 'Use')} disabled={code.trim().length < 4} onPress={() => call<any>('POST', `/biz-referral/use/${encodeURIComponent(code.trim())}`).then(x => setMsg(x.offer), e => setMsg(said(e)))} /></FieldRow>
    {msg ? <Text accessibilityLiveRegion="polite" style={T.small}>{msg}</Text> : null}
  </View>;
}

/** For the owner: friend offer, customers and message rules. */
export function BizGrowth() {
  const [ref, setRef] = useState<any>(null); const [cust, setCust] = useState<any[] | null>(null); const [auto, setAuto] = useState<any>(null); const [msg, setMsg] = useState<string | null>(null);
  const [q, setQ] = useState(''); const [note, setNote] = useState<{ id: string; note: string; tags: string } | null>(null);
  const load = () => { call<any>('GET', '/org/referral').then(setRef, () => setRef(null)); call<any>('GET', '/org/automations').then(setAuto, () => setAuto(null)); };
  const n = useRef(0), rest = useRef<ReturnType<typeof setTimeout> | null>(null);
  const find = (s: string) => { const me = ++n.current; return call<any>('GET', `/org/buyers?q=${encodeURIComponent(s)}`).then(x => { if (me === n.current) setCust(x.items); }, e => { if (me === n.current && s) setMsg(said(e)); }); };      // a failed search keeps the list and says so
  const type = (v: string) => { setQ(v); if (rest.current) clearTimeout(rest.current); rest.current = setTimeout(() => find(v.trim()), 300); }; useEffect(() => () => { if (rest.current) clearTimeout(rest.current); }, []);
  useEffect(() => { load(); find(''); }, []);
  if (!ref && !cust && !auto) return null;
  const run = (p: Promise<any>) => p.then(() => { setMsg($t(K + 'saved', 'Saved.')); load(); }, e => setMsg(said(e)));
  const rules: any[] = auto?.rules ?? [];
  const setRules = (r: any[]) => setAuto({ ...auto, rules: r });
  return <Card style={{ marginTop: S.md, gap: S.sm }}>
    {ref ? <><Text style={T.h3}>{$t(K + 'ref', 'Friend offer')}</Text>
      <Field label={$t(K + 'offer', 'What the friend gets')} value={ref.offer} onChangeText={v => setRef({ ...ref, offer: v })} maxLength={200} />
      <Field label={$t(K + 'reward', 'What the customer who brings them gets')} value={ref.reward} onChangeText={v => setRef({ ...ref, reward: v })} maxLength={200} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: S.sm }}><Chip label={$t(K + 'on', 'Offer is on')} active={ref.on} onPress={() => setRef({ ...ref, on: !ref.on })} />
        <Btn small title={$t(K + 'save', 'Save')} onPress={() => run(call('PUT', '/org/referral', { on: ref.on, offer: ref.offer, reward: ref.reward }))} /></View>
      <Text style={T.small}>{$t(K + 'by_hand', 'You give the reward yourself. Nothing is paid by LoopVib.')}</Text>
      {(ref.people ?? []).map((p: any) => <View key={p.id} style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}>
        <Text style={[T.small, { flex: 1 }]}>@{p.handle} · {$t(K + 'brought', '{n} friends, {g} rewarded').replace('{n}', String(p.joined)).replace('{g}', String(p.given))}</Text>
        {p.given < p.joined ? <Btn small kind="ghost" title={$t(K + 'given', 'Reward given')} onPress={() => run(call('POST', `/org/referral/${encodeURIComponent(p.id)}/given`))} /> : null}</View>)}</> : null}
    {cust ? <><Text style={T.h3}>{$t(K + 'cust', 'Customers')}</Text>
      <Field label={$t(K + 'find', 'Find by name or tag')} value={q} onChangeText={type} maxLength={40} />
      {cust.length ? cust.map(c => <View key={c.id} style={{ gap: 2 }}>
        <Text style={T.small}>@{c.handle} · {$t(K + 'orders', '{n} orders, {d} delivered').replace('{n}', String(c.orders)).replace('{d}', String(c.delivered))} · {rupees(c.spentPaise)} · {showIsoDate(new Date(c.last).toISOString().slice(0, 10))}{c.tags.length ? ` · ${c.tags.join(', ')}` : ''}</Text>
        {note && note.id === c.id ? (n => <><Field label={$t(K + 'note', 'Note')} value={n.note} onChangeText={v => setNote({ ...n, note: v })} maxLength={500} />
          <Field label={$t(K + 'tags', 'Tags, with commas')} value={n.tags} onChangeText={v => setNote({ ...n, tags: v })} maxLength={200} />
          <Btn small title={$t(K + 'save', 'Save')} onPress={() => call('PUT', `/org/buyers/${encodeURIComponent(c.id)}`, { note: n.note, tags: n.tags.split(',').map(s => s.trim()).filter(Boolean) }).then(() => { setNote(null); find(q.trim()); }, e => setMsg(said(e)))} /></>)(note)
          : <Btn small kind="ghost" title={c.note ? c.note.slice(0, 40) : $t(K + 'add_note', 'Add a note')} onPress={() => setNote({ id: c.id, note: c.note, tags: c.tags.join(', ') })} />}</View>)
        : <Text style={T.small}>{$t(K + 'no_cust', 'No customers yet.')}</Text>}</> : null}
    {auto ? <><Text style={T.h3}>{$t(K + 'auto', 'Automatic Hush messages')}</Text>
      <Text style={T.small}>{$t(K + 'sent', 'Sent so far: {n}').replace('{n}', String(auto.sent ?? 0))}</Text>
      {rules.map((r, i) => <View key={r.id} style={{ gap: S.xs }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: S.sm }}>{WHEN.map(([w, l]) => <Chip key={w} label={l} active={r.when === w} onPress={() => setRules(rules.map((x, j) => j === i ? { ...x, when: w } : x))} />)}
          <Chip label={$t(K + 'r_on', 'On')} active={r.on} onPress={() => setRules(rules.map((x, j) => j === i ? { ...x, on: !x.on } : x))} />
          <Btn small kind="ghost" title={$t(K + 'remove', 'Remove')} onPress={() => setRules(rules.filter((_, j) => j !== i))} /></View>
        <Field label={$t(K + 'text', 'Message')} value={r.text} onChangeText={v => setRules(rules.map((x, j) => j === i ? { ...x, text: v } : x))} maxLength={300} /></View>)}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
        {rules.length < 10 ? <Btn small kind="ghost" title={$t(K + 'add', 'Add a rule')} onPress={() => setRules([...rules, { id: 'r' + Date.now().toString(36).slice(-6), when: 'order_delivered', text: '', on: true }])} /> : null}
        <Btn small title={$t(K + 'save', 'Save')} disabled={rules.some(r => r.text.trim().length < 3)} onPress={() => run(call('PUT', '/org/automations', { rules }))} /></View></> : null}
    {msg ? <Text accessibilityLiveRegion="polite" style={T.small}>{msg}</Text> : null}
  </Card>;
}
