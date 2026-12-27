// RAJI for business 1.0 (features.rji + rajiBusiness, OFF). Everything shown comes from /raji/business*: the app adds no answer of its own.
// The tools that already exist (video editor, post and story maker, Design maker, RAJI Create) are opened, not copied. A description or a
// reply draft is text the owner copies or sends themselves: nothing here sends, posts or pays.
import React, { useCallback, useEffect, useState } from 'react';
import { View } from 'react-native';
import * as Clipboard from 'expo-clipboard';
import { useNavigation } from '@react-navigation/native';
import { Screen, Header, Btn, Field, LoadState, Row, ToggleRow, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { Card, Text, Head } from './rjiKit';
import { C, S, T } from '../theme/tokens';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { RajiMarketing } from '../components/RajiMarketing';
import { whyLine, rupees, pointsOf, type Tool, type Hub } from '../lib/rajiBusiness';

const K = 'app.screens.RajiBusiness.';

export function RajiBusiness() {
  const on = useConfig(x => (x.cfg.features as any).rji === true && (x.cfg.features as any).rajiBusiness === true); const navigation = useNavigation<any>(); const { toast, show } = useToast();
  const [hub, setHub] = useState<Hub | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [brief, setBrief] = useState<{ say: string; note: string } | null>(null);
  const [name, setName] = useState(''); const [points, setPoints] = useState(''); const [price, setPrice] = useState(''); const [desc, setDesc] = useState<{ text: string; note: string } | null>(null);
  const [asked, setAsked] = useState('');      // from the marketing helper: what people asked about, ready in the shop's own answers
  const [q, setQ] = useState(''); const [draft, setDraft] = useState<{ kind: string; draft: string | null; say: string } | null>(null);
  const load = useCallback(() => { call<Hub>('GET', '/raji/business').then(h => { setHub(h); setErr(null); }).catch(e => setErr(e?.message ?? $t('app.screens.RajiBusiness.fb1', 'Not loaded'))); }, []);
  useEffect(() => { if (on) load(); }, [on, load]);
  const tool = (id: string): Tool | undefined => hub?.tools.find(x => x.id === id);
  const run = <R,>(p: Promise<R>, then: (r: R) => void) => { setBusy(true); setErr(null); p.then(r => { then(r); load(); }).catch(e => setErr(e?.message ?? $t('app.screens.RajiBusiness.fb2', 'Not done'))).finally(() => setBusy(false)); };
  const copy = (text: string) => { Clipboard.setStringAsync(text).then(() => show($t(K + 'copied', 'Copied'))); };
  if (!on) return <Screen><Header title={$t(K + 'title', 'RAJI for business')} /><OffNote text={$t(K + 'off', "RAJI for business isn't available right now.")} of={['rji', 'rajiBusiness']} /></Screen>;
  const opens = (hub?.tools ?? []).filter(x => x.open); const b = tool('brief'), d = tool('describe'), r = tool('draft');
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t(K + 'title', 'RAJI for business')} sub={$t(K + 'sub', 'Tools for your shop. RAJI drafts; you decide what is sent or posted.')} />
    {hub ? null : <LoadState loading={!err} err={err} onRetry={() => { setErr(null); load(); }} />}
    {hub ? <Text style={[T.tiny, { color: C.inkSoft, marginBottom: S.sm }]}>{hub.label}{hub.plan.offered && !hub.plan.mine ? ` · ${hub.plan.name} ${rupees(hub.plan.priceMonth)} ${$t(K + 'a_month', 'a month')}` : ''}</Text> : null}
    {b ? <Card><Row icon="spark" title={$t(K + 'brief', 'Morning brief')} sub={b.on ? (brief?.say ?? $t(K + 'brief_sub', 'Orders and stock that need you today')) : whyLine(b)} />
      {b.on ? <Btn small kind="ghost" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} disabled={busy} title={$t(K + 'brief_get', 'Show today')} onPress={() => run(call<{ say: string; note: string }>('GET', '/raji/business/brief'), setBrief)} /> : null}
      {brief ? <Text style={[T.tiny, { color: C.inkSoft, marginTop: S.xs }]}>{brief.note}</Text> : null}</Card> : null}
    <RajiMarketing onAsked={setAsked} />
    {d ? <Card><Row icon="spark" title={$t(K + 'describe', 'Product description')} sub={d.on ? $t(K + 'describe_sub', 'Type your points. RAJI writes only from them.') : whyLine(d)} />
      {d.on ? <View style={{ marginTop: S.sm, gap: S.xs }}>
        <Field placeholder={$t(K + 'p_name', 'Product name')} value={name} onChangeText={setName} maxLength={80} />
        <Field placeholder={$t(K + 'p_points', 'Your points, one on each line')} value={points} onChangeText={setPoints} multiline />
        <Field placeholder={$t(K + 'p_price', 'Price in ₹ (optional)')} value={price} onChangeText={setPrice} keyboardType="numeric" maxLength={9} />
        <Btn small style={{ alignSelf: 'flex-start' }} disabled={busy || name.trim().length < 2} title={$t(K + 'write', 'Write it')}
          onPress={() => run(call<{ text: string; note: string }>('POST', '/raji/business/describe', { name: name.trim(), points: pointsOf(points), ...(Number(price) > 0 ? { price: Math.round(Number(price) * 100) } : {}) }, 60000), setDesc)} />
        {desc ? <View><Text style={[T.body, { color: C.ink }]}>{desc.text}</Text><Text style={[T.tiny, { color: C.inkSoft, marginTop: S.xs }]}>{desc.note}</Text>
          <Btn small kind="ghost" style={{ marginTop: S.xs, alignSelf: 'flex-start' }} title={$t(K + 'copy', 'Copy')} onPress={() => copy(desc.text)} /></View> : null}
      </View> : null}</Card> : null}
    {r ? <Card><Row icon="comment" title={$t(K + 'draft', 'Reply draft')} sub={r.on ? $t(K + 'draft_sub', "Paste a customer's question. The draft comes from your catalogue and hours.") : whyLine(r)} />
      {r.on ? <View style={{ marginTop: S.sm, gap: S.xs }}>
        <Field placeholder={$t(K + 'q', "The customer's question")} value={q} onChangeText={setQ} multiline maxLength={500} />
        <Btn small style={{ alignSelf: 'flex-start' }} disabled={busy || q.trim().length < 2} title={$t(K + 'draft_it', 'Draft a reply')} onPress={() => run(call<{ kind: string; draft: string | null; say: string }>('POST', '/raji/business/draft', { question: q.trim() }), setDraft)} />
        {draft ? <View>{draft.draft ? <Text style={[T.body, { color: C.ink }]}>{draft.draft}</Text> : null}<Text style={[T.tiny, { color: C.inkSoft, marginTop: S.xs }]}>{draft.say}</Text>
          {draft.draft ? <Btn small kind="ghost" style={{ marginTop: S.xs, alignSelf: 'flex-start' }} title={$t(K + 'copy', 'Copy')} onPress={() => copy(draft.draft as string)} /> : null}</View> : null}
      </View> : null}</Card> : null}
    {r && r.why !== 'admin' && r.why !== 'you' ? <ShopAnswers show={show} asked={asked} /> : null}
    {opens.length ? <Card><Head soft={C.inkSoft}>{$t(K + 'make', 'MAKE FOR YOUR SHOP')}</Head>
      {opens.map(x => <Row key={x.id} title={x.name} sub={x.on ? x.sub : whyLine(x)} onPress={x.on ? () => navigation.navigate(x.open as string, x.params ?? undefined) : undefined} />)}</Card> : null}
    {hub ? <Card><Head soft={C.inkSoft}>{$t(K + 'mine', 'YOUR CHOICE')}</Head>
      {hub.tools.filter(x => x.why !== 'admin').map(x => <ToggleRow key={x.id} label={x.name} value={x.why !== 'you'} onChange={(v: boolean) => run(call('PUT', '/raji/business/me', { tools: { [x.id]: v } }), () => {})} />)}</Card> : null}
    {err && hub ? <Text style={[T.small, { color: C.pink }]}>{err}</Text> : null}
  </Screen>{toast}</View>;
}

