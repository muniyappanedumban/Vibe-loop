import { t as $t, useConfig } from '../lib/config';
import { OnMap } from '../components/OnMap';
import { usePulled } from '../lib/usePulled';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { call, online, useSession } from '../lib/api';
import { useSectionOn } from '../lib/useSection';
import { same, scope } from '../lib/accountScope';
import { itemId, useCatalogOn } from '../lib/catalog10k';
import { dateText, inOrder, isMine, tabOf, tagsOf, timeText, whenOf } from '../lib/plans';
import { Answers, ExportNotes, Folders, People, ShareWith, type Folder } from './planShare';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Segmented, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { Mo } from '../lib/motionKit';
import { dateTime, date as fmtDate } from '../lib/locale';

type Note = { id: string; owner?: string; title?: string | null; body?: string | null; url?: string | null; tags?: string[]; pinned?: boolean; private?: boolean; remindAt?: number | null; folder?: string | null; shared?: string[] };
type Plan = { id: string; owner?: string; title: string; at: number; yearly?: boolean; location?: string | null; guests?: string[]; rsvp?: Record<string, string>; myRsvp?: string | null };
type Task = { id: string; owner?: string; title: string; done: boolean; due?: number | null; remindAt?: number | null; shared?: string[] };
type Invite = { kind: 'event' | 'task' | 'note'; id: string; title?: string | null; at?: number | null; owner: string; ownerName?: string };
type Tab = 'notes' | 'plans' | 'tasks';
const PATH: Record<Tab, string> = { notes: '/me/notes', plans: '/me/planner/events', tasks: '/me/planner/tasks' };
const usePlansOn = () => useConfig(c => (c.cfg.features as any).myPlans === true);

/** The row in Settings that opens it. */
export function MyPlansRow({ navigation }: any) {
  return usePlansOn() ? <Card style={{ marginBottom: 12 }}><Row icon="calendar" title={$t("app.screens.MyPlans.title", "Notes & plans")} sub={$t("app.screens.MyPlans.row_sub", "Your notes, dates and to-dos")} onPress={() => navigation.navigate('MyPlans')} /></Card> : null;
}

/** S20.7: the older pages keep what only they have (search, the calendar file, timers). Same notes, dates and to-dos on the server. */
const OLDER: Record<Tab, [string, string, string]> = { notes: ['Notes', 'find_notes', 'Search your notes'], plans: ['Calendar', 'calendar', 'Calendar and calendar file'], tasks: ['Tasks', 'find_tasks', 'Search your to-dos'] };
function MoreOf({ tab, navigation }: { tab: Tab; navigation: any }) {
  const [to, key, words] = OLDER[tab]; const page = useSectionOn(to), timers = useSectionOn('Timers');
  return page || timers ? <Card style={{ marginTop: S.md }}>
    {page ? <Row icon={tab === 'plans' ? 'calendar' : 'search'} title={$t(`app.screens.MyPlans.${key}`, words)} onPress={() => navigation.navigate(to)} /> : null}
    {timers ? <Row icon="clock" title={$t("app.screens.MyPlans.timers", "Timers")} onPress={() => navigation.navigate('Timers')} /> : null}
  </Card> : null;
}

