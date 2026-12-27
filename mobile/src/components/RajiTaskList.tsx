// RAJI page samples 1 and 2: one task list inside RAJI Tasks, and "when this happens" inside RAJI Rules. Only the words and the time are a must; everything else is optional.
import { sayWith } from '../lib/sayWith';
import React, { useEffect, useState } from 'react';
import { View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { Btn, Chip, Field, Row, Tag, ToggleRow } from './UI';
import { Card, Text } from '../screens/rjiKit';
import { C, S, T } from '../theme/tokens';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { isOpen, isTime, late, needs, ready, sorted, type Pri, type Task, type Watch, type What } from '../lib/rajiTasks';

type Look = { accent: string; ink: string; soft: string; surface: string }; type Show = (s: string) => void;
const wrap = { flexDirection: 'row' as const, flexWrap: 'wrap' as const, gap: 6, marginTop: 6, marginBottom: S.sm };
export type TaskExtra = { full?: boolean; quiet?: { on: boolean; from: string; to: string }; asks?: { id: string; title?: string; words: string; endsAt: number }[] };
export type More = { priority: Pri; deadline: string; untilDays: number };
export const NO_MORE: More = { priority: 'normal', deadline: '', untilDays: 0 };
const pri = (p: Pri) => p === 'high' ? $t('app.components.RajiTaskList.high', 'High') : p === 'low' ? $t('app.components.RajiTaskList.low', 'Low') : $t('app.components.RajiTaskList.normal', 'Normal');
export const taskState = (s: string) => s === 'waiting' ? $t('app.components.RajiTaskList.waiting', 'Waiting') : s === 'held' ? $t('app.components.RajiTaskList.held', 'Paused by you') : s === 'paused' ? $t('app.components.RajiTaskList.paused', 'Paused, RAJI is on hold')
  : s === 'done' ? $t('app.components.RajiTaskList.done', 'Finished') : s === 'failed' ? $t('app.components.RajiTaskList.failed', 'Did not work') : s === 'expired' ? $t('app.components.RajiTaskList.expired', 'Its last day is over') : s;
export const taskOften = (t: string) => t === 'daily' ? $t('app.components.RajiTaskList.daily', 'every day') : t === 'weekly' ? $t('app.components.RajiTaskList.weekly', 'every week') : $t('app.components.RajiTaskList.once', 'once');

export function MoreFields({ v, set, accent, repeats }: { v: More; set: (m: More) => void; accent: string; repeats: boolean }) {
  const [open, setOpen] = useState(false);
  if (!open) return <View style={wrap}><Chip label={$t('app.components.RajiTaskList.more', 'More (optional)')} color={accent} onPress={() => setOpen(true)} /></View>;
  return <View><Text style={T.small}>{$t('app.components.RajiTaskList.priority', 'Priority')}</Text><View style={wrap}>{(['low', 'normal', 'high'] as const).map(p => <Chip key={p} label={pri(p)} active={v.priority === p} color={accent} onPress={() => set({ ...v, priority: p })} />)}</View>
    <Field label={$t('app.components.RajiTaskList.deadline', 'Finish by (optional): "on Friday at 6 pm"')} value={v.deadline} onChangeText={x => set({ ...v, deadline: x })} maxLength={80} />
    {repeats ? <><Text style={T.small}>{$t('app.components.RajiTaskList.last', 'Stop after')}</Text><View style={wrap}>{([[0, $t('app.components.RajiTaskList.never', 'Never')], [7, $t('app.components.RajiTaskList.week', '1 week')], [30, $t('app.components.RajiTaskList.month', '1 month')], [90, $t('app.components.RajiTaskList.months', '3 months')]] as const).map(([d, l]) => <Chip key={d} label={l} active={v.untilDays === d} color={accent} onPress={() => set({ ...v, untilDays: d })} />)}</View></> : null}</View>;
}

function One({ t, k, when, reload, show }: { t: Task; k: Look; when: (n: number) => string; reload: () => void; show: Show }) {
  const [edit, setEdit] = useState(false); const [text, setText] = useState(t.payload?.text ?? ''); const [at, setAt] = useState(''); const [more, setMore] = useState<More>({ ...NO_MORE, priority: t.priority ?? 'normal' }); const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  const run = (p: Promise<unknown>, said: string) => { setBusy(true); setErr(''); p.then(() => { show(said); setEdit(false); reload(); }).catch(e => setErr(e?.message ?? $t('app.components.RajiTaskList.bad', 'That did not work. Try again.'))).finally(() => setBusy(false)); };
  const put = (b: Record<string, unknown>, said: string) => run(call('PUT', `/rji/tasks/${t.id}`, b), said); const open = isOpen(t), isLate = late(t, Date.now());
  return <Card><Text style={[T.h3, { color: k.ink }]}>{t.action === 'remind' ? (t.payload?.text || $t('app.components.RajiTaskList.reminder', 'Reminder')) : t.action === 'summary' ? $t('app.components.RajiTaskList.summary', 'Tell me what is new') : $t('app.components.RajiTaskList.ads', 'Look at my ads')}</Text>
    <Text style={[T.small, { color: k.soft, marginTop: 2 }]}>{[taskState(t.status), when(t.dueAt), taskOften(t.trigger), t.deadline ? sayWith($t('app.components.RajiTaskList.by', 'finish by {x}'), when(t.deadline)) : '', t.until ? sayWith($t('app.components.RajiTaskList.until', 'until {x}'), when(t.until)) : '', t.plannedAt && open ? $t('app.components.RajiTaskList.moved', 'moved to after the quiet hours') : ''].filter(Boolean).join(' · ')}</Text>
    {isLate || t.priority === 'high' ? <View style={wrap}>{isLate ? <Tag label={$t('app.components.RajiTaskList.late', 'Late')} color={C.pink} bg={C.dangerSoft} /> : null}{t.priority === 'high' ? <Tag label={pri('high')} color={k.accent} bg={k.surface} /> : null}</View> : null}
    {open && !edit ? <View style={wrap}>{t.status === 'held' ? <Chip label={$t('app.components.RajiTaskList.go', 'Go on')} color={k.accent} onPress={() => put({ hold: false }, $t('app.components.RajiTaskList.going', 'Going on'))} /> : <Chip label={$t('app.components.RajiTaskList.pause', 'Pause')} color={k.accent} onPress={() => put({ hold: true }, $t('app.components.RajiTaskList.held', 'Paused by you'))} />}
      <Chip label={$t('app.components.RajiTaskList.change', 'Change')} color={k.accent} onPress={() => setEdit(true)} /><Chip label={$t("app.screens.RjiAi.remove", "Remove")} color={k.accent} onPress={() => run(call('DELETE', `/rji/tasks/${t.id}`), $t('app.components.RajiTaskList.removed', 'Removed'))} /></View> : null}
    {edit ? <View style={{ marginTop: S.sm }}>{t.action === 'remind' ? <Field label={$t('app.screens.RjiTasks.text', 'Remind me to…')} value={text} onChangeText={setText} maxLength={300} /> : null}
      <Field label={$t('app.components.RajiTaskList.newtime', 'New time (empty = the same)')} value={at} onChangeText={setAt} maxLength={80} /><MoreFields v={more} set={setMore} accent={k.accent} repeats={t.trigger !== 'at'} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}><Btn small title={$t('app.components.RajiTaskList.save', 'Save')} disabled={busy} onPress={() => put({ priority: more.priority, ...(t.action === 'remind' ? { text: text.trim() } : {}), ...(at.trim() ? { when: at.trim() } : {}), ...(more.deadline.trim() ? { deadline: more.deadline.trim() } : {}), ...(more.untilDays ? { untilDays: more.untilDays } : {}) }, $t('app.components.RajiTaskList.saved', 'Saved'))} />
        {t.deadline ? <Btn small kind="ghost" title={$t('app.components.RajiTaskList.nodeadline', 'No deadline')} disabled={busy} onPress={() => put({ deadline: '' }, $t('app.components.RajiTaskList.saved', 'Saved'))} /> : null}<Btn small kind="ghost" title={$t('app.components.RajiTaskList.cancel', 'Cancel')} disabled={busy} onPress={() => setEdit(false)} /></View></View> : null}
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.pink, marginTop: S.sm }]}>{err}</Text> : null}</Card>;
}