// The shop's own questions and answers (LoopVib Business row 14). The owner writes them; RAJI offers the fitting one as a reply draft. Nothing is sent from here.
type Faq = { q: string; a: string };
const questionAbout = (topic: string): string => ({ delivery: $t(K + 'ask_delivery', 'Do you deliver?'), price: $t(K + 'ask_price', 'What is the price?'), 'opening hours': $t(K + 'ask_hours', 'When are you open?'), address: $t(K + 'ask_address', 'Where is your shop?') } as Record<string, string>)[topic] ?? '';
function ShopAnswers({ show, asked }: { show: (m: string, kind?: any) => void; asked?: string }) {
  const [items, setItems] = useState<Faq[] | null>(null); const [max, setMax] = useState(30); const [q, setQ] = useState(''); const [a, setA] = useState(''); const [busy, setBusy] = useState(false); const [open, setOpen] = useState(false);
  useEffect(() => { if (asked) { setOpen(true); setQ(questionAbout(asked)); } }, [asked]);
  useEffect(() => { call<{ items: Faq[]; max: number }>('GET', '/raji/business/faq').then(r => { setItems(r.items); setMax(r.max); }).catch(() => setItems(null)); }, []);
  if (!items) return null;
  const save = (next: Faq[], done: string) => { if (busy) return; setBusy(true); call<{ items: Faq[] }>('PUT', '/raji/business/faq', { items: next }).then(r => { setItems(r.items); setQ(''); setA(''); show(done); }).catch(e => show(e?.message ?? $t(K + 'faq_failed', 'Not saved. Try again.'), 'err')).finally(() => setBusy(false)); };
  return <Card><Row icon="book" title={$t(K + 'faq', 'Your own answers')} sub={$t(K + 'faq_sub', 'Questions customers ask often, with your answer. RAJI offers them as reply drafts; you send them.')} onPress={() => setOpen(!open)} />
    {open ? <View style={{ marginTop: S.sm, gap: S.xs }}>
      {items.map((x, i) => <View key={`${i}${x.q}`} style={{ paddingVertical: S.xs, borderTopWidth: i ? 1 : 0, borderTopColor: C.line }}>
        <Text style={[T.body, { color: C.ink }]}>{x.q}</Text><Text style={[T.small, { color: C.inkSoft }]}>{x.a}</Text>
        <Btn small kind="ghost" style={{ alignSelf: 'flex-start', marginTop: S.xs }} disabled={busy} title={$t(K + 'faq_remove', 'Remove')} onPress={() => save(items.filter((_, k) => k !== i), $t(K + 'faq_removed', 'Removed'))} /></View>)}
      {items.length < max ? <>
        <Field placeholder={$t(K + 'faq_q', 'A question, for example: Do you deliver?')} value={q} onChangeText={setQ} maxLength={160} />
        <Field placeholder={$t(K + 'faq_a', 'Your answer')} value={a} onChangeText={setA} multiline maxLength={500} />
        <Btn small style={{ alignSelf: 'flex-start' }} disabled={busy || q.trim().length < 3 || a.trim().length < 2} title={$t(K + 'faq_add', 'Save this answer')} onPress={() => save([...items, { q: q.trim(), a: a.trim() }], $t(K + 'faq_saved', 'Saved'))} /></>
        : <Text style={[T.tiny, { color: C.inkSoft }]}>{$t(K + 'faq_full', 'You have saved {n}. Remove one to add another.').replace('{n}', String(max))}</Text>}
    </View> : null}</Card>;
}
