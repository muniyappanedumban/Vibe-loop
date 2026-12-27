// CAT10K personal tools: Focus modes (M025), Tasks (M036) and Notes (M037).
// Server: /me/focus*, /me/planner/tasks*, /me/notes*. Each is switched by the admin catalogue (catalog.off in /app-config);
// the server refuses switched-off actions (403), so the screens only show what is on.
import { sayWith } from '../lib/sayWith';
import { ListLoading, EmptyNote } from '../components/ListStates';
import { plainKind } from '../lib/plainState';
import React, { useCallback, useState } from 'react';
import { View, Text, ActivityIndicator } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { C, T } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { Screen, Header, Card, Row, Btn, Field, Chip, Tag, ToggleRow, useToast, LoadError } from '../components/UI';
import { call, useSession } from '../lib/api';
import { useNewest } from '../lib/newest';
import { itemId, useCatalogOn } from '../lib/catalog10k';
import { downloadFile } from '../lib/downloadPdf';
import { toIsoDate } from '../lib/whenField';
import { dateTime, date as fmtDate } from '../lib/locale';

function useLoad<X>(path: string): [X | null, string | null, () => void] {
  const [d, setD] = useState<X | null>(null); const [err, setErr] = useState<string | null>(null); const ask = useNewest();
  const load = useCallback(() => { setErr(null); ask(call<X>('GET', path), setD, e => setErr(e.message)); }, [path]);
  useFocusEffect(load);
  return [d, err, load];
}

const MODES: [string, string][] = [['work', 'Work'], ['study', 'Study'], ['sleep', 'Sleep'], ['travel', 'Travel'], ['driving', 'Driving'], ['meeting', 'Meeting'], ['gaming', 'Gaming'], ['family', 'Family time'], ['custom', 'Custom']];
type Focus = { current: string | null; until: number | null; modes: Record<string, { mute: { hush: boolean; glow: boolean }; schedule: any; name: string | null }>; stats: Record<string, number> };

const hourWords = (h: number) => `${h % 12 || 12} ${h < 12 ? 'am' : 'pm'}`;
/** Sleep by itself every night: from and to, in this phone's time. */
function SleepTimes({ s, save }: { s: { on: boolean; from: number; to: number } | null; save: (s: any) => void }) {
  const from = s?.from ?? 22, to = s?.to ?? 7; const put = (x: object) => save({ on: true, from, to, tzOffsetMin: -new Date().getTimezoneOffset(), ...x });
  return <View style={{ gap: 8, marginTop: 4 }}>
    <ToggleRow label={$t('app.screens.Personal.sleep_nightly', 'Every night, {a} to {b}').replace('{a}', hourWords(from)).replace('{b}', hourWords(to))} value={!!s?.on} onChange={v => put({ on: v })} />
    {s?.on ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{[20, 21, 22, 23, 0].map(h => <Chip key={h} label={sayWith($t('app.screens.Personal.sleep_from', 'From {x}'), hourWords(h))} active={from === h} onPress={() => put({ from: h })} />)}{[5, 6, 7, 8].map(h => <Chip key={h} label={sayWith($t('app.screens.Personal.sleep_to', 'To {x}'), hourWords(h))} active={to === h} onPress={() => put({ to: h })} />)}</View> : null}
  </View>;
}

