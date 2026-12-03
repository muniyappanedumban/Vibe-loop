import { t as $t, useConfig } from '../lib/config';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { call, online, useSession } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { dateText, inOrder, isMine, tagsOf, timeText, whenOf } from '../lib/plans';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Segmented, useToast } from '../components/UI';

type Note = { id: string; owner?: string; title?: string | null; body?: string | null; url?: string | null; tags?: string[]; pinned?: boolean; private?: boolean };
type Plan = { id: string; owner?: string; title: string; at: number; yearly?: boolean; location?: string | null };
type Task = { id: string; owner?: string; title: string; done: boolean; due?: number | null };
type Tab = 'notes' | 'plans' | 'tasks';
const PATH: Record<Tab, string> = { notes: '/me/notes', plans: '/me/planner/events', tasks: '/me/planner/tasks' };
const usePlansOn = () => useConfig(c => (c.cfg.features as any).myPlans === true);

/** The row in Settings that opens it. */
export function MyPlansRow({ navigation }: any) {
  return usePlansOn() ? <Card style={{ marginBottom: 12 }}><Row icon="calendar" title={$t("app.screens.MyPlans.title", "Notes & plans")} sub={$t("app.screens.MyPlans.row_sub", "Your notes, dates and to-dos")} onPress={() => navigation.navigate('MyPlans')} /></Card> : null;
}

