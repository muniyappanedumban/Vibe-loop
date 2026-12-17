// Special accounts (owner 17 Dec, modules 34, 35, 36, 50; features.specialAccounts, OFF): what I was invited to, what it gives and until when, what is still missing, and the numbers of the month.
import React, { useCallback, useState } from 'react';
import { ScrollView, Text, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Section, Tag, ToggleRow, useToast } from '../components/UI';
import { C, S, T } from '../theme/tokens';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { confirm } from '../lib/dialog';
import { date } from '../lib/locale';
import { PaySheet } from '../components/PaySheet';
import type { PayOrder } from '../components/PaySheet';
import { usePayShown } from '../lib/payShown';
import { canPay, closed, daysLeft, KIND, share, sideBySide, STATE, toolName, type Edition, type Fee, type Mine, type OpenLevel } from '../lib/special';
import { pickEvidence } from './pro/Pro';

const K = 'app.screens.SpecialAccounts.'; const w = (k: string, en: string) => $t(K + k, en); const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, alignItems: 'center' } as const;
/** The price line: the amount, GST inside, the days it counts for. */
const cost = (f: Fee) => [w('cost', '{a} for {n} days').replace('{a}', inr(f.amount)).replace('{n}', String(f.days)), f.gst ? w('gst', 'GST inside: {g}').replace('{g}', inr(f.gst)) : '', f.place ?? ''].filter(Boolean).join(' · ');
const inr = (paise: number) => `₹${(paise / 100).toLocaleString('en-IN')}`;

export function SpecialAccounts({ navigation }: any) {
  const on = useConfig(x => (x.cfg.features as any).specialAccounts === true); const links = useConfig(x => (x.cfg.features as any).creatorAffiliate === true);
  const [d, setD] = useState<Mine | null>(null), [err, setErr] = useState<string | null>(null), [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const load = useCallback(() => { setErr(null); call<Mine>('GET', '/me/special').then(setD, e => setErr(e.message)); }, []); useFocusEffect(useCallback(() => { if (on) load(); }, [on, load]));
  const payOpen = usePayShown('edition_fee'), levels = (d?.open ?? []).filter(l => payOpen || !l.fee);      // a level with a fee is not offered while nobody can pay it
  const run = async (fn: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await fn(); load(); } catch (e) { show((e as Error).message, 'err'); } finally { setBusy(false); } };
  if (!on) return <Screen><Header title={w('title', 'Special accounts')} /><Text style={T.small}>{w('off', 'This is not available right now.')}</Text></Screen>;
  const now = d?.items.filter(x => !closed(x.state)) ?? [], old = d?.items.filter(x => closed(x.state)) ?? [];
  return <View style={{ flex: 1 }}><Screen>
    <Header title={w('title', 'Special accounts')} sub={w('sub', 'For brands, creators and ambassadors who work with LoopVib')} />
    <LoadState loading={!d && !err} err={err} onRetry={load} empty={d && !d.items.length && !d.open.length ? w('none', 'You have no invitation, and nothing is open to ask for.') : null} />
    {now.map(x => <One key={x.id} x={x} busy={busy} run={run} navigation={navigation} links={links} />)}
    {now.some(x => x.badge && x.state === 'on') ? <Card style={{ marginBottom: S.md }}><ToggleRow label={w('badge', 'Show my badge on my profile')} value={!d!.hidden} onChange={v => run(() => call('PUT', '/me/special/badge', { show: v }))} /></Card> : null}
    {levels.length ? <Section title={w('ask_title', 'You can ask for')}><Compare ls={levels} />{levels.map(l => <Ask key={l.id} l={l} busy={busy} run={run} />)}</Section> : null}
    {old.length ? <Section title={w('before', 'Before')}><Card>{old.map(x => <Row key={x.id} title={x.levelName} sub={[w('s_' + x.state, STATE[x.state]), x.note].filter(Boolean).join(' · ')} />)}</Card></Section> : null}
  </Screen>{toast}</View>;
}

