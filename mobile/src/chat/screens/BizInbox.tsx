// Shared business inbox (41 decisions #31; server: backend/app/biz_inbox.py, features.bizInbox OFF). A business's team answers the chats
// whose customers said yes. Those chats are not end-to-end encrypted while shared, and both the chat and this screen say so.
import { sayWith } from '../../lib/sayWith';
import { vfs } from '../../theme/tokens';
import React, { useCallback, useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { CScreen, CHeader, CCard, CBtn, CInput, CNotReady, CRow, CSegmented, useCToast, ct } from '../ui';
import { Again } from '../Again';
import { CC } from '../theme';
import { S } from '../../theme/tokens';
import { call } from '../../lib/api';
import { useNewest } from '../../lib/newest';
import { confirm } from '../../lib/dialog';
import { t as $t, useConfig } from '../../lib/config';
import { dateTime } from '../../lib/locale';

type Who = { id: string; name: string; handle: string } | null;
type Line = { id: string; from: 'business' | 'customer'; team: boolean; text: string; file: string | null; at: number };
type Item = { id: string; customer: Who; assignee: Who; last: Line | null; waiting: boolean; since: number };
type Box = { business: string; role: string; canAssign: boolean; me: string; items: Item[]; team: (NonNullable<Who> & { role: string })[] };
type One = { id: string; customer: Who; assignee: Who; since: number; messages: Line[]; more: boolean };
type Log = { at: number; act: string; by: Who; to: Who };
export const useInboxOn = () => useConfig(x => (x.cfg.features as any).bizInbox === true);
const PLAIN = () => $t('app.chat.BizInbox.plain', 'Your team can read these chats. They are not end-to-end encrypted while shared, and each customer agreed to it.');
const said = (e: any) => e?.message ?? $t('app.chat.BizInbox.failed', 'That didn’t work. Try again.');
const words = (m: Line | null) => (!m ? $t('app.chat.BizInbox.nothing_yet', 'No message since they agreed') : m.text || m.file || '');

export function BizInbox({ navigation }: any) {
  const on = useInboxOn(); const [box, setBox] = useState<Box | null>(null); const [no, setNo] = useState<string | null>(null); const [f, setF] = useState<'all' | 'mine' | 'free'>('all');
  const ask = useNewest(); const load = useCallback(() => { if (on) ask(call<Box>('GET', `/biz-inbox?filter=${f}`), x => { setBox(x); setNo(null); }, e => setNo(said(e))); }, [on, f]);
  useFocusEffect(useCallback(() => { load(); const h = setInterval(load, 20_000); return () => clearInterval(h); }, [load]));
  const title = $t('app.chat.BizInbox.title', 'Team inbox');
  if (!on) return <CScreen><CHeader title={title} /><CNotReady what={$t('app.chat.BizInbox.off', 'The team inbox is switched off')} why={$t('app.chat.BizInbox.off_why', "LoopVib hasn't turned this on yet.")} /></CScreen>;
  return <CScreen>
    <CHeader title={title} sub={box?.business} />
    <Text style={[ct.small, { marginBottom: S.md }]}>{PLAIN()}</Text>
    {no && !box ? <CCard><Text style={ct.small}>{no}</Text><CBtn small kind="ghost" title={$t('app.chat.BizInbox.retry', 'Try again')} onPress={load} /></CCard> : null}
    {box ? <CSegmented value={f} onChange={setF} style={{ marginBottom: S.md }} options={[{ key: 'all', label: $t('app.chat.BizInbox.all', 'All') }, { key: 'mine', label: $t('app.chat.BizInbox.mine', 'Mine') }, { key: 'free', label: $t('app.chat.BizInbox.free', 'Nobody’s') }]} /> : !no ? <Text style={ct.small}>{$t('app.chat.BizInbox.loading', 'Loading…')}</Text> : null}
    {box && !box.items.length ? <CCard><Text style={ct.small}>{$t('app.chat.BizInbox.empty', 'No chats here. The business owner opens a customer’s chat and taps “Share with my team” above the message box.')}</Text></CCard> : null}
    {box?.items.map(x => <CRow key={x.id} icon="chats" title={x.customer?.name ?? '…'} onPress={() => navigation.navigate('BizInboxChat', { id: x.id })}
      sub={`${x.waiting ? $t('app.chat.BizInbox.waiting', 'Waiting for an answer') + ' · ' : ''}${x.assignee ? x.assignee.name : $t('app.chat.BizInbox.nobody', 'Nobody yet')} · ${words(x.last)}`} />)}
  </CScreen>;
}

const ACT = (a: string) => ({ asked: $t('app.chat.BizInbox.act_asked', 'asked to share the chat'), agreed: $t('app.chat.BizInbox.act_agreed', 'agreed'), refused: $t('app.chat.BizInbox.act_refused', 'said no'), stopped: $t('app.chat.BizInbox.act_stopped', 'stopped sharing'),
  replied: $t('app.chat.BizInbox.act_replied', 'replied'), assigned: $t('app.chat.BizInbox.act_assigned', 'gave the chat to'), freed: $t('app.chat.BizInbox.act_freed', 'handed the chat back') } as Record<string, string>)[a] ?? a;

export function BizInboxChat({ navigation, route }: any) {
  const id: string = route.params?.id ?? ''; const on = useInboxOn(); const { toast, show } = useCToast();
  const [d, setD] = useState<One | null>(null); const [box, setBox] = useState<Box | null>(null); const [no, setNo] = useState<string | null>(null);
  const [text, setText] = useState(''); const [busy, setBusy] = useState(false); const [pick, setPick] = useState(false); const [log, setLog] = useState<Log[] | null>(null); const [older, setOlder] = useState<Line[]>([]); const [more, setMore] = useState<boolean | null>(null);
  const load = useCallback(() => { if (!on) return; call<One>('GET', `/biz-inbox/${id}`).then(x => { setD(x); setNo(null); }).catch(e => { setNo(said(e)); if (e?.status === 404 || e?.status === 403) setD(null); }); call<Box>('GET', '/biz-inbox').then(setBox).catch(() => {}); }, [on, id]);
  useFocusEffect(useCallback(() => { load(); const h = setInterval(load, 10_000); return () => clearInterval(h); }, [load]));
  if (!on || !d) return <CScreen><CHeader title={$t('app.chat.BizInbox.title', 'Team inbox')} />{no ? <Again text={no} onPress={load} /> : <Text style={ct.small}>{$t('app.chat.BizInbox.loading', 'Loading…')}</Text>}</CScreen>;
  const run = async (fn: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await fn(); load(); } catch (e) { show(said(e), true); } finally { setBusy(false); } };
  const mine = d.assignee?.id === box?.me; const taken = !!d.assignee && !mine; const give = (userId: string | null) => run(async () => { await call('POST', `/biz-inbox/${id}/assign`, { userId }); setPick(false); });
  const seen = new Set(d.messages.map(m => m.id)); const all = [...older.filter(m => !seen.has(m.id)), ...d.messages];
  const back = () => run(async () => { const x = await call<One>('GET', `/biz-inbox/${id}?before=${all[0].at}`); setOlder([...x.messages, ...all]); setMore(x.more); });
  return <View style={{ flex: 1 }}><CScreen>
    <CHeader title={d.customer?.name ?? ''} sub={d.assignee ? sayWith($t('app.chat.BizInbox.answered_by', 'Answered by {x}'), d.assignee.name) : $t('app.chat.BizInbox.nobody', 'Nobody yet')} />
    <Text style={[ct.small, { marginBottom: S.sm }]}>{PLAIN()}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.md }}>
      {!d.assignee && box ? <CBtn small title={$t('app.chat.BizInbox.take', 'I’ll answer')} disabled={busy} onPress={() => give(box.me)} /> : null}
      {mine ? <CBtn small kind="ghost" title={$t('app.chat.BizInbox.hand_back', 'Hand back')} disabled={busy} onPress={() => give(null)} /> : null}
      {box?.canAssign ? <CBtn small kind="ghost" title={$t('app.chat.BizInbox.give', 'Give to…')} onPress={() => setPick(v => !v)} /> : null}
      {box?.canAssign ? <CBtn small kind="ghost" title={$t('app.chat.BizInbox.log', 'Log')} onPress={() => (log ? setLog(null) : run(async () => setLog((await call<{ items: Log[] }>('GET', `/biz-inbox/${id}/log`)).items)))} /> : null}
    </View>
    {pick && box ? <CCard style={{ marginBottom: S.md }}>{box.team.map(p => <CRow key={p.id} icon="user" title={p.name} sub={p.role.replace(/_/g, ' ')} onPress={() => give(p.id)} />)}</CCard> : null}
    {log ? <CCard style={{ marginBottom: S.md }}>{log.map((x, i) => <Text key={i} style={ct.small}>{dateTime(x.at)} · {x.by?.name ?? $t('app.chat.BizInbox.gone', 'Someone who left')} {ACT(x.act)}{x.to ? ` ${x.to.name}` : ''}</Text>)}</CCard> : null}
    {(more ?? d.more) && all.length ? <CBtn small kind="ghost" title={$t('app.chat.BizInbox.older', 'Older messages')} disabled={busy} onPress={back} /> : null}
    {!all.length ? <Text style={ct.small}>{$t('app.chat.BizInbox.only_after', 'You see only what is written after the customer agreed. Nothing yet.')}</Text> : null}
    {all.map(m => <View key={m.id} style={{ alignSelf: m.from === 'business' ? 'flex-end' : 'flex-start', maxWidth: '85%', marginBottom: S.sm, borderRadius: 14, padding: S.md, backgroundColor: m.from === 'business' ? CC.tealSoft : CC.surface }}>
      <Text style={{ color: CC.ink }}>{m.text || `${m.file} · ${$t('app.chat.BizInbox.file_in_chat', 'the owner can open it in the chat')}`}</Text>
      <Text style={[ct.small, { fontSize: vfs(10) }]}>{dateTime(m.at)}{m.team ? ` · ${$t('app.chat.BizInbox.team', 'Team')}` : ''}</Text></View>)}
    {taken ? <Text style={ct.small}>{$t('app.chat.BizInbox.taken', 'Someone else is answering this chat.')}</Text> : <View style={{ marginTop: S.sm }}>
      <CInput label={$t('app.chat.BizInbox.reply', 'Reply as the business')} value={text} onChangeText={setText} maxLength={4000} multiline />
      <CBtn title={$t('app.chat.BizInbox.send', 'Send')} disabled={busy || !text.trim()} onPress={() => run(async () => { await call('POST', `/biz-inbox/${id}/reply`, { text: text.trim() }); setText(''); })} /></View>}
  </CScreen>{toast}</View>;
}

