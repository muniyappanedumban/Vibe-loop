// R163 business chat tools (server: backend/app/biz_tools.py). Each part shows only while its switch is on for this account.
import { t as $t } from '../../lib/config';
import React, { useEffect, useState } from 'react';
import { View, Text, Switch } from 'react-native';
import { CScreen, CHeader, CCard, CBtn, CInput, useCToast, ct } from '../ui';
import { call } from '../../lib/api';

type Away = { on: boolean; text: string; days: number[]; from: string; to: string };
type Tools = { away: Away; greeting: { on: boolean; text: string }; labels: { id: string; name: string; color: string }[]; replies: { short: string; text: string }[];
  parts: Record<'bizAway' | 'bizGreeting' | 'bizLabels' | 'bizReplies' | 'bizStats' | 'bizBroadcast' | 'bizCatalog', boolean> };
type Stats = { chats: number; received: number; sent: number; answered: number; automatic: number };
const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const slug = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 20);

export function BizChatTools() {
  const { toast, show } = useCToast(); const [t, setT] = useState<Tools | null>(null); const [no, setNo] = useState<string | null>(null);
  const [st, setSt] = useState<Stats | null>(null); const [label, setLabel] = useState(''); const [short, setShort] = useState(''); const [reply, setReply] = useState(''); const [busy, setBusy] = useState(false);
  const load = () => call<Tools>('GET', '/me/biz-tools').then(x => { setT(x); if (x.parts.bizStats) call<Stats>('GET', '/me/biz-tools/stats?days=7').then(setSt).catch(() => {}); }).catch(e => setNo(e?.message ?? 'Not available'));
  useEffect(() => { load(); }, []);
  const save = async (body: Partial<Tools>) => { if (busy) return; setBusy(true); try { setT(await call<Tools>('PUT', '/me/biz-tools', body)); show($t('app.chat.BizChatTools.saved', 'Saved')); } catch (e: any) { show(e?.message ?? 'Not saved', true); } finally { setBusy(false); } };
  if (!t) return <CScreen><CHeader title={$t('app.chat.BizChatTools.title', 'Business chat tools')} /><Text style={ct.small}>{no ?? $t('app.chat.BizChatTools.loading', 'Loading…')}</Text></CScreen>;
  const a = t.away;
  return <View style={{ flex: 1 }}><CScreen>
    <CHeader title={$t('app.chat.BizChatTools.title', 'Business chat tools')} sub={$t('app.chat.BizChatTools.sub', 'Replies and order for your customers')} />
    {t.parts.bizStats && st ? <CCard style={{ marginBottom: 12 }}><Text style={ct.h3}>{$t('app.chat.BizChatTools.last_7', 'Last 7 days')}</Text>
      <Text style={ct.small}>{st.chats} {$t('app.chat.BizChatTools.chats', 'chats')} · {st.received} {$t('app.chat.BizChatTools.received', 'received')} · {st.sent} {$t('app.chat.BizChatTools.sent', 'sent')} · {st.answered} {$t('app.chat.BizChatTools.answered', 'answered')}</Text></CCard> : null}
    {t.parts.bizGreeting ? <CCard style={{ marginBottom: 12 }}><View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}><Text style={ct.h3}>{$t('app.chat.BizChatTools.greeting', 'Greeting message')}</Text>
      <Switch accessibilityLabel={$t('app.chat.BizChatTools.greeting', 'Greeting message')} value={t.greeting.on} onValueChange={on => save({ greeting: { ...t.greeting, on } })} /></View>
      <CInput label={$t('app.chat.BizChatTools.greeting_hint', 'Sent once to somebody who writes for the first time')} value={t.greeting.text} maxLength={500} multiline onChangeText={text => setT({ ...t, greeting: { ...t.greeting, text } })} />
      <CBtn small kind="ghost" title={$t('app.chat.BizChatTools.save', 'Save')} disabled={busy} onPress={() => save({ greeting: t.greeting })} /></CCard> : null}
    {t.parts.bizAway ? <CCard style={{ marginBottom: 12 }}><View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}><Text style={ct.h3}>{$t('app.chat.BizChatTools.away', 'Away message')}</Text>
      <Switch accessibilityLabel={$t('app.chat.BizChatTools.away', 'Away message')} value={a.on} onValueChange={on => save({ away: { ...a, on } })} /></View>
      <CInput label={$t('app.chat.BizChatTools.away_hint', 'Sent outside your hours, once a day per chat')} value={a.text} maxLength={500} multiline onChangeText={text => setT({ ...t, away: { ...a, text } })} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: 8 }}>{DAYS.map((d, i) => <CBtn key={d} small kind={a.days.includes(i) ? 'aqua' : 'ghost'} title={d} onPress={() => setT({ ...t, away: { ...a, days: a.days.includes(i) ? a.days.filter(x => x !== i) : [...a.days, i].sort() } })} />)}</View>
      <View style={{ flexDirection: 'row', gap: 8 }}><View style={{ flex: 1 }}><CInput label={$t('app.chat.BizChatTools.opens', 'Opens (HH:MM)')} value={a.from} maxLength={5} onChangeText={from => setT({ ...t, away: { ...a, from } })} /></View>
        <View style={{ flex: 1 }}><CInput label={$t('app.chat.BizChatTools.closes', 'Closes (HH:MM)')} value={a.to} maxLength={5} onChangeText={to => setT({ ...t, away: { ...a, to } })} /></View></View>
      <Text style={ct.small}>{$t('app.chat.BizChatTools.india_time', 'Times are India time.')}</Text>
      <CBtn small kind="ghost" title={$t('app.chat.BizChatTools.save', 'Save')} disabled={busy} onPress={() => save({ away: a })} /></CCard> : null}
    {t.parts.bizReplies ? <CCard style={{ marginBottom: 12 }}><Text style={ct.h3}>{$t('app.chat.BizChatTools.replies', 'Saved replies')}</Text>
      {t.replies.map(r => <View key={r.short} style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 6 }}><Text style={[ct.small, { flex: 1 }]}>/{r.short} · {r.text}</Text>
        <CBtn small kind="ghost" title={$t('app.chat.BizChatTools.remove', 'Remove')} onPress={() => save({ replies: t.replies.filter(x => x.short !== r.short) })} /></View>)}
      <CInput label={$t('app.chat.BizChatTools.shortcut', 'Shortcut, e.g. thanks')} value={short} maxLength={20} onChangeText={x => setShort(slug(x))} />
      <CInput label={$t('app.chat.BizChatTools.reply', 'Reply')} value={reply} maxLength={1000} multiline onChangeText={setReply} />
      <CBtn small title={$t('app.chat.BizChatTools.add', 'Add')} disabled={busy || !short || !reply.trim()} onPress={() => { save({ replies: [...t.replies.filter(x => x.short !== short), { short, text: reply.trim() }] }); setShort(''); setReply(''); }} /></CCard> : null}
    {t.parts.bizLabels ? <CCard style={{ marginBottom: 12 }}><Text style={ct.h3}>{$t('app.chat.BizChatTools.labels', 'Chat labels')}</Text>
      <Text style={ct.small}>{$t('app.chat.BizChatTools.labels_hint', 'Only you see them. Put them on a chat from its menu.')}</Text>
      {t.labels.map(l => <View key={l.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 6 }}><View style={{ width: 12, height: 12, borderRadius: 6, backgroundColor: l.color }} /><Text style={[ct.small, { flex: 1 }]}>{l.name}</Text>
        <CBtn small kind="ghost" title={$t('app.chat.BizChatTools.remove', 'Remove')} onPress={() => save({ labels: t.labels.filter(x => x.id !== l.id) })} /></View>)}
      <CInput label={$t('app.chat.BizChatTools.new_label', 'New label, e.g. Paid')} value={label} maxLength={30} onChangeText={setLabel} />
      <CBtn small title={$t('app.chat.BizChatTools.add', 'Add')} disabled={busy || !slug(label)} onPress={() => { save({ labels: [...t.labels, { id: slug(label), name: label.trim(), color: '#16A34A' }] }); setLabel(''); }} /></CCard> : null}
  </CScreen>{toast}</View>;
}