function One({ x, busy, run, navigation, links }: { x: Edition; busy: boolean; run: (f: () => Promise<unknown>) => void; navigation: any; links: boolean }) {
  const payOpen = usePayShown('edition_fee');
  const [read, setRead] = useState(false); const [bill, setBill] = useState<PayOrder | null>(null); const [files, setFiles] = useState<string[]>([]); const left = daysLeft(x, Date.now()); const m = x.month;
  const send = (what: string) => run(() => call('POST', `/me/special/${x.id}/${what}`)); const papers = x.missing.includes('papers') && x.state !== 'soon';
  const leave = async () => { if (await confirm({ title: w('leave_ask', 'Leave {n}?').replace('{n}', x.levelName), message: w('leave_sub', 'What it gives ends at once. To come back you need a new invitation.'), ok: w('leave', 'Leave'), destructive: true })) send('leave'); };
  return <Card style={{ marginBottom: S.md }}>
    <View style={wrap}><Text style={[T.h3, { flexShrink: 1 }]}>{x.levelName}</Text><Tag label={w('k_' + x.kind, KIND[x.kind] ?? x.kind)} /><Tag label={w('s_' + x.state, STATE[x.state])} /></View>
    {x.end ? <Text style={[T.small, { marginTop: S.xs }]}>{`${date(x.start)} – ${date(x.end)} · ${x.number}`}</Text> : null}
    {left !== null ? <Text style={[T.small, { marginTop: S.xs, color: C.warn }]}>{left === 0 ? w('last_day', 'Ends today') : left === 1 ? w('one_day', 'Ends in 1 day') : w('days', 'Ends in {n} days').replace('{n}', String(left))}</Text> : null}
    {x.state === 'paused' && x.pausedUntil ? <Text style={[T.body, { marginTop: S.xs }]}>{w('paused', 'Paused until')} {date(x.pausedUntil)}{x.note ? `. ${x.note}` : ''}</Text> : null}
    {x.brands.length ? <Text style={[T.small, { marginTop: S.xs }]}>{w('for', 'For')}: {x.brands.join(', ')}</Text> : null}
    {x.tools.length || x.contact || x.badge ? <><Text style={[T.small, { marginTop: S.sm }]}>{w('gives', 'What you get')}</Text><View style={[wrap, { marginTop: S.xs }]}>{x.tools.map(t => <Tag key={t} label={w('t_' + t, toolName(t))} />)}{x.badge ? <Tag label={w('a_badge', 'A badge')} /> : null}</View></> : null}
    {x.contact ? <View style={{ marginTop: S.sm }}><Row icon="user" title={x.contact} sub={w('contact', 'Your contact person at LoopVib')} onPress={() => navigation.navigate('SpeakUp', { details: `${x.levelName} ${x.number}: ` })} /></View> : null}
    {m ? <View style={{ marginTop: S.sm }}><Text style={T.small}>{w('month', 'This month')}</Text>
      <Text style={T.body}>{`${m.orders} ${w('orders', 'paid orders through your links')} (${inr(m.amount)}) · ${m.campaigns} ${w('campaigns', 'finished campaigns')}`}</Text>
      {m.goal ? <><View style={{ height: 8, borderRadius: 4, backgroundColor: C.line, marginTop: S.xs, overflow: 'hidden' }}><View style={{ height: 8, width: `${Math.round(share(m) * 100)}%`, backgroundColor: C.pink }} /></View>
        <Text style={[T.small, { marginTop: S.xs }]}>{m.reached ? w('reached', 'You reached the goal of this month.') : `${w('goal', 'Goal of this month')}: ${m.goal.n} ${m.goal.what === 'orders' ? w('g_orders', 'orders') : w('g_campaigns', 'campaigns')}`}</Text></> : null}
      {links ? <Btn small kind="ghost" icon="link" title={w('links', 'My links')} onPress={() => navigation.navigate('AffiliateLinks')} style={{ marginTop: S.sm, alignSelf: 'flex-start' }} /> : null}</View> : null}
    {x.state === 'invited' || x.state === 'proof' ? x.missing.filter(k => k !== 'papers' && k !== 'fee').map(k => <Row key={k} icon="shield" title={k === 'phone' ? w('need_phone', 'Prove your phone number') : w('need_email', 'Prove your e-mail address')} sub={w('by_code', 'We send you a code')} onPress={() => navigation.navigate('SecurityCenter')} />) : null}
    {papers ? <View style={{ marginTop: S.sm }}><Text style={T.body}>{x.papersSent ? w('papers_sent', 'Our team is looking at your papers. You can send others.') : w('papers', 'This level needs papers: for example the paper of your business. Only our team sees them.')}</Text>
      {files.length ? <Text style={[T.small, { marginTop: S.xs }]}>{`${w('files', 'Files added')}: ${files.length}`}</Text> : null}
      <View style={[wrap, { marginTop: S.sm }]}><Btn small kind="ghost" title={w('add', 'Add a file')} disabled={busy || files.length >= 5} onPress={() => run(async () => { const f = await pickEvidence(); if (f) setFiles(v => [...v, f]); })} />
        {files.length ? <Btn small title={w('send_papers', 'Send the papers')} disabled={busy} onPress={() => run(async () => { await call('PUT', `/me/special/${x.id}/papers`, { files }); setFiles([]); })} /> : null}</View></View> : null}
    {x.terms ? <><Btn small kind="ghost" title={read ? w('hide_words', 'Close the agreement') : w('words', 'Read the agreement')} onPress={() => setRead(!read)} style={{ marginTop: S.sm, alignSelf: 'flex-start' }} />{read ? <Text style={[T.body, { marginTop: S.sm }]}>{x.terms}</Text> : null}</> : null}
    {x.paidUntil && x.paidUntil > Date.now() ? <Text style={[T.small, { marginTop: S.sm }]}>{w('paid_until', 'Paid until {d}. It does not renew by itself.').replace('{d}', date(x.paidUntil))}</Text> : null}
    {x.fee && (x.state === 'invited' || x.state === 'asked') ? <Text style={[T.small, { marginTop: S.sm }]}>{`${cost(x.fee)}. ${w('pay_after', 'You pay only after it is agreed, never before.')}`}</Text> : null}
    {x.fee && payOpen && canPay(x, Date.now()) ? <View style={{ marginTop: S.md }}><Text style={T.body}>{cost(x.fee)}</Text><Text style={[T.small, { marginTop: S.xs }]}>{x.state === 'on' ? w('pay_more', 'The new days are added after the ones you have.') : w('pay_open', 'It opens when the payment company has told us. You can close the app meanwhile.')}</Text>
      <Btn small title={w('pay', 'Pay {a}').replace('{a}', inr(x.fee.amount))} disabled={busy} onPress={() => run(async () => { setBill(await call<PayOrder>('POST', `/me/special/${x.id}/pay`, { amount: x.fee!.amount })); })} style={{ marginTop: S.sm, alignSelf: 'flex-start' }} /></View> : null}
    <PaySheet order={bill} title={x.levelName} amount={x.fee?.amount} onClose={() => { setBill(null); run(async () => {}); }} />
    <View style={[wrap, { marginTop: S.md }]}>{x.state === 'invited' ? <><Btn small title={x.terms ? w('agree', 'I read it and agree') : w('yes', 'Yes, I want it')} disabled={busy || (!!x.terms && !read)} onPress={() => send('yes')} /><Btn small kind="ghost" title={w('no', 'No, thank you')} disabled={busy} onPress={() => send('no')} /></>
      : <Btn small kind="ghost" title={x.state === 'asked' ? w('take_back', 'Take my request back') : w('leave', 'Leave')} disabled={busy} onPress={x.state === 'asked' ? () => send('leave') : leave} />}</View>
  </Card>;
}