export function MyPlans() {
  const on = usePlansOn(); const me = useSession(s => s.activeId); const { toast, show } = useToast();
  const [tab, setTab] = useState<Tab>('notes'); const [items, setItems] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const [edit, setEdit] = useState<Note | 'new' | null>(null); const [sure, setSure] = useState<string | null>(null); const [busy, setBusy] = useState(false); const turn = useRef(0);
  const load = useCallback(() => {
    const mine = ++turn.current, who = scope(); setErr(null); if (!on || !online()) return;
    call<{ items: any[] }>('GET', PATH[tab]).then(r => { if (mine === turn.current && same(who)) setItems(r.items ?? []); }).catch(e => { if (mine === turn.current && same(who)) setErr(e.message); });
  }, [tab, on, me]);
  const again = useRef(load); again.current = load;   // after a save: the list that is open now, not the one it was saved from
  useEffect(() => { setItems(null); setEdit(null); setSure(null); load(); }, [load]);
  /** Resolves true when it was saved, so a form empties only then. */
  const run = async (method: string, path: string, body?: any) => {
    if (busy) return false; setBusy(true); const who = scope();
    try { await call(method, path, body); if (same(who)) { setSure(null); again.current(); } return true; } catch (e: any) { if (same(who)) show(e.message, 'err'); return false; } finally { setBusy(false); }
  };
  const remove = (id: string, go: () => void) => sure === id
    ? <View style={{ flexDirection: 'row', gap: S.sm }}><Btn small kind="danger" disabled={busy} title={$t("app.screens.MyPlans.yes_remove", "Yes, remove")} onPress={go} /><Btn small kind="ghost" title={$t("app.screens.MyPlans.keep", "Keep")} onPress={() => setSure(null)} /></View>
    : <Btn small kind="ghost" title={$t("app.screens.MyPlans.remove", "Remove")} onPress={() => setSure(id)} />;
  if (!on) return <Screen><Header title={$t("app.screens.MyPlans.title", "Notes & plans")} /><Card><Text style={T.body}>{$t("app.screens.MyPlans.off", "This isn’t available right now.")}</Text></Card></Screen>;
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.MyPlans.title", "Notes & plans")} />
      <Segmented style={{ marginBottom: S.md }} value={tab} onChange={setTab} options={[{ key: 'notes', label: $t("app.screens.MyPlans.notes", "Notes") }, { key: 'plans', label: $t("app.screens.MyPlans.plans", "Plans") }, { key: 'tasks', label: $t("app.screens.MyPlans.tasks", "To-dos") }]} />
      {!items ? <LoadState loading={!err && online()} err={err} offline={!online()} onRetry={load} /> : <>
        {tab === 'notes' ? (edit ? <NoteForm key={edit === 'new' ? 'new' : edit.id} note={edit === 'new' ? null : edit} busy={busy} done={() => setEdit(null)}
          save={async b => { if (await run(edit === 'new' ? 'POST' : 'PATCH', edit === 'new' ? '/me/notes' : `/me/notes/${me}/${edit.id}`, b)) setEdit(null); }} />
          : <Btn title={$t("app.screens.MyPlans.new_note", "New note")} icon="plus" onPress={() => setEdit('new')} />)
          : tab === 'plans' ? <PlanForm busy={busy} save={b => run('POST', '/me/planner/events', b)} /> : <TaskForm busy={busy} save={b => run('POST', '/me/planner/tasks', b)} />}
        <View style={{ height: S.md }} />
        {err ? <LoadState err={err} onRetry={load} /> : null}
        {!items.length ? <Text style={T.small}>{$t("app.screens.MyPlans.empty", "Nothing here yet.")}</Text> : null}
        {tab === 'notes' ? items.map((n: Note) => <Card key={n.id} style={{ marginBottom: S.sm, gap: S.sm }}>
          <Text style={T.h3}>{n.title || (n.private ? $t("app.screens.MyPlans.private_note", "Private note") : n.url || (n.body ?? '').slice(0, 60))}</Text>
          {n.private ? <Text style={T.small}>{$t("app.screens.MyPlans.private_hint", "Private. Open it to read.")}</Text> : n.body ? <Text selectable style={T.body} numberOfLines={6}>{n.body}</Text> : null}
          {n.url && !n.private ? <Text selectable style={T.small}>{n.url}</Text> : null}
          {n.tags?.length ? <Text style={T.small}>{n.tags.map(x => `#${x}`).join(' ')}</Text> : null}
          {isMine(n, me) ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small kind="ghost" title={$t("app.screens.MyPlans.open", "Open")} onPress={() => setEdit(n)} />
            <Btn small kind="ghost" disabled={busy} title={n.pinned ? $t("app.screens.MyPlans.unpin", "Unpin") : $t("app.screens.MyPlans.pin", "Pin")} onPress={() => run('PATCH', `/me/notes/${me}/${n.id}`, { pinned: !n.pinned })} />{remove(n.id, () => run('DELETE', `/me/notes/${n.id}`))}</View>
            : <Text style={T.small}>{$t("app.screens.MyPlans.shared", "Shared with you")}</Text>}
        </Card>) : null}
        {tab === 'plans' ? inOrder(items as Plan[], Date.now()).map(e => <Card key={e.id} style={{ marginBottom: S.sm, gap: S.sm }}>
          <Text style={T.h3}>{e.title}</Text><Text style={T.small}>{[new Date(e.at).toLocaleString('en-IN', { day: 'numeric', month: 'long', ...(e.yearly ? {} : { year: 'numeric' }), hour: 'numeric', minute: '2-digit' }), e.yearly ? $t("app.screens.MyPlans.yearly", "every year") : '', e.location].filter(Boolean).join(' · ')}</Text>
          {isMine(e, me) ? remove(e.id, () => run('DELETE', `/me/planner/events/${e.id}`)) : <Text style={T.small}>{$t("app.screens.MyPlans.shared", "Shared with you")}</Text>}
        </Card>) : null}
        {tab === 'tasks' ? items.map((t: Task) => <Card key={t.id} style={{ marginBottom: S.sm, gap: S.sm }}>
          <Text style={[T.h3, t.done && { textDecorationLine: 'line-through' }]}>{t.title}</Text>
          {t.due ? <Text style={T.small}>{new Date(t.due).toLocaleDateString('en-IN', { day: 'numeric', month: 'long' })}</Text> : null}
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small kind={t.done ? 'ghost' : 'lime'} disabled={busy} title={t.done ? $t("app.screens.MyPlans.not_done", "Not done") : $t("app.screens.MyPlans.done", "Done")} onPress={() => run('PATCH', `/me/planner/tasks/${t.owner ?? me}/${t.id}`, { done: !t.done })} />
            {isMine(t, me) ? remove(t.id, () => run('DELETE', `/me/planner/tasks/${t.id}`)) : null}</View>
        </Card>) : null}
      </>}
    </Screen>{toast}</View>
  );
}