export function MyPlans({ route, navigation }: any) {
  const on = usePlansOn(); const me = useSession(s => s.activeId); const { toast, show } = useToast();
  const [tab, setTab] = useState<Tab>(tabOf(route?.params) ?? 'notes'); useEffect(() => { const t = tabOf(route?.params); if (t) setTab(t); }, [route?.params]); const [items, setItems] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const [edit, setEdit] = useState<Note | 'new' | null>(null); const [sure, setSure] = useState<string | null>(null); const [busy, setBusy] = useState(false); const turn = useRef(0);
  const [folders, setFolders] = useState<Folder[]>([]); const [folder, setFolder] = useState<string | null>(null);
  const load = useCallback(() => {
    const mine = ++turn.current, who = scope(); setErr(null); if (!on || !online()) return;
    call<{ items: any[]; folders?: Folder[] }>('GET', PATH[tab]).then(r => { if (mine === turn.current && same(who)) { setItems(r.items ?? []); const f = r.folders ?? []; setFolders(f); setFolder(x => (f.some(y => y.id === x) ? x : null)); } }).catch(e => { if (mine === turn.current && same(who)) setErr(e.message); });
  }, [tab, on, me]);
  const again = useRef(load); again.current = load;   // after a save: the list that is open now, not the one it was saved from
  usePulled(load);
  useEffect(() => { setItems(null); setEdit(null); setSure(null); setFolders([]); setFolder(null); load(); }, [load]);
  /** Resolves true when it was saved, so a form empties only then. */
  const run = async (method: string, path: string, body?: any) => {
    if (busy) return false; setBusy(true); const who = scope();
    try { await call(method, path, body); if (same(who)) { setSure(null); again.current(); } return true; } catch (e: any) { if (same(who)) show(e.message, 'err'); return false; } finally { setBusy(false); }
  };
  const remove = (id: string, go: () => void) => sure === id
    ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small kind="danger" disabled={busy} title={$t("app.screens.MyPlans.yes_remove", "Yes, remove")} onPress={go} /><Btn small kind="ghost" title={$t("app.screens.MyPlans.keep", "Keep")} onPress={() => setSure(null)} /></View>
    : <Btn small kind="ghost" title={$t("app.screens.MyPlans.remove", "Remove")} onPress={() => setSure(id)} />;
  const theirs = (x: { id: string; owner?: string }, base: string) => <View style={{ gap: S.sm }}><Text style={T.small}>{$t("app.screens.MyPlans.shared", "Shared with you")}</Text>{remove(x.id, () => run('POST', `${base}/invites/${x.owner}/${x.id}`, { accept: false }))}</View>;   // out of my list; the owner keeps it
  const inFolder: Note[] = folder ? (items ?? []).filter((n: Note) => isMine(n, me) && n.folder === folder) : items ?? [];
  if (!on) return <Screen><Header title={$t("app.screens.MyPlans.title", "Notes & plans")} /><OffNote text={$t("app.screens.MyPlans.off", "This isn’t available right now.")} of={['myPlans']} /></Screen>;
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.MyPlans.title", "Notes & plans")} />
      <Segmented style={{ marginBottom: S.md }} value={tab} onChange={setTab} options={[{ key: 'notes', label: $t("app.screens.MyPlans.notes", "Notes") }, { key: 'plans', label: $t("app.screens.MyPlans.plans", "Plans") }, { key: 'tasks', label: $t("app.screens.MyPlans.tasks", "To-dos") }]} />
      <Invites key={tab === 'notes' ? 'notes' : 'planner'} base={tab === 'notes' ? '/me/notes' : '/me/planner'} show={show} changed={() => again.current()} />
      {!items ? <LoadState loading={!err && online()} err={err} offline={!online()} onRetry={load} /> : <>
        {tab === 'notes' ? (edit ? <NoteForm key={edit === 'new' ? 'new' : edit.id} note={edit === 'new' ? null : edit} theirs={edit !== 'new' && !isMine(edit, me)} folders={folders} folder={folder} busy={busy} done={() => setEdit(null)}
          save={async b => { if (await run(edit === 'new' ? 'POST' : 'PATCH', edit === 'new' ? '/me/notes' : `/me/notes/${edit.owner ?? me}/${edit.id}`, b)) setEdit(null); }} />
          : <Btn title={$t("app.screens.MyPlans.new_note", "New note")} icon="plus" onPress={() => setEdit('new')} />)
          : tab === 'plans' ? <PlanForm busy={busy} save={b => run('POST', '/me/planner/events', b)} /> : <TaskForm busy={busy} save={b => run('POST', '/me/planner/tasks', b)} />}
        {tab === 'notes' && !edit ? <Folders list={folders} open={folder} setOpen={setFolder} run={run} busy={busy} /> : null}
        <View style={{ height: S.md }} />
        {err ? <LoadState err={err} onRetry={load} /> : null}
        {!(tab === 'notes' ? inFolder : items).length ? <Text style={T.small}>{$t("app.screens.MyPlans.empty", "Nothing here yet.")}</Text> : null}
        {tab === 'notes' ? <Mo motionKey="hush.r72_hush_media_private_self_note_saved" trigger={inFolder.length}>{inFolder.map((n: Note) => <Card key={n.id} style={{ marginBottom: S.sm, gap: S.sm }}>
          <Text style={T.h3}>{n.title || (n.private ? $t("app.screens.MyPlans.private_note", "Private note") : n.url || (n.body ?? '').slice(0, 60))}</Text>
          {n.private ? <Text style={T.small}>{$t("app.screens.MyPlans.private_hint", "Private. Open it to read.")}</Text> : n.body ? <Text selectable style={T.body} numberOfLines={6}>{n.body}</Text> : null}
          {n.url && !n.private ? <Text selectable style={T.small}>{n.url}</Text> : null}
          {n.tags?.length ? <Text style={T.small}>{n.tags.map(x => `#${x}`).join(' ')}</Text> : null}
          {isMine(n, me) ? <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: S.sm }}><Btn small kind="ghost" title={$t("app.screens.MyPlans.open", "Open")} onPress={() => setEdit(n)} />
            <Btn small kind="ghost" disabled={busy} title={n.pinned ? $t("app.screens.MyPlans.unpin", "Unpin") : $t("app.screens.MyPlans.pin", "Pin")} onPress={() => run('PATCH', `/me/notes/${me}/${n.id}`, { pinned: !n.pinned })} />{n.private ? null : <ShareWith shared={n.shared ?? []} path={`/me/notes/${me}/${n.id}`} run={run} busy={busy} />}{remove(n.id, () => run('DELETE', `/me/notes/${n.id}`))}</View>
            : <View style={{ gap: S.sm }}><View style={{ flexDirection: 'row' }}><Btn small kind="ghost" title={$t("app.screens.MyPlans.open", "Open")} onPress={() => setEdit(n)} /></View>{theirs(n, '/me/notes')}</View>}
        </Card>)}</Mo> : null}
        {tab === 'notes' && !edit && items.some((n: Note) => isMine(n, me)) ? <ExportNotes show={show} /> : null}
        {tab === 'plans' ? inOrder(items as Plan[], Date.now()).map(e => <Card key={e.id} style={{ marginBottom: S.sm, gap: S.sm }}>
          <Text style={T.h3}>{e.title}</Text><Text style={T.small}>{[dateTime(new Date(e.at), { day: 'numeric', month: 'long', ...(e.yearly ? {} : { year: 'numeric' }), hour: 'numeric', minute: '2-digit' }), e.yearly ? $t("app.screens.MyPlans.yearly", "every year") : '', e.location].filter(Boolean).join(' · ')}</Text>
          <OnMap place={e.location} />
          <Answers plan={e} mine={isMine(e, me)} run={run} busy={busy} />
          {isMine(e, me) ? remove(e.id, () => run('DELETE', `/me/planner/events/${e.id}`)) : theirs(e, '/me/planner')}
        </Card>) : null}
        {tab === 'tasks' ? items.map((t: Task) => <Card key={t.id} style={{ marginBottom: S.sm, gap: S.sm }}>
          <Text style={[T.h3, t.done && { textDecorationLine: 'line-through' }]}>{t.title}</Text>
          {t.due ? <Text style={T.small}>{fmtDate(new Date(t.due), { day: 'numeric', month: 'long' })}</Text> : null}
          {t.remindAt && !t.done ? <Text style={T.small}>{$t("app.screens.MyPlans.reminder", "Reminder")}: {said(t.remindAt)}</Text> : null}
          <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: S.sm }}><Btn small kind={t.done ? 'ghost' : 'lime'} disabled={busy} title={t.done ? $t("app.screens.MyPlans.not_done", "Not done") : $t("app.screens.MyPlans.done", "Done")} onPress={() => run('PATCH', `/me/planner/tasks/${t.owner ?? me}/${t.id}`, { done: !t.done })} />
            {isMine(t, me) ? <ShareWith shared={t.shared ?? []} path={`/me/planner/tasks/${me}/${t.id}`} run={run} busy={busy} /> : null}{isMine(t, me) ? remove(t.id, () => run('DELETE', `/me/planner/tasks/${t.id}`)) : theirs(t, '/me/planner')}</View>
        </Card>) : null}
      </>}
      {edit ? null : <MoreOf key={tab} tab={tab} navigation={navigation} />}
    </Screen>{toast}</View>
  );
}