export function FocusModes() {
  const [d, err, reload] = useLoad<Focus>('/me/focus'); const { toast, show } = useToast();
  const run = async (fn: () => Promise<any>, ok?: string) => { try { await fn(); ok && show(ok); reload(); } catch (e: any) { show(e.message, 'err'); } };
  const onH = useCatalogOn(itemId(25, 1, 1), 'hush'), onG = useCatalogOn(itemId(25, 1, 1), 'glow'); const on = onH || onG;
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Header title={$t("app.screens.Personal.focus_modes", "Focus modes")} sub={$t("app.screens.Personal.hold_back_notifications_while_you_work_s", "Hold back notifications while you work, study or sleep")} />
        {!d ? (err ? <LoadError msg={err} onRetry={reload} /> : <ListLoading />) : (<>
          <Card>
            <Text style={T.h3}>{d.current ? `${MODES.find(m => m[0] === d.current)?.[1]} is on` : 'No focus mode on'}</Text>
            {d.until ? <Text style={T.small}>{$t("app.screens.Personal.until", "Until {time}").replace('{time}', () => dateTime(new Date(d.until!), { hour: '2-digit', minute: '2-digit' }))}</Text> : null}
            {d.current ? <Btn small kind="ghost" title={$t("app.screens.Personal.turn_off", "Turn off")} onPress={() => run(() => call('POST', '/me/focus/activate', { mode: null }), 'Focus off')} style={{ marginTop: 10 }} /> : null}
          </Card>
          {on ? MODES.map(([k, label]) => {
            const m = d.modes[k];
            return (
              <Card key={k} style={{ marginTop: 12 }}>
                <Text style={T.h3}>{k === 'custom' && m.name ? m.name : label}</Text>
                <Text style={T.small}>{d.stats[k] ? `${d.stats[k]} notifications held back` : 'Allowed people and chats still get through'}</Text>
                <ToggleRow label={$t("app.screens.Personal.mute_hush", "Mute Hush")} value={m.mute.hush} onChange={v => run(() => call('PUT', `/me/focus/${k}`, { mute: { hush: v } }))} />
                <ToggleRow label={$t("app.screens.Personal.mute_glow", "Mute Glow")} value={m.mute.glow} onChange={v => run(() => call('PUT', `/me/focus/${k}`, { mute: { glow: v } }))} />
                {k === 'sleep' ? <SleepTimes s={m.schedule} save={s => run(() => call('PUT', '/me/focus/sleep', { schedule: s }), $t('app.screens.Personal.sleep_saved', 'Sleep time saved'))} /> : null}
                <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>
                  <Chip label="1 hour" onPress={() => run(() => call('POST', '/me/focus/activate', { mode: k, minutes: 60 }), `${label} on for 1 hour`)} />
                  <Chip label={$t("app.screens.Personal.until_i_turn_it_off", "Until I turn it off")} onPress={() => run(() => call('POST', '/me/focus/activate', { mode: k }), `${label} on`)} />
                  <Chip label={$t("app.screens.Personal.reset", "Reset")} onPress={() => run(() => call('DELETE', `/me/focus/${k}`), 'Reset')} />
                </View>
              </Card>);
          }) : <Card style={{ marginTop: 12 }}><Text style={T.small}>{$t("app.screens.Personal.focus_modes_are_turned_off_right_now", "Focus modes are turned off right now.")}</Text></Card>}
        </>)}
      </Screen>
      {toast}
    </View>
  );
}

type Task = { id: string; owner?: string; title: string; done: boolean; due: number | null; priority: string; checklist: { text: string; done: boolean }[] };
export function Tasks() {
  const [q, setQ] = useState(''); const [d, err, reload] = useLoad<{ items: Task[] }>(`/me/planner/tasks${q ? `?q=${encodeURIComponent(q)}` : ''}`);
  const [title, setTitle] = useState(''); const { toast, show } = useToast();
  const searchOn = useCatalogOn(itemId(36, 9, 1), 'hush');
  const add = async () => { try { await call('POST', '/me/planner/tasks', { title }); setTitle(''); reload(); } catch (e: any) { show(e.message, 'err'); } };
  const me = useSession(s => s.activeId) ?? '';
  const toggle = async (t: Task) => { try { await call('PATCH', `/me/planner/tasks/${t.owner ?? me}/${t.id}`, { done: !t.done }); reload(); } catch (e: any) { show(e.message, 'err'); } };
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Header title={$t("app.screens.Personal.tasks", "Tasks")} sub={$t("app.screens.Personal.your_to_dos_shared_lists_and_reminders", "Your to-dos, shared lists and reminders")} />
        <Card>
          <Field label={$t("app.screens.Personal.new_task", "New task")} value={title} onChangeText={setTitle} placeholder={$t("app.screens.Personal.buy_tickets", "Buy tickets")} />
          <Btn title={$t("app.screens.Personal.add", "Add")} disabled={!title.trim()} onPress={add} />
        </Card>
        {searchOn ? <Field label={$t("app.screens.Personal.search", "Search")} value={q} onChangeText={setQ} placeholder={$t("app.screens.Personal.search_tasks", "Search tasks")} /> : null}
        {!d ? (err ? <LoadError msg={err} onRetry={reload} /> : <ListLoading />) : !d.items.length ? <EmptyNote icon="check" text="No tasks yet." /> : (
          <Card style={{ marginTop: 12 }}>{d.items.map(t => (
            <Row key={t.id} icon={t.done ? 'check' : 'clock'} title={t.title} tint={t.priority === 'high' ? C.danger : C.violet}
              sub={[t.due ? `Due ${fmtDate(new Date(t.due), { day: 'numeric', month: 'short', year: 'numeric' })}` : null, t.checklist.length ? `${t.checklist.filter(c => c.done).length}/${t.checklist.length} done` : null, t.owner ? 'Shared with you' : null].filter(Boolean).join(' · ') || undefined}
              onPress={() => toggle(t)} />))}</Card>)}
      </Screen>
      {toast}
    </View>
  );
}