type Where = { status: 'none' | 'asked' | 'on' | 'no' | 'off' | 'paused'; side: 'business' | 'customer' | null; canAsk: boolean };
/** The line in a chat that a business shares (or asks to share) with its team: what it means, and the way out, for both people. */
export function TeamInboxBar({ convId, stamp }: { convId: string; stamp?: unknown }) {
  const on = useInboxOn(); const [w, setW] = useState<Where | null>(null); const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  const load = useCallback(() => call<Where>('GET', `/conv/${convId}/team-inbox`).then(setW).catch(() => setW(null)), [convId]);
  useEffect(() => { if (on) load(); else setW(null); }, [on, load, stamp]);
  if (!on || !w || (!['asked', 'on', 'paused'].includes(w.status) && !w.canAsk)) return null;
  const run = async (m: 'POST' | 'DELETE', path: string, body?: unknown) => { if (busy) return; setBusy(true); setErr(''); try { await call(m, `/conv/${convId}/team-inbox${path && `/${path}`}`, body); } catch (e) { setErr(said(e)); } finally { setBusy(false); load(); } };
  const ask = async () => { if (await confirm({ title: $t('app.chat.BizInbox.ask_title', 'Share this chat with your team?'), message: $t('app.chat.BizInbox.ask_body', 'We ask the customer first. If they agree, your team can read and answer what is written from then on, and the chat is not end-to-end encrypted while it is shared.'), ok: $t('app.chat.BizInbox.ask_go', 'Ask the customer') })) run('POST', ''); };
  if (w.canAsk) return <View style={{ alignItems: 'flex-start', marginBottom: S.sm }}><CBtn small kind="ghost" title={$t('app.chat.BizInbox.ask', 'Share with my team')} disabled={busy} onPress={ask} />{err ? <Text style={ct.small}>{err}</Text> : null}</View>;
  const cus = w.side === 'customer'; const asking = w.status === 'asked';
  return <View accessibilityRole="alert"><CCard style={{ marginBottom: S.sm }}>
    <Text style={ct.small}>{asking ? (cus ? $t('app.chat.BizInbox.they_ask', 'This business wants its team to read and answer this chat. If you agree, new messages here are not end-to-end encrypted. Earlier messages stay private.') : $t('app.chat.BizInbox.you_asked', 'You asked to share this chat with your team. Waiting for the customer.'))
      : cus ? $t('app.chat.BizInbox.shared_customer', 'People who work at this business can read and answer this chat. New messages are not end-to-end encrypted.') : $t('app.chat.BizInbox.shared_owner', 'Your team can read and answer this chat. New messages are not end-to-end encrypted.')}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
      {asking && cus ? <><CBtn small title={$t('app.chat.BizInbox.agree', 'Agree')} disabled={busy} onPress={() => run('POST', 'answer', { yes: true })} /><CBtn small kind="ghost" title={$t('app.chat.BizInbox.refuse', 'No')} disabled={busy} onPress={() => run('POST', 'answer', { yes: false })} /></>
        : <CBtn small kind="ghost" title={asking ? $t('app.chat.BizInbox.cancel_ask', 'Take it back') : $t('app.chat.BizInbox.stop', 'Stop sharing')} disabled={busy} onPress={() => run('DELETE', '')} />}
    </View>{err ? <Text style={ct.small}>{err}</Text> : null}</CCard></View>;
}