export const said = (at: number) => dateTime(new Date(at), { day: 'numeric', month: 'long', hour: 'numeric', minute: '2-digit' });

/** What others want to share: nothing stands in the lists before the person said yes. An older server has no invitations: then nothing is shown. */
function Invites({ base, show, changed }: { base: string; show: (m: string, k?: any) => void; changed: () => void }) {
  const [list, setList] = useState<Invite[]>([]); const [busy, setBusy] = useState(false); const me = useSession(s => s.activeId);
  useEffect(() => { setList([]); if (!online()) return; let live = true; call<{ items: Invite[] }>('GET', `${base}/invites`).then(r => { if (live) setList(r.items ?? []); }).catch(() => {}); return () => { live = false; }; }, [base, me]);
  const answer = async (x: Invite, accept: boolean) => {
    if (busy) return; setBusy(true); const who = scope();
    try { await call('POST', `${base}/invites/${x.owner}/${x.id}`, { accept }); if (same(who)) { setList(l => l.filter(y => y.id !== x.id)); if (accept) changed(); } } catch (e: any) { if (same(who)) show(e.message, 'err'); } finally { setBusy(false); }
  };
  return <>{list.map(x => <Card key={x.id} style={{ marginBottom: S.sm, gap: S.sm }}>
    <Text style={T.small}>{$t("app.screens.MyPlans.wants_to_share", "Wants to share this with you:")} {x.ownerName ?? ''}</Text><Text style={T.h3}>{x.title ?? ''}</Text>{x.at ? <Text style={T.small}>{said(x.at)}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small disabled={busy} title={$t("app.screens.MyPlans.accept", "Accept")} onPress={() => answer(x, true)} /><Btn small kind="ghost" disabled={busy} title={$t("app.screens.MyPlans.decline", "No, thanks")} onPress={() => answer(x, false)} /></View>
  </Card>)}</>;
}

/** Date and time in two fields. Says undefined while they make no sense. */
export function When({ from, onChange, future }: { from: number; onChange: (at: number | undefined) => void; future?: boolean }) {
  const [date, setDate] = useState(dateText(new Date(from))); const [time, setTime] = useState(timeText(new Date(from)));
  const read = (d: string, t: string) => { const at = whenOf(d, t); return at === null || (future && at <= Date.now()) ? undefined : at; };
  return <>
    <Field label={$t("app.screens.MyPlans.f_date", "Date (day/month/year)")} value={date} onChangeText={v => { setDate(v); onChange(read(v, time)); }} maxLength={10} keyboardType="numbers-and-punctuation" />
    <Field label={$t("app.screens.MyPlans.f_time", "Time (24 hours, like 18:30)")} value={time} onChangeText={v => { setTime(v); onChange(read(date, v)); }} maxLength={5} keyboardType="numbers-and-punctuation" />
    {read(date, time) === undefined ? <Text accessibilityRole="alert" style={T.small}>{future ? $t("app.screens.MyPlans.bad_future", "Pick a date and time that is still to come.") : $t("app.screens.MyPlans.bad_date", "Check the date and time.")}</Text> : null}
  </>;
}
export const soon = () => Math.ceil((Date.now() + 3_600_000) / 60_000) * 60_000;

/** "Remind me" with its date. null: no reminder; undefined: not a usable time yet. */
function Remind({ at, setAt }: { at: number | null | undefined; setAt: (v: number | null | undefined) => void }) {
  return <><View style={{ flexDirection: 'row' }}><Chip icon="bell" label={$t("app.screens.MyPlans.remind_me", "Remind me")} active={at !== null} onPress={() => setAt(at === null ? soon() : null)} /></View>
    {at !== null ? <When future from={at ?? soon()} onChange={setAt} /> : null}</>;
}

/** theirs: shared with me. Its words can be changed, the rest is the owner's. */
function NoteForm({ note, theirs, folders, folder, busy, save, done }: { note: Note | null; theirs: boolean; folders: Folder[]; folder: string | null; busy: boolean; save: (b: any) => void; done: () => void }) {
  const [title, setTitle] = useState(note?.title ?? ''); const [body, setBody] = useState(note?.body ?? ''); const [tags, setTags] = useState((note?.tags ?? []).join(' ')); const [priv, setPriv] = useState(!!note?.private); const had = note?.remindAt && note.remindAt > Date.now() ? note.remindAt : null; const [at, setAt] = useState<number | null | undefined>(had);
  const was = note ? note.folder ?? null : null; const [dir, setDir] = useState(note ? was : folder);
  const inHush = useCatalogOn(itemId(37, 2, 1), 'hush'), inGlow = useCatalogOn(itemId(37, 2, 1), 'glow'), canHide = inHush || inGlow;   // the server refuses private notes when both are off (notes.py on())
  const full = !!(title.trim() || body.trim() || note?.url);
  return <Card style={{ gap: S.sm }}>
    <Field label={$t("app.screens.MyPlans.f_title", "Title")} value={title} onChangeText={setTitle} maxLength={120} />
    <Field label={$t("app.screens.MyPlans.f_note", "Note")} value={body} onChangeText={setBody} maxLength={10000} multiline />
    {theirs ? null : <><Field label={$t("app.screens.MyPlans.f_tags", "Tags (optional)")} value={tags} onChangeText={setTags} maxLength={200} autoCapitalize="none" />
    {note || !canHide ? null : <View style={{ flexDirection: 'row' }}><Chip label={$t("app.screens.MyPlans.make_private", "Private: hidden in the list and in Search")} active={priv} onPress={() => setPriv(!priv)} /></View>}
    {folders.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{folders.map(f => <Chip key={f.id} label={f.name} active={dir === f.id} onPress={() => setDir(dir === f.id ? null : f.id)} />)}</View> : null}
    <Remind at={at} setAt={setAt} /></>}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small title={$t("app.screens.MyPlans.save", "Save")} disabled={busy || !full || at === undefined} onPress={() => { const t = tagsOf(tags); save({ title: title.trim() || null, body: body.trim() ? body : null, ...(t.join() !== (note?.tags ?? []).join() ? { tags: t } : {}), ...(!note && priv ? { private: true } : {}), ...(at !== had ? { remindAt: at } : {}), ...(dir !== was ? { folder: dir } : {}) }); }} />
      <Btn small kind="ghost" title={$t("app.screens.MyPlans.cancel", "Cancel")} onPress={done} /></View>
  </Card>;
}

function PlanForm({ busy, save }: { busy: boolean; save: (b: any) => Promise<boolean> }) {
  const [title, setTitle] = useState(''); const [first] = useState(soon); const [at, setAt] = useState<number | undefined>(first); const [yearly, setYearly] = useState(false); const [alert, setAlert] = useState<number | null>(null); const [guests, setGuests] = useState<string[] | null>(null);
  const before: [number | null, string][] = [[null, $t("app.screens.MyPlans.no_reminder", "No reminder")], [10, $t("app.screens.MyPlans.min10", "10 minutes before")], [60, $t("app.screens.MyPlans.hour1", "1 hour before")], [1440, $t("app.screens.MyPlans.day1", "1 day before")]];
  return <Card style={{ gap: S.sm }}>
    <Field label={$t("app.screens.MyPlans.f_plan", "What is it?")} value={title} onChangeText={setTitle} maxLength={120} />
    <When from={first} onChange={setAt} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Chip label={$t("app.screens.MyPlans.birthday", "Birthday, every year")} active={yearly} onPress={() => setYearly(!yearly)} />{before.map(([m, l]) => <Chip key={String(m)} label={l} active={alert === m} onPress={() => setAlert(m)} />)}
      <Chip icon="users" label={$t("app.screens.MyPlans.invite", "Invite friends")} active={!!guests} onPress={() => setGuests(guests ? null : [])} /></View>
    {guests ? <People value={guests} onChange={setGuests} /> : null}
    <Btn small title={$t("app.screens.MyPlans.add", "Add")} disabled={busy || !title.trim() || at === undefined} onPress={async () => { if (await save({ title: title.trim(), at, kind: yearly ? 'birthday' : 'event', ...(alert !== null ? { alertMin: alert } : {}), ...(guests?.length ? { guests } : {}) })) { setTitle(''); setGuests(null); } }} />
  </Card>;
}

function TaskForm({ busy, save }: { busy: boolean; save: (b: any) => Promise<boolean> }) {
  const [title, setTitle] = useState(''); const [at, setAt] = useState<number | null | undefined>(null);
  return <Card style={{ gap: S.sm }}><Field label={$t("app.screens.MyPlans.f_task", "What needs doing?")} value={title} onChangeText={setTitle} maxLength={200} /><Remind at={at} setAt={setAt} />
    <Btn small title={$t("app.screens.MyPlans.add", "Add")} disabled={busy || !title.trim() || at === undefined} onPress={async () => { if (await save({ title: title.trim(), ...(at ? { remindAt: at } : {}) })) { setTitle(''); setAt(null); } }} /></Card>;
}