type Note = { id: string; owner?: string; title: string | null; body: string | null; url: string | null; pinned: boolean; private: boolean; tags: string[] };
export function Notes() {
  const [q, setQ] = useState(''); const [d, err, reload] = useLoad<{ items: Note[] }>(`/me/notes${q ? `?q=${encodeURIComponent(q)}` : ''}`);
  const [body, setBody] = useState(''); const [priv, setPriv] = useState(false); const { toast, show } = useToast();
  const privOn = useCatalogOn(itemId(37, 2, 1), 'hush'); const searchOn = useCatalogOn(itemId(37, 7, 1), 'hush');
  const add = async () => {
    const isUrl = /^https?:\/\/\S+$/.test(body.trim());
    try { await call('POST', '/me/notes', isUrl ? { url: body.trim() } : { body, private: priv }); setBody(''); reload(); } catch (e: any) { show(e.message, 'err'); }
  };
  const me = useSession(s => s.activeId) ?? '';
  const pin = async (n: Note) => { try { await call('PATCH', `/me/notes/${n.owner ?? me}/${n.id}`, { pinned: !n.pinned }); reload(); } catch (e: any) { show(e.message, 'err'); } };
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Header title={$t("app.screens.Personal.notes", "Notes")} sub={$t("app.screens.Personal.quick_notes_saved_links_and_private_note", "Quick notes, saved links and private notes")} />
        <Card>
          <Field label={$t("app.screens.Personal.new_note_or_link", "New note or link")} value={body} onChangeText={setBody} placeholder={$t("app.screens.Personal.idea_list_or_https", "Idea, list or https://…")} multiline />
          {privOn ? <ToggleRow label={$t("app.screens.Personal.private_encrypted_on_our_server", "Private (encrypted on our server)")} value={priv} onChange={setPriv} /> : null}
          <Btn title={$t("app.screens.Personal.save", "Save")} disabled={!body.trim()} onPress={add} />
        </Card>
        {searchOn ? <Field label={$t("app.screens.Personal.search", "Search")} value={q} onChangeText={setQ} placeholder={$t("app.screens.Personal.search_notes", "Search notes")} /> : null}
        {!d ? (err ? <LoadError msg={err} onRetry={reload} /> : <ListLoading />) : !d.items.length ? <EmptyNote icon="check" text="No notes yet." /> : (
          <Card style={{ marginTop: 12 }}>{d.items.map(n => (
            <Row key={n.id} icon={n.url ? 'globe' : n.private ? 'lock' : 'text'} title={n.title || (n.body || n.url || '').slice(0, 60)}
              sub={[n.pinned ? 'Pinned' : null, n.tags.length ? n.tags.map(t => `#${t}`).join(' ') : null, n.owner ? 'Shared with you' : null].filter(Boolean).join(' · ') || undefined}
              onPress={() => pin(n)} />))}</Card>)}
      </Screen>
      {toast}
    </View>
  );
}