const papersOf = (l: OpenLevel) => [l.needs.phone && w('n_phone', 'phone by code'), l.needs.email && w('n_email', 'e-mail by code'), l.needs.papers && w('n_papers', 'papers')].filter(Boolean).join(', ');
/** Two or more levels side by side: price, days, what is needed, what each gives. Every cell says its own words to a screen reader. */
function Compare({ ls }: { ls: OpenLevel[] }) {
  const [open, setOpen] = useState(false); const tools = sideBySide(ls); if (ls.length < 2) return null;
  const line = (k: string, name: string, cells: string[], strong?: boolean) => <View key={k} style={{ flexDirection: 'row', borderTopWidth: strong ? 0 : 1, borderTopColor: C.line, paddingVertical: S.sm }}>
    <Text style={[T.small, { width: 116, paddingRight: S.sm }]}>{name}</Text>{cells.map((c, i) => <Text key={ls[i]!.id} accessibilityLabel={`${ls[i]!.name}${name ? `, ${name}` : ''}: ${c}`} style={[strong ? T.h3 : T.body, { width: 124, paddingRight: S.sm }]}>{c}</Text>)}</View>;
  return <Card style={{ marginBottom: S.sm }}><Btn small kind="ghost" title={open ? w('compare_close', 'Close the comparison') : w('compare', 'Compare side by side')} onPress={() => setOpen(!open)} style={{ alignSelf: 'flex-start' }} />
    {open ? <ScrollView horizontal showsHorizontalScrollIndicator style={{ marginTop: S.sm }}><View>
      {line('name', '', ls.map(l => l.name), true)}
      {line('price', w('c_price', 'Price'), ls.map(l => l.fee ? inr(l.fee.amount) : w('c_free', 'Nothing to pay')))}
      {ls.some(l => l.fee) ? line('days', w('c_days', 'How long'), ls.map(l => l.fee ? w('c_n_days', '{n} days').replace('{n}', String(l.fee.days)) : w('c_agreed', 'As agreed'))) : null}
      {line('needs', w('needs', 'Needed'), ls.map(l => papersOf(l) || w('c_none', 'Nothing')))}
      {tools.map(x => line(x.tool, w('t_' + x.tool, toolName(x.tool)), x.has.map(h => h ? w('c_yes', 'Yes') : w('c_no', 'No'))))}
    </View></ScrollView> : null}</Card>;
}

