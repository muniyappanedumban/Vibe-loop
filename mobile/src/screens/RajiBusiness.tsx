// RAJI for business 1.0 (features.rji + rajiBusiness, OFF). Everything shown comes from /raji/business*: the app adds no answer of its own.
// The tools that already exist (video editor, post and story maker, Design maker, RAJI Create) are opened, not copied. A description or a
// reply draft is text the owner copies or sends themselves: nothing here sends, posts or pays.
import React, { useCallback, useEffect, useState } from 'react';
import { View } from 'react-native';
import * as Clipboard from 'expo-clipboard';
import { useNavigation } from '@react-navigation/native';
import { Screen, Header, Btn, Field, Row, ToggleRow, useToast } from '../components/UI';
import { Card, Text } from './rjiKit';
import { C, S, T } from '../theme/tokens';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { whyLine, rupees, pointsOf, type Tool, type Hub } from '../lib/rajiBusiness';

const K = 'app.screens.RajiBusiness.';

export function RajiBusiness() {
  const on = useConfig(x => (x.cfg.features as any).rji === true && (x.cfg.features as any).rajiBusiness === true); const navigation = useNavigation<any>(); const { toast, show } = useToast();
  const [hub, setHub] = useState<Hub | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [brief, setBrief] = useState<{ say: string; note: string } | null>(null);
  const [name, setName] = useState(''); const [points, setPoints] = useState(''); const [price, setPrice] = useState(''); const [desc, setDesc] = useState<{ text: string; note: string } | null>(null);
  const [q, setQ] = useState(''); const [draft, setDraft] = useState<{ kind: string; draft: string | null; say: string } | null>(null);
  const load = useCallback(() => { call<Hub>('GET', '/raji/business').then(h => { setHub(h); setErr(null); }).catch(e => setErr(e?.message ?? 'Not loaded')); }, []);
  useEffect(() => { if (on) load(); }, [on, load]);
  const tool = (id: string): Tool | undefined => hub?.tools.find(x => x.id === id);
  const run = <R,>(p: Promise<R>, then: (r: R) => void) => { setBusy(true); setErr(null); p.then(r => { then(r); load(); }).catch(e => setErr(e?.message ?? 'Not done')).finally(() => setBusy(false)); };
  const copy = (text: string) => { Clipboard.setStringAsync(text).then(() => show($t(K + 'copied', 'Copied'))); };
  if (!on) return <Screen><Header title={$t(K + 'title', 'RAJI for business')} /><Text style={T.small}>{$t(K + 'off', "RAJI for business isn't available right now.")}</Text></Screen>;
  const opens = (hub?.tools ?? []).filter(x => x.open); const b = tool('brief'), d = tool('describe'), r = tool('draft');
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t(K + 'title', 'RAJI for business')} sub={$t(K + 'sub', 'Tools for your shop. RAJI drafts; you decide what is sent or posted.')} />
    {hub ? <Text style={[T.tiny, { color: C.inkSoft, marginBottom: S.sm }]}>{hub.label}{hub.plan.offered && !hub.plan.mine ? ` · ${hub.plan.name} ${rupees(hub.plan.priceMonth)} ${$t(K + 'a_month', 'a month')}` : ''}</Text> : null}
    {b ? <Card><Row icon="spark" title={$t(K + 'brief', 'Morning brief')} sub={b.on ? (brief?.say ?? $t(K + 'brief_sub', 'Orders and stock that need you today')) : whyLine(b)} />
      {b.on ? <Btn small kind="ghost" style={{ marginTop: S.sm, alignSelf: 'flex-start' }} disabled={busy} title={$t(K + 'brief_get', 'Show today')} onPress={() => run(call<{ say: string; note: string }>('GET', '/raji/business/brief'), setBrief)} /> : null}
      {brief ? <Text style={[T.tiny, { color: C.inkSoft, marginTop: S.xs }]}>{brief.note}</Text> : null}</Card> : null}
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
    {opens.length ? <Card><Text style={[T.tiny, { color: C.inkSoft }]}>{$t(K + 'make', 'MAKE FOR YOUR SHOP')}</Text>
      {opens.map(x => <Row key={x.id} title={x.name} sub={x.on ? x.sub : whyLine(x)} onPress={x.on ? () => navigation.navigate(x.open as string, x.params ?? undefined) : undefined} />)}</Card> : null}
    {hub ? <Card><Text style={[T.tiny, { color: C.inkSoft }]}>{$t(K + 'mine', 'YOUR CHOICE')}</Text>
      {hub.tools.filter(x => x.why !== 'admin').map(x => <ToggleRow key={x.id} label={x.name} value={x.why !== 'you'} onChange={(v: boolean) => run(call('PUT', '/raji/business/me', { tools: { [x.id]: v } }), () => {})} />)}</Card> : null}
    {err ? <Text style={[T.small, { color: C.pink }]}>{err}</Text> : null}
  </Screen>{toast}</View>;
}