type Ev = { id: string; owner?: string; kind: string; title: string; at: number; location: string | null; countdownMs: number | null; myRsvp?: string };
export function Calendar() {
  const [d, err, reload] = useLoad<{ items: Ev[] }>('/me/planner/events'); const { toast, show } = useToast();
  const [title, setTitle] = useState(''); const [date, setDate] = useState(''); const [time, setTime] = useState('10:00'); const [kind, setKind] = useState<'event' | 'birthday' | 'anniversary'>('event');
  const bdayOn = useCatalogOn(itemId(35, 3, 1), 'hush'), annOn = useCatalogOn(itemId(35, 4, 1), 'hush'), alertOn = useCatalogOn(itemId(35, 9, 1), 'hush'), outOn = useCatalogOn(itemId(35, 10, 1), 'hush'); const [sure, setSure] = useState('');
  const file = () => downloadFile('/me/planner/events.ics', 'loopvib-events.ics').then(m => show(m)).catch(e => show(e.message, 'err'));      // the server had it, no screen did (26 Dec)
  const add = async () => {
    const at = new Date(`${toIsoDate(date) ?? ''}T${time || '00:00'}:00`).getTime();
    if (!isFinite(at)) { show('Write the date as DD-MM-YYYY, for example 25-12-2026', 'err'); return; }
    try { await call('POST', '/me/planner/events', { title, at, kind, ...(alertOn && kind === 'event' ? { alertMin: 30 } : {}) }); setTitle(''); setDate(''); reload(); show('Added'); } catch (e: any) { show(e.message, 'err'); }
  };
  const rsvp = async (e: Ev, answer: string) => { try { await call('POST', `/me/planner/events/${e.owner}/${e.id}/rsvp`, { answer }); reload(); } catch (x: any) { show(x.message, 'err'); } };
  const del = async (e: Ev) => { try { await call('DELETE', `/me/planner/events/${e.id}`); reload(); } catch (x: any) { show(x.message, 'err'); } };
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Header title={$t("app.screens.Personal.calendar", "Calendar")} sub={$t("app.screens.Personal.plans_birthdays_and_countdowns", "Plans, birthdays and countdowns")} />
        <Card>
          <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap' }}>
            <Chip label={$t("app.screens.Personal.event", "Event")} active={kind === 'event'} onPress={() => setKind('event')} />
            {bdayOn ? <Chip label={$t("app.screens.Personal.birthday", "Birthday")} active={kind === 'birthday'} onPress={() => setKind('birthday')} /> : null}
            {annOn ? <Chip label={$t("app.screens.Personal.anniversary", "Anniversary")} active={kind === 'anniversary'} onPress={() => setKind('anniversary')} /> : null}
          </View>
          <Field label={$t("app.screens.Personal.title", "Title")} value={title} onChangeText={setTitle} placeholder={$t("app.screens.Personal.chai_with_asha", "Chai with Asha")} />
          <Field label={$t("app.screens.Personal.date_dd_mm_yyyy", "Date (DD-MM-YYYY)")} value={date} onChangeText={setDate} placeholder="25-12-2026" />
          {kind === 'event' ? <Field label={$t("app.screens.Personal.time_hh_mm", "Time (HH:MM)")} value={time} onChangeText={setTime} placeholder="10:00" /> : null}
          <Btn title={$t("app.screens.Personal.add", "Add")} disabled={!title.trim() || !date} onPress={add} />
          {alertOn && kind === 'event' ? <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.Personal.you_ll_get_a_reminder_30_minutes_before", "You'll get a reminder 30 minutes before.")}</Text> : null}
        </Card>
        {!d ? (err ? <LoadError msg={err} onRetry={reload} /> : <ListLoading />) : !d.items.length ? <EmptyNote icon="check" text="Nothing planned yet." /> : (
          <Card style={{ marginTop: 12 }}>{d.items.map(e => (
            <View key={e.id}>
              <Row icon={e.kind === 'event' ? 'clock' : 'spark'} title={e.title}
                sub={[dateTime(new Date(e.at), e.kind === 'event' ? { dateStyle: 'medium', timeStyle: 'short' } : { day: 'numeric', month: 'long' }), e.kind !== 'event' ? 'every year' : null, e.location, e.countdownMs ? `in ${Math.ceil(e.countdownMs / 86400000)} days` : null, e.owner ? `invited · ${e.myRsvp ?? 'no answer yet'}` : null].filter(Boolean).join(' · ')}
                right={sure === e.id ? <Tag label={$t("app.screens.Personal.tap_again_remove", "Tap again to remove")} /> : undefined} onPress={e.owner ? undefined : () => { if (sure === e.id) { setSure(''); del(e); } else setSure(e.id); }} />
              {e.owner ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 8 }}>{['yes', 'maybe', 'no'].map(a => <Chip key={a} label={a} active={e.myRsvp === a} onPress={() => rsvp(e, a)} />)}</View> : null}
            </View>))}<Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.Personal.tap_to_remove", "Tap your own event twice to remove it.")}</Text>
            {outOn ? <Btn small kind="ghost" title={$t("app.screens.Personal.other_calendar", "Put them in my phone's calendar")} onPress={file} style={{ marginTop: 8 }} /> : null}</Card>)}
      </Screen>
      {toast}
    </View>
  );
}