function NoteForm({ note, busy, save, done }: { note: Note | null; busy: boolean; save: (b: any) => void; done: () => void }) {
  const [title, setTitle] = useState(note?.title ?? ''); const [body, setBody] = useState(note?.body ?? ''); const [tags, setTags] = useState((note?.tags ?? []).join(' ')); const [priv, setPriv] = useState(!!note?.private);
  const full = !!(title.trim() || body.trim() || note?.url);
  return <Card style={{ gap: S.sm }}>
    <Field label={$t("app.screens.MyPlans.f_title", "Title")} value={title} onChangeText={setTitle} maxLength={120} />
    <Field label={$t("app.screens.MyPlans.f_note", "Note")} value={body} onChangeText={setBody} maxLength={10000} multiline />
    <Field label={$t("app.screens.MyPlans.f_tags", "Tags (optional)")} value={tags} onChangeText={setTags} maxLength={200} autoCapitalize="none" />
    {note ? null : <View style={{ flexDirection: 'row' }}><Chip label={$t("app.screens.MyPlans.make_private", "Private: hidden in the list and in Search")} active={priv} onPress={() => setPriv(!priv)} /></View>}
    <View style={{ flexDirection: 'row', gap: S.sm }}><Btn small title={$t("app.screens.MyPlans.save", "Save")} disabled={busy || !full} onPress={() => { const t = tagsOf(tags); save({ title: title.trim() || null, body: body.trim() ? body : null, ...(t.join() !== (note?.tags ?? []).join() ? { tags: t } : {}), ...(!note && priv ? { private: true } : {}) }); }} />
      <Btn small kind="ghost" title={$t("app.screens.MyPlans.cancel", "Cancel")} onPress={done} /></View>
  </Card>;
}

function PlanForm({ busy, save }: { busy: boolean; save: (b: any) => Promise<boolean> }) {
  const [start] = useState(() => new Date(Date.now() + 3_600_000)); const [title, setTitle] = useState(''); const [date, setDate] = useState(dateText(start)); const [time, setTime] = useState(timeText(start)); const [yearly, setYearly] = useState(false);
  const at = whenOf(date, time);
  return <Card style={{ gap: S.sm }}>
    <Field label={$t("app.screens.MyPlans.f_plan", "What is it?")} value={title} onChangeText={setTitle} maxLength={120} />
    <Field label={$t("app.screens.MyPlans.f_date", "Date (day/month/year)")} value={date} onChangeText={setDate} maxLength={10} keyboardType="numbers-and-punctuation" />
    <Field label={$t("app.screens.MyPlans.f_time", "Time (24 hours, like 18:30)")} value={time} onChangeText={setTime} maxLength={5} keyboardType="numbers-and-punctuation" />
    {at === null ? <Text accessibilityRole="alert" style={T.small}>{$t("app.screens.MyPlans.bad_date", "Check the date and time.")}</Text> : null}
    <View style={{ flexDirection: 'row' }}><Chip label={$t("app.screens.MyPlans.birthday", "Birthday, every year")} active={yearly} onPress={() => setYearly(!yearly)} /></View>
    <Btn small title={$t("app.screens.MyPlans.add", "Add")} disabled={busy || !title.trim() || at === null} onPress={async () => { if (await save({ title: title.trim(), at, kind: yearly ? 'birthday' : 'event' })) setTitle(''); }} />
  </Card>;
}

function TaskForm({ busy, save }: { busy: boolean; save: (b: any) => Promise<boolean> }) {
  const [title, setTitle] = useState('');
  return <Card style={{ gap: S.sm }}><Field label={$t("app.screens.MyPlans.f_task", "What needs doing?")} value={title} onChangeText={setTitle} maxLength={200} />
    <Btn small title={$t("app.screens.MyPlans.add", "Add")} disabled={busy || !title.trim()} onPress={async () => { if (await save({ title: title.trim() })) setTitle(''); }} /></Card>;
}