function Quiet({ q, k, show }: { q: NonNullable<TaskExtra['quiet']>; k: Look; show: Show }) {
  const [v, setV] = useState(q); const [err, setErr] = useState('');
  const put = (x: typeof v) => { setErr(''); if (!isTime(x.from) || !isTime(x.to)) { setErr($t('app.components.RajiTaskList.hhmm', 'Write the times like 22:00')); return; } call('PUT', '/rji/quiet', { on: x.on, start: x.from, end: x.to }).then(() => { setV(x); show($t('app.components.RajiTaskList.saved', 'Saved')); }).catch(e => setErr(e?.message ?? '')); };
  return <Card><ToggleRow label={$t('app.components.RajiTaskList.quiet', 'Quiet hours (high priority still comes through)')} value={v.on} onChange={on => put({ ...v, on })} />
    {v.on ? <><View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: 8 }}><View style={{ flex: 1 }}><Field label={$t('app.components.RajiTaskList.from', 'From')} value={v.from} onChangeText={from => setV({ ...v, from })} maxLength={5} /></View><View style={{ flex: 1 }}><Field label={$t('app.components.RajiTaskList.to', 'To')} value={v.to} onChangeText={to => setV({ ...v, to })} maxLength={5} /></View></View><Btn small kind="ghost" title={$t('app.components.RajiTaskList.savetimes', 'Save the times')} onPress={() => put(v)} /></> : null}
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.pink }]}>{err}</Text> : null}</Card>;
}