const TIMERS: [string, string, number][] = [['focus', 'Focus', 25], ['study', 'Study', 50], ['break', 'Break', 5]];
export function Timers() {
  const [h, err, reload] = useLoad<{ items: { id: string; kind: string; minutes: number; startedAt: number }[]; goal: { dailyMin: number } | null }>('/me/planner/timers');
  const [w, , reloadW] = useLoad<{ days: Record<string, number>; totalMin: number; goalMin: number; daysMetGoal: number }>('/me/planner/weekly');
  const [run, setRun] = useState<{ kind: string; mins: number; start: number } | null>(null); const [, tick] = useState(0); const { toast, show } = useToast();
  React.useEffect(() => { if (!run) return; const t = setInterval(() => tick(x => x + 1), 1000); return () => clearInterval(t); }, [run]);
  const left = run ? Math.max(0, run.mins * 60000 - (Date.now() - run.start)) : 0;
  const finish = async () => {
    if (!run) return; const mins = Math.max(1, Math.round((Date.now() - run.start) / 60000)); setRun(null);
    try { await call('POST', '/me/planner/timers', { kind: run.kind, minutes: Math.min(mins, run.mins), startedAt: run.start }); show(`Logged ${Math.min(mins, run.mins)} min`); reload(); reloadW(); } catch (e: any) { show(e.message, 'err'); }
  };
  React.useEffect(() => { if (run && left === 0) finish(); });  // auto-log when the time is up
  const setGoal = async (m: number) => { try { await call('PUT', '/me/planner/goal', { dailyMin: m, tzOffsetMin: -new Date().getTimezoneOffset() }); reload(); reloadW(); } catch (e: any) { show(e.message, 'err'); } };
  const goalOn = useCatalogOn(itemId(38, 9, 1), 'hush'), weeklyOn = useCatalogOn(itemId(38, 10, 1), 'hush');
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Header title={$t("app.screens.Personal.timers", "Timers")} sub={$t("app.screens.Personal.focus_study_and_break_sessions", "Focus, study and break sessions")} />
        <Card>
          {run ? (<>
            <Text style={[T.h1, { textAlign: 'center' }]}>{String(Math.floor(left / 60000)).padStart(2, '0')}:{String(Math.floor(left / 1000) % 60).padStart(2, '0')}</Text>
            <Btn title={$t("app.screens.Personal.stop_and_save", "Stop and save")} onPress={finish} />
          </>) : (
            <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap' }}>{TIMERS.map(([k, l, m]) => <Chip key={k} label={`${l} · ${m} min`} onPress={() => setRun({ kind: k, mins: m, start: Date.now() })} />)}</View>)}
        </Card>
        {weeklyOn && w ? <Card style={{ marginTop: 12 }}>
          <Text style={T.h3}>{$t("app.screens.Personal.week_min", "This week · {n} min").replace('{n}', () => String(w.totalMin))}</Text>
          <Text style={T.small}>{Object.entries(w.days).map(([d, m]) => `${d.slice(5)} ${m}m`).join('  ')}</Text>
          {w.goalMin ? <Text style={[T.small, { marginTop: 4 }]}>{$t("app.screens.Personal.goal_days", "Goal met on {n} of 7 days").replace('{n}', () => String(w.daysMetGoal))}</Text> : null}
        </Card> : null}
        {goalOn && h ? <Card style={{ marginTop: 12 }}>
          <Text style={T.h3}>{$t("app.screens.Personal.daily_goal", "Daily goal")}</Text>
          <View style={{ flexDirection: 'row', gap: 8, flexWrap: 'wrap', marginTop: 6 }}>{[0, 30, 60, 120].map(m => <Chip key={m} label={m ? `${m} min` : 'None'} active={(h.goal?.dailyMin ?? 0) === m} onPress={() => setGoal(m)} />)}</View>
        </Card> : null}
        {!h ? (err ? <LoadError msg={err} onRetry={reload} /> : null) : h.items.length ? <Card style={{ marginTop: 12 }}>{h.items.slice(0, 10).map(s => <Row key={s.id} icon="clock" title={`${plainKind(s.kind, $t)} · ${s.minutes} min`} sub={dateTime(new Date(s.startedAt), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })} />)}</Card> : null}
      </Screen>
      {toast}
    </View>
  );
}