function Ask({ l, busy, run }: { l: OpenLevel; busy: boolean; run: (f: () => Promise<unknown>) => void }) {
  const [open, setOpen] = useState(false), [kind, setKind] = useState(l.kinds[0]!), [words, setWords] = useState(''); const auto = !!l.auto;
  return <Card style={{ marginBottom: S.sm }}><Text style={T.h3}>{l.name}</Text>{l.fee ? <Text style={[T.body, { marginTop: S.xs, fontWeight: '700' }]}>{cost(l.fee)}</Text> : null}{l.about ? <Text style={[T.body, { marginTop: S.xs }]}>{l.about}</Text> : null}
    {l.tools.length ? <View style={[wrap, { marginTop: S.xs }]}>{l.tools.map(t => <Tag key={t} label={w('t_' + t, toolName(t))} />)}</View> : null}
    <Text style={[T.small, { marginTop: S.xs }]}>{[l.needs.phone && w('n_phone', 'phone by code'), l.needs.email && w('n_email', 'e-mail by code'), l.needs.papers && w('n_papers', 'papers')].filter(Boolean).length ? `${w('needs', 'Needed')}: ${[l.needs.phone && w('n_phone', 'phone by code'), l.needs.email && w('n_email', 'e-mail by code'), l.needs.papers && w('n_papers', 'papers')].filter(Boolean).join(', ')}` : w('needs_none', 'Nothing has to be proved')}</Text>
    {!open ? <Btn small title={auto ? w('take', 'I want this') : w('ask', 'Ask for it')} onPress={() => setOpen(true)} style={{ marginTop: S.sm, alignSelf: 'flex-start' }} /> : <View style={{ marginTop: S.sm }}>
      {l.kinds.length > 1 ? <View style={[wrap, { marginBottom: S.sm }]}>{l.kinds.map(k => <Chip key={k} label={w('k_' + k, KIND[k] ?? k)} active={kind === k} onPress={() => setKind(k)} />)}</View> : null}
      {l.terms ? <Text style={[T.small, { marginBottom: S.sm }]}>{l.terms}</Text> : null}
      {auto ? <Text style={T.small}>{w('auto', 'It opens when you have paid. Income depends on real views and the rules of the month; nothing is promised.')}</Text> : <Field label={w('why', 'What do you do, and what would you like to do with us?')} value={words} onChangeText={setWords} multiline maxLength={1000} />}
      <View style={[wrap, { marginTop: S.sm }]}><Btn small title={auto ? (l.terms ? w('agree_pay', 'I agree, go to the payment') : w('go_pay', 'Go to the payment')) : l.terms ? w('ask_agree', 'I agree, send it') : w('send', 'Send')} disabled={busy || (!auto && words.trim().length < 10)} onPress={() => run(() => call('POST', '/me/special/ask', { level: l.id, kind, words: words.trim(), agree: !!l.terms }))} /><Btn small kind="ghost" title={w('close', 'Close')} onPress={() => setOpen(false)} /></View></View>}
  </Card>;
}