export function TaskList({ items, extra, k, when, reload, show }: { items: Task[]; extra: TaskExtra; k: Look; when: (n: number) => string; reload: () => void; show: Show }) {
  const nav = useNavigation<any>(); const [old, setOld] = useState(false); const all = sorted(items, Date.now()); const open = all.filter(isOpen), over = all.filter(t => !isOpen(t));
  return <>{(extra.asks ?? []).map(a => <Card key={a.id}><Row title={a.title ?? ''} sub={`${$t('app.components.RajiTaskList.needs', 'Waiting for your yes')} · ${a.words}`} right={<Chip label={$t('app.components.RajiTaskList.look', 'Look')} color={k.accent} onPress={() => nav.navigate('RjiInbox')} />} /></Card>)}
    {open.map(t => <One key={t.id} {...{ t, k, when, reload, show }} />)}
    {over.length ? <View style={wrap}><Chip label={`${old ? $t('app.components.RajiTaskList.hide', 'Hide finished') : $t('app.components.RajiTaskList.finished', 'Show finished')} · ${over.length}`} color={k.accent} onPress={() => setOld(!old)} /></View> : null}
    {old ? over.map(t => <One key={t.id} {...{ t, k, when, reload, show }} />) : null}
    {extra.quiet ? <Quiet q={extra.quiet} k={k} show={show} /> : null}</>;
}

