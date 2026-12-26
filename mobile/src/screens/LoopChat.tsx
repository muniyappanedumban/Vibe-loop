// R155 inside a Hush chat: tasks (LifeSync) and approvals (ApproveFlow). Server: loop_chat.py. Both OFF until an admin switches them on.
import { ListLoading, EmptyNote } from '../components/ListStates';
import { t as $t, useConfig } from '../lib/config';
import React, { useCallback, useState } from 'react';
import { ActivityIndicator, Linking, Share, Text, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, Screen, useToast } from '../components/UI';
import { withVault } from '../components/VaultGate';
import { call, useSession } from '../lib/api';
import { listLine } from '../lib/chatActs';
import { absUrl } from '../chat/media';
import { confirm } from '../lib/dialog';
import { dateTime } from '../lib/locale';

type U = { id: string; name: string } | null;
type Rec = { id: string; title: string; about: string; status: 'open' | 'doing' | 'done' | 'waiting' | 'approved' | 'rejected'; dueAt: number | null; mine: boolean; myTurn: boolean; hasFile?: boolean; file?: { url: string | null; name?: string | null } | null; by: U; people: { user: U; status: 'waiting' | 'yes' | 'no'; text: string }[] };
type List = { items: Rec[]; members: { id: string; name: string }[] };
const K = 'app.screens.LoopChat.';
const DAY = 86_400_000;
const statusName = (s: Rec['status']) => ({ open: $t(K + 'open', 'To do'), doing: $t(K + 'doing', 'In progress'), done: $t(K + 'done', 'Done'), waiting: $t(K + 'waiting', 'Waiting'), approved: $t(K + 'approved', 'Approved'), rejected: $t(K + 'rejected', 'Not approved') })[s];
const left = (u: U) => u?.name ?? $t(K + 'left', 'Somebody who left');
const on = (f: Record<string, unknown>, m: string) => f[m] === true && f[`hush.${m}`] === true;
/** The module's rows for a chat's info page: only what the admin has switched on. */
export function useChatModules(): { route: string; title: string; sub: string }[] {
  const f = useConfig(s => s.cfg.features) as Record<string, unknown>;
  return [...(on(f, 'lifeSync') ? [{ route: 'ChatTasks', title: $t(K + 'tasks', 'Tasks'), sub: $t(K + 'tasks_sub', 'Who does what, and by when') }] : []),
    ...(on(f, 'approveFlow') ? [{ route: 'ChatApprovals', title: $t(K + 'approvals', 'Approvals'), sub: $t(K + 'approvals_sub', 'Ask people here to approve something') }] : [])];
}
/** On a shared expense you paid: reminds everybody who still owes, once a day. */
export function RemindButton({ tabId, show }: { tabId: string; show: (m: string, k?: any) => void }) {
  const ok = useConfig(s => on(s.cfg.features as any, 'splitNow')); const [busy, setBusy] = useState(false);
  const go = async () => { setBusy(true); try { await call('POST', `/loop-chat/tabs/${tabId}/remind`); show($t(K + 'reminded', 'Reminder sent')); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  return ok ? <Btn small kind="ghost" title={$t(K + 'remind', 'Send a reminder')} disabled={busy} onPress={go} style={{ marginTop: 8 }} /> : null;
}

/** Shared expenses as text: only the person's own share, never anybody else's name or balance. */
export function ShareTabs({ rows }: { rows: { title: string; total: string; mine: string; settled: boolean }[] }) {
  const ok = useConfig(s => on(s.cfg.features as any, 'splitNow'));
  const text = rows.map(r => `${r.title}: ${r.total}${r.mine ? `, ${$t(K + 'my_share', 'my share')} ${r.mine}${r.settled ? ` (${$t(K + 'settled', 'settled')})` : ''}` : ''}`).join('\n');
  return ok && rows.length ? <Btn small kind="ghost" icon="send" title={$t(K + 'share_tabs', 'Share my expenses')} onPress={() => { Share.share({ message: text }).catch(() => {}); }} style={{ marginTop: S.md }} /> : null;
}

function ChatRecords({ chat, kind, navigation }: { chat: string; kind: 'tasks' | 'requests'; navigation?: any }) {
  const cid = encodeURIComponent(chat); const tasks = kind === 'tasks';
  const [d, setD] = useState<List | null>(null); const [err, setErr] = useState(''); const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const [title, setTitle] = useState(''); const [about, setAbout] = useState(''); const [who, setWho] = useState<string[]>([]); const [days, setDays] = useState(0); const [why, setWhy] = useState<Record<string, string>>({});
  const [files, setFiles] = useState<{ id: string; name: string }[] | null>(null); const [file, setFile] = useState<string | null>(null);      // a file that is in this chat already
  const lineOn = useConfig(s => (s.cfg.features as any).listPerson === true) && tasks, [line, setLine] = useState(''), [exact, setExact] = useState<number | null>(null), [asks, setAsks] = useState<string | null>(null); const mineId = useSession(s => s.activeId);      // listPerson (OFF): one line fills the form
  const read = (x: string) => { setLine(x); const r = listLine(x, d?.members ?? [], mineId ?? '', Date.now()); setTitle(r.title); setWho(r.who ? [r.who] : mineId && !r.asks && x.trim() ? [mineId] : []); setExact(r.dueAt); setDays(0); setAsks(r.asks); };
  const choose = () => run(async () => { const xs = await Promise.all((['files', 'media'] as const).map(k => call<{ items: any[] }>('GET', `/conv/${cid}/media?kind=${k}&limit=20`)));
    setFiles(xs.flatMap(x => x.items).map(m => ({ id: m.id, name: m.attachment?.name || m.caption || dateTime(new Date(m.at), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) }))); });
  const load = useCallback(() => { setErr(''); call<List>('GET', `/loop-chat/${cid}/${kind}`).then(setD).catch(e => setErr(e.message)); }, [cid, kind]);
  useFocusEffect(load);
  const run = async (f: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await f(); load(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const pick = (id: string) => setWho(w => tasks ? [id] : w.includes(id) ? w.filter(x => x !== id) : [...w, id].slice(0, 5));
  const add = () => run(async () => {
    await call('POST', `/loop-chat/${cid}/${kind}`, { title: title.trim(), about: about.trim(), ...(tasks ? { who: who[0], dueAt: exact ?? (days ? Date.now() + days * DAY : null) } : { reviewers: who, fileId: file }) });
    setLine(''); setExact(null); setAsks(null); setTitle(''); setAbout(''); setWho([]); setDays(0); setFile(null); setFiles(null);
  });
  const act = (r: Rec, body: object) => run(() => call('POST', `/loop-chat/${kind}/${r.id}`, body));
  const again = (r: Rec) => { setTitle(r.title); setAbout(r.about); setWho(r.people.flatMap(p => p.user && d?.members.some(m => m.id === p.user!.id) ? [p.user.id] : [])); show($t(K + 'copied', 'Copied to the form at the top')); };
  const del = async (r: Rec) => { if (await confirm({ title: $t(K + 'delete_q', 'Delete this?'), ok: $t(K + 'delete', 'Delete'), cancel: $t(K + 'keep', 'Keep'), destructive: true })) run(() => call('DELETE', `/loop-chat/${kind}/${r.id}`)); };
  return <View style={{ flex: 1 }}><Screen onRefresh={load}>
    <Header title={tasks ? $t(K + 'tasks', 'Tasks') : $t(K + 'approvals', 'Approvals')} sub={tasks ? $t(K + 'tasks_sub', 'Who does what, and by when') : $t(K + 'approvals_sub', 'Ask people here to approve something')} />
    {err ? <Card><Text style={T.body}>{err}</Text><Btn small kind="ghost" title={$t(K + 'try_again', 'Try again')} onPress={load} style={{ marginTop: 10 }} /></Card> : !d ? <ListLoading style={{ marginTop: 30 }} /> : <>
      <Card>
        {lineOn ? <><Field label={$t(K + 'in_a_line', 'In one line')} value={line} onChangeText={read} maxLength={160} placeholder={$t(K + 'in_a_line_eg', 'Power bank, for Arjun, by Friday')} />
          <Text style={[T.small, { marginBottom: S.md }]} accessibilityLiveRegion="polite">{asks ? $t(K + 'who_is', 'Who is {w}? Choose below.').replace('{w}', asks) : exact ? $t(K + 'by_day', 'By {d}').replace('{d}', dateTime(new Date(exact), { weekday: 'long', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })) : $t(K + 'line_how', 'Write a name and a day: it goes to that person.')}</Text></> : null}
        <Field label={tasks ? $t(K + 'new_task', 'New task') : $t(K + 'new_request', 'New request')} value={title} onChangeText={setTitle} maxLength={120} />
        <Field label={$t(K + 'about', 'Details (optional)')} value={about} onChangeText={setAbout} maxLength={600} multiline />
        <Text style={[T.small, { marginBottom: 6 }]}>{tasks ? $t(K + 'who', 'Who does it') : $t(K + 'reviewers', 'Reviewers, in order')}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>{d.members.map(m => <Chip key={m.id} label={!tasks && who.includes(m.id) ? `${who.indexOf(m.id) + 1}. ${m.name}` : m.name} active={who.includes(m.id)} onPress={() => pick(m.id)} />)}</View>
        {tasks ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>{([[0, $t(K + 'no_date', 'No date')], [1, $t(K + 'day', 'In 1 day')], [3, $t(K + 'days3', 'In 3 days')], [7, $t(K + 'week', 'In 1 week')]] as const).map(([n, l]) => <Chip key={n} label={l} active={days === n && !exact} onPress={() => { setExact(null); setDays(n); }} />)}</View> : null}
        {tasks ? null : !files ? <Btn small kind="ghost" title={$t(K + 'attach', 'Attach a file from this chat')} disabled={busy} onPress={choose} style={{ marginBottom: S.md }} />
          : !files.length ? <Text style={[T.small, { marginBottom: S.md }]}>{$t(K + 'no_files', 'There are no files in this chat yet.')}</Text>
          : <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: S.md }}>{files.map(f => <Chip key={f.id} label={f.name.slice(0, 40)} active={file === f.id} onPress={() => setFile(file === f.id ? null : f.id)} />)}</View>}
        <Btn title={$t(K + 'add', 'Add')} disabled={busy || !title.trim() || !who.length} onPress={add} />
      </Card>
      {tasks && navigation ? <Btn small kind="ghost" title={$t(K + 'files', 'Files shared in this chat')} onPress={() => navigation.navigate('ChatMedia', { id: chat })} style={{ marginTop: S.md }} /> : null}
      {!d.items.length ? <Text style={[T.small, { marginTop: S.md }]}>{$t(K + 'none', 'Nothing here yet.')}</Text> : d.items.map(r => <Card key={r.id} style={{ marginTop: S.md }}>
        <Text style={T.h3}>{r.title}</Text>
        <Text style={T.small}>{[statusName(r.status), r.dueAt ? dateTime(new Date(r.dueAt), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) : '', left(r.by)].filter(Boolean).join(' · ')}</Text>
        {r.about ? <Text style={[T.body, { marginTop: 6 }]}>{r.about}</Text> : null}
        {r.file ? <Btn small kind="ghost" title={r.file.name || $t(K + 'open_file', 'Open the file')} onPress={() => { if (!r.file!.url) return navigation?.navigate('ChatMedia', { id: chat }); Linking.openURL(absUrl(r.file!.url)!).catch(() => show($t(K + 'file_bad', 'The file could not be opened'), 'err')); }} style={{ marginTop: 6 }} />
          : r.hasFile ? <Text style={[T.small, { marginTop: 6 }]}>{$t(K + 'file_gone', 'The file isn’t available to you any more.')}</Text> : null}
        {r.people.map((p, i) => <Text key={i} style={[T.small, { marginTop: 4 }]}>{tasks ? `${$t(K + 'does', 'Does it')}: ${left(p.user)}` : `${i + 1}. ${left(p.user)}: ${p.status === 'yes' ? statusName('approved') : p.status === 'no' ? statusName('rejected') : statusName('waiting')}${p.text ? ` · ${p.text}` : ''}`}</Text>)}
        {!tasks && r.myTurn ? <View style={{ marginTop: S.md }}><Field label={$t(K + 'why', 'Comment (needed to say no)')} value={why[r.id] ?? ''} onChangeText={v => setWhy({ ...why, [r.id]: v })} maxLength={300} /></View> : null}
        <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}>
          {tasks && (r.mine || r.myTurn) ? (['open', 'doing', 'done'] as const).map(x => <Chip key={x} label={statusName(x)} active={r.status === x} onPress={() => { if (r.status !== x) act(r, { status: x }); }} />) : null}
          {!tasks && r.myTurn ? <><Btn small title={$t(K + 'approve', 'Approve')} disabled={busy} onPress={() => act(r, { approve: true, text: (why[r.id] ?? '').trim() })} />
            <Btn small kind="danger" title={$t(K + 'refuse', 'Say no')} disabled={busy || !(why[r.id] ?? '').trim()} onPress={() => act(r, { approve: false, text: why[r.id].trim() })} /></> : null}
          {!tasks && r.mine ? <Btn small kind="ghost" title={$t(K + 'again', 'Use again')} disabled={busy} onPress={() => again(r)} /> : null}
          {r.mine && r.status !== 'approved' && r.status !== 'rejected' ? <Btn small kind="ghost" title={$t(K + 'delete', 'Delete')} disabled={busy} onPress={() => del(r)} /> : null}</View>
      </Card>)}
    </>}
  </Screen>{toast}</View>;
}
function ChatTasksScreen({ route, navigation }: any) { return <ChatRecords chat={String(route?.params?.convId ?? '')} kind="tasks" navigation={navigation} />; }
export const ChatTasks = withVault('ChatTasks', ChatTasksScreen);
function ChatApprovalsScreen({ route, navigation }: any) { return <ChatRecords chat={String(route?.params?.convId ?? '')} kind="requests" navigation={navigation} />; }
export const ChatApprovals = withVault('ChatApprovals', ChatApprovalsScreen);