// ---------------------------------------------------------------- when this happens
type D = { items: Watch[]; limit: number | string; products: { id: string; name: string; now: number }[]; posts: { id: string; name: string }[] };
const label = (w: What) => w === 'stock' ? $t('app.components.RajiTaskList.w_stock', 'Stock is below') : w === 'likes' ? $t('app.components.RajiTaskList.w_likes', 'Hearts reach') : w === 'comments' ? $t('app.components.RajiTaskList.w_comments', 'Comments reach') : $t('app.components.RajiTaskList.w_followers', 'My followers reach');
const wstate = (w: Watch) => w.state === 'reached' ? $t('app.components.RajiTaskList.s_reached', 'It happened') : w.state === 'held' ? $t('app.components.RajiTaskList.s_held', 'Off') : w.state === 'ended' ? $t('app.components.RajiTaskList.expired', 'Its last day is over') : w.state === 'gone' ? $t('app.components.RajiTaskList.s_gone', 'This was deleted') : $t('app.components.RajiTaskList.s_watching', 'Watching');
export function WaitFor({ k, when, show }: { k: Look; when: (n: number) => string; show: Show }) {
  const on = useConfig(x => (x.cfg.features as any).rjiWhen === true && (x.cfg.features as any).rjiScheduling === true);
  const [d, setD] = useState<D | null>(null); const [err, setErr] = useState(''); const [what, setWhat] = useState<What>('stock'); const [target, setTarget] = useState<string | null>(null); const [n, setN] = useState(''); const [text, setText] = useState(''); const [days, setDays] = useState(30); const [busy, setBusy] = useState(false);
  const load = () => call<D>('GET', '/rji/watches').then(r => { setD(r); setErr(''); }).catch(e => setErr(e?.message ?? $t('app.components.RajiTaskList.bad', 'That did not work. Try again.')));
  useEffect(() => { if (on) load(); }, [on]);
  if (!on) return null;
  const run = (p: Promise<unknown>, said: string, after?: () => void) => { setBusy(true); setErr(''); p.then(() => { show(said); after?.(); load(); }).catch(e => setErr(e?.message ?? $t('app.components.RajiTaskList.bad', 'That did not work. Try again.'))).finally(() => setBusy(false)); };
  const need = needs(what), from = need ? d?.[need] ?? [] : [];
  return <><Card><Text style={[T.h3, { color: k.ink }]}>{$t('app.components.RajiTaskList.w_title', 'When this happens, tell me')}</Text>
    <View style={wrap}>{(['stock', 'likes', 'comments', 'followers'] as const).map(w => <Chip key={w} label={label(w)} active={what === w} color={k.accent} onPress={() => { setWhat(w); setTarget(null); }} />)}</View>
    <Field label={$t('app.components.RajiTaskList.w_number', 'Number')} value={n} onChangeText={x => setN(x.replace(/\D/g, ''))} keyboardType="number-pad" maxLength={9} />
    {need && d ? from.length ? <View style={wrap}>{from.map(p => <Chip key={p.id} label={'now' in p ? `${p.name} · ${(p as any).now}` : p.name} active={target === p.id} color={k.accent} onPress={() => setTarget(p.id)} />)}</View> : <Text style={[T.small, { color: k.soft }]}>{need === 'products' ? $t('app.components.RajiTaskList.w_noproducts', 'None of your products has a counted stock yet.') : $t('app.components.RajiTaskList.w_noposts', 'You have no posts yet.')}</Text> : null}
    <Field label={$t('app.components.RajiTaskList.w_note', 'What to tell me (optional)')} value={text} onChangeText={setText} maxLength={200} />
    <Text style={[T.small, { color: k.soft }]}>{$t('app.components.RajiTaskList.w_stop', 'Stop watching after')}</Text><View style={wrap}>{([[7, $t('app.components.RajiTaskList.week', '1 week')], [30, $t('app.components.RajiTaskList.month', '1 month')], [90, $t('app.components.RajiTaskList.months', '3 months')]] as const).map(([x, l]) => <Chip key={x} label={l} active={days === x} color={k.accent} onPress={() => setDays(x)} />)}</View>
    <Btn small title={$t('app.components.RajiTaskList.save', 'Save')} disabled={busy || !ready(what, target, n)} onPress={() => run(call('PUT', '/rji/watches', { what, target, n: Number(n), text: text.trim(), untilDays: days }), $t('app.components.RajiTaskList.saved', 'Saved'), () => { setN(''); setText(''); setTarget(null); })} />
    <Text style={[T.small, { color: k.soft, marginTop: S.sm }]}>{$t('app.components.RajiTaskList.w_only', 'RAJI looks only at your own shop, posts and followers. Only you are told.')}</Text>
    {err ? <View><Text accessibilityRole="alert" style={[T.small, { color: C.pink, marginTop: S.sm }]}>{err}</Text>{!d ? <Chip label={$t('app.components.RajiTaskList.again', 'Try again')} color={k.accent} onPress={load} /> : null}</View> : null}</Card>
    {(d?.items ?? []).map(w => <Card key={w.id}><Row title={`${label(w.what)} ${w.n}${w.what === 'followers' ? '' : ` · ${w.name}`}`} sub={[wstate(w), w.now === null ? '' : `${$t('app.components.RajiTaskList.w_now', 'now')} ${w.now}`, sayWith($t('app.components.RajiTaskList.until', 'until {x}'), when(w.until))].filter(Boolean).join(' · ')}
      right={w.state === 'gone' ? undefined : <Chip label={w.state === 'ended' ? $t('app.components.RajiTaskList.w_again', 'Start again') : w.on ? $t('app.components.RajiTaskList.w_on', 'On') : $t('app.components.RajiTaskList.s_held', 'Off')} active={w.on && w.state !== 'ended'} color={k.accent} onPress={() => run(call('PUT', '/rji/watches', { id: w.id, what: w.what, target: w.target, n: w.n, text: w.text, untilDays: w.days, on: w.state === 'ended' ? true : !w.on }), $t('app.components.RajiTaskList.saved', 'Saved'))} />} />
      <Btn small kind="ghost" title={$t("app.screens.RjiAi.remove", "Remove")} disabled={busy} onPress={() => run(call('DELETE', `/rji/watches/${w.id}`), $t('app.components.RajiTaskList.removed', 'Removed'))} /></Card>)}</>;
}
