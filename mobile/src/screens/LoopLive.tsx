// R155: QueueLive (loop_queue.py) and SafeCircle (loop_help.py). Both OFF until an admin switches them on.
import { ListLoading, EmptyNote } from '../components/ListStates';
import { t as $t } from '../lib/config';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Linking, Text, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Field, Header, Row, Screen, useToast } from '../components/UI';
import { call } from '../lib/api';
import { confirm } from '../lib/dialog';
import { onEvent } from '../lib/realtime';

const K = 'app.screens.LoopLive.';
type U = { id: string; name: string; handle: string };
type Line = { id: string; title: string; area: string; open: boolean; isOwner: boolean };
type Queue = Line & { stopped: boolean; most: number; waiting: number; serving: number | null; owner: U; my: { number: number; status: 'waiting' | 'called'; ahead: number } | null };
type Help = { note: string; helpers: (U & { canReach?: boolean })[]; mine: { id: string; note: string; at: number; sent: number | null; nobodyTold?: boolean; people: { user: U; status: string | null; told?: boolean }[] } | null; calls: { id: string; user: U; note: string; my: string | null }[] };

function useLive<X>(path: string) {
  const [d, setD] = useState<X | null>(null); const [err, setErr] = useState(''); const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const turn = useRef(0);      // only the newest answer counts
  const load = useCallback(() => { const n = ++turn.current; setErr(''); call<X>('GET', path).then(x => { if (n === turn.current) setD(x); }).catch(e => { if (n === turn.current) { setD(null); setErr(e.message); } }); }, [path]);
  useFocusEffect(load);
  const run = async (f: () => Promise<unknown>, said?: string) => { if (busy) return; setBusy(true); try { await f(); if (said) show(said); load(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const wait = err ? <Card><Text style={T.body}>{err}</Text><Btn small kind="ghost" title={$t(K + 'try_again', 'Try again')} onPress={load} style={{ marginTop: 10 }} /></Card> : <ListLoading style={{ marginTop: 30 }} />;
  return { d, setD, load, run, busy, toast, show, wait, turn };
}

function LineForm({ at, busy, save }: { at?: Queue; busy: boolean; save: (b: object) => void }) {
  const [title, setTitle] = useState(at?.title ?? ''); const [area, setArea] = useState(at?.area ?? ''); const [most, setMost] = useState(String(at?.most ?? 50));
  return <Card style={{ marginTop: S.md }}>
    <Field label={$t(K + 'name', 'Name of the line')} value={title} onChangeText={setTitle} maxLength={80} />
    <Field label={$t(K + 'area', 'Area')} value={area} onChangeText={setArea} maxLength={60} />
    <Field label={$t(K + 'most', 'Most people waiting')} value={most} onChangeText={v => setMost(v.replace(/\D/g, ''))} keyboardType="number-pad" maxLength={3} />
    <Btn small title={$t(K + 'save', 'Save')} disabled={busy || title.trim().length < 3 || area.trim().length < 2 || !Number(most)} onPress={() => save({ title: title.trim(), area: area.trim(), most: Number(most), open: at?.open ?? true })} /></Card>;
}

export function QueueLines({ navigation }: any) {
  const [q, setQ] = useState(''); const [find, setFind] = useState(''); const [form, setForm] = useState(false); const path = `/queues${find ? `?q=${encodeURIComponent(find)}` : ''}`;
  const { d, setD, load, run, busy, toast, show, wait, turn } = useLive<{ items: Line[]; next: string | null; mayOpen: boolean }>(path);
  const more = async () => { const n = turn.current; if (!d?.next || busy) return; try { const r = await call<{ items: Line[]; next: string | null }>('GET', `${path}${find ? '&' : '?'}before=${encodeURIComponent(d.next)}`); if (n === turn.current) setD({ ...d, items: [...d.items, ...r.items], next: r.next }); } catch (e: any) { show(e.message, 'err'); } };
  return <View style={{ flex: 1 }}><Screen onRefresh={load}>
    <Header title={$t("app.screens.LoopLive.queuelive", "QueueLive")} sub={$t(K + 'queue_sub', 'Take a number and wait where you like')} />
    <Field value={q} onChangeText={setQ} onSubmitEditing={() => setFind(q.trim())} returnKeyType="search" maxLength={60} placeholder={$t(K + 'search', 'Search by name or area')} />
    {!d ? wait : <>
      {!d.items.length ? <Text style={T.small}>{$t(K + 'no_lines', 'No lines are open right now.')}</Text> : <Card>{d.items.map(x => <Row key={x.id} icon="clock" title={x.title} sub={[x.area, x.isOwner ? $t(K + 'yours', 'Your line') : '', x.open ? '' : $t(K + 'closed', 'Closed')].filter(Boolean).join(' · ')} onPress={() => navigation.navigate('QueueLine', { id: x.id })} />)}</Card>}
      {d.next ? <Btn small kind="ghost" title={$t(K + 'more', 'Show more')} disabled={busy} onPress={more} style={{ marginTop: S.md }} /> : null}
      {d.mayOpen ? form ? <LineForm busy={busy} save={b => run(async () => { await call('POST', '/queues', b); setForm(false); })} /> : <Btn title={$t(K + 'new_line', 'Open a line')} icon="plus" onPress={() => setForm(true)} style={{ marginTop: S.md }} /> : null}</>}
  </Screen>{toast}</View>;
}

export function QueueLine({ navigation, route }: any) {
  const id = String(route?.params?.id ?? ''); const url = `/queues/${encodeURIComponent(id)}`; const { d, load, run, busy, toast, wait } = useLive<Queue>(url); const [edit, setEdit] = useState(false);
  useEffect(() => { const off = onEvent('loop.queue', (e: any) => { if (e?.id === id) load(); }); return () => { off(); }; }, [id, load]);
  if (!d) return <Screen><Header title={$t("app.screens.LoopLive.queuelive", "QueueLive")} />{wait}</Screen>;
  const leave = async () => { if (await confirm({ title: $t(K + 'leave_q', 'Leave this line?'), message: $t(K + 'leave_m', 'You lose your number.'), ok: $t(K + 'leave', 'Leave'), cancel: $t(K + 'stay', 'Stay'), destructive: true })) run(() => call('DELETE', `${url}/ticket`)); };
  const next = (missed: boolean) => run(() => call('POST', `${url}/next`, { missed }));
  return <View style={{ flex: 1 }}><Screen onRefresh={load}>
    <Header title={d.title} sub={[d.area, d.owner.name].join(' · ')} />
    <Card><Text style={T.h2}>{d.serving ? `${$t(K + 'serving', 'Now')}: ${d.serving}` : $t(K + 'nobody', 'Nobody has been called yet')}</Text>
      <Text style={[T.small, { marginTop: 4 }]}>{`${$t(K + 'waiting', 'Waiting')}: ${d.waiting}`}{d.open ? '' : ` · ${d.stopped ? $t(K + 'stopped', 'Closed by LoopVib') : $t(K + 'closed', 'Closed')}`}</Text></Card>
    {d.isOwner ? <Card style={{ marginTop: S.md }}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
      <Btn small title={$t(K + 'next', 'Call next')} disabled={busy || (!d.waiting && !d.serving)} onPress={() => next(false)} />
      {d.serving ? <Btn small kind="ghost" title={$t(K + 'missed', 'Didn’t come, call next')} disabled={busy} onPress={() => next(true)} /> : null}
      {d.stopped ? null : <Btn small kind="ghost" title={d.open ? $t(K + 'close', 'Close line') : $t(K + 'reopen', 'Open again')} disabled={busy} onPress={() => run(() => call('PUT', url, { title: d.title, area: d.area, most: d.most, open: !d.open }))} />}
      <Btn small kind="ghost" title={$t(K + 'edit', 'Edit')} onPress={() => setEdit(!edit)} /></View></Card>
      : d.my ? <Card style={{ marginTop: S.md }}><Text style={T.h2}>{`${$t(K + 'your_number', 'Your number')}: ${d.my.number}`}</Text>
        <Text style={[T.body, { marginVertical: 8 }]}>{d.my.status === 'called' ? $t(K + 'turn', 'It’s your turn') : `${$t(K + 'ahead', 'People before you')}: ${d.my.ahead}`}</Text>
        <Btn small kind="danger" title={$t(K + 'leave', 'Leave')} disabled={busy} onPress={leave} /></Card>
      : <Btn title={$t(K + 'take', 'Take a number')} disabled={busy || !d.open || d.waiting >= d.most} onPress={() => run(() => call('POST', `${url}/ticket`))} style={{ marginTop: S.md }} />}
    {edit && d.isOwner ? <LineForm at={d} busy={busy} save={b => run(async () => { await call('PUT', url, b); setEdit(false); })} /> : null}
    {!d.isOwner ? <Btn small kind="ghost" icon="flag" title={$t(K + 'report', 'Report')} onPress={() => navigation.navigate('SpeakUp', { target: { type: 'loop_queue', id: d.id } })} style={{ marginTop: S.md }} /> : null}
  </Screen>{toast}</View>;
}

export function SafeCircle({ navigation }: any) {
  const { d, setD, load, run, busy, toast, wait, turn } = useLive<Help>('/safe-circle'); const [note, setNote] = useState(''); const [failed, setFailed] = useState(false);
  const running = !!d && (!!d.mine || d.calls.length > 0);
  useFocusEffect(useCallback(() => {      // while a call is running: who is coming, without a touch. No internet: what is on the page stays
    if (!running) return; const t = setInterval(() => { const n = turn.current; call<Help>('GET', '/safe-circle').then(x => { if (n === turn.current) setD(x); }).catch(() => {}); }, 15_000); return () => clearInterval(t);
  }, [running, setD, turn]));
  const says = (s: string | null) => s === 'coming' ? $t(K + 'coming', 'Coming') : s === 'here' ? $t(K + 'here', 'With you') : $t(K + 'no_answer', 'No answer yet');
  const ask = async () => { if (await confirm({ title: $t(K + 'ask_q', 'Ask your helpers for help?'), message: d!.helpers.map(h => h.name).join(', '), ok: $t(K + 'ask', 'Ask for help'), cancel: $t(K + 'cancel', 'Cancel'), destructive: true })) run(async () => { try { await call('POST', '/safe-circle', { note: note.trim() }); setFailed(false); setNote(''); } catch (e) { setFailed(true); throw e; } }); };
  return <View style={{ flex: 1 }}><Screen onRefresh={load}>
    <Header title={$t("app.screens.LoopLive.safecircle", "SafeCircle")} sub={$t(K + 'safe_sub', 'Ask the friends you chose for help')} />
    <Card style={{ borderColor: C.danger }}><Text style={T.body}>{$t(K + 'not_emergency', 'LoopVib is not an emergency service and can’t promise that help comes. If you’re in danger, call 112.')}</Text>
      <Btn small kind="danger" title={$t(K + 'call112', 'Call 112')} onPress={() => { Linking.openURL('tel:112').catch(() => {}); }} style={{ marginTop: 10 }} /></Card>
    {failed ? <Card style={{ marginTop: S.md, borderColor: C.danger }}><Text style={T.h3} accessibilityRole="alert">{$t(K + 'not_sent', 'Not sent. Call 112 or try again.')}</Text></Card> : null}
    {!d ? wait : <>
      {d.mine ? <Card style={{ marginTop: S.md }}><Text style={T.h3}>{$t(K + 'asked', 'You asked for help')}</Text>{d.mine.note ? <Text style={T.small}>{d.mine.note}</Text> : null}
        {d.mine.nobodyTold ? <View style={{ marginTop: S.sm }} accessibilityLiveRegion="assertive"><Text style={[T.h3, { color: C.danger }]} accessibilityRole="alert">{$t(K + 'nobody_told', 'No helper has been told. Call 112 now.')}</Text>
          <Btn small kind="danger" title={$t(K + 'call112', 'Call 112')} onPress={() => { Linking.openURL('tel:112').catch(() => {}); }} style={{ marginTop: 6, alignSelf: 'flex-start' }} /></View>
          : typeof d.mine.sent === 'number' ? <Text style={[T.tiny, { marginTop: 4 }]}>{$t(K + 'sent_to', 'ALERT SENT TO')} {d.mine.sent}/{d.mine.people.length}</Text> : null}
        {d.mine.people.map(p => <Row key={p.user.id} icon={p.status ? 'check' : 'clock'} title={p.user.name} sub={`${says(p.status)}${p.told === false ? ` · ${$t(K + 'not_told_yet', 'not told yet')}` : ''}`} />)}
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}><Btn small title={$t(K + 'fine', 'I’m fine now')} disabled={busy} onPress={() => run(() => call('POST', `/safe-circle/${d.mine!.id}/end`))} />
          {Date.now() - d.mine.at > 600_000 ? <Btn small kind="danger" title={$t(K + 'again', 'Ask again')} disabled={busy} onPress={ask} /> : null}
          <Btn small kind="ghost" icon="pin" title={$t(K + 'location', 'Share my location')} onPress={() => navigation.navigate('Orbit')} /></View></Card>
        : <Card style={{ marginTop: S.md }}>
          <Text style={[T.small, { marginBottom: 8 }]}>{d.helpers.length ? `${$t(K + 'helpers', 'Your helpers')}: ${d.helpers.map(h => h.canReach === false ? `${h.name} (${$t(K + 'cant_reach', 'an alert can’t reach their phone')})` : h.name).join(', ')}` : $t(K + 'no_helpers', 'Choose your helpers first.')}</Text>
          {d.helpers.length ? <><Field label={$t(K + 'note', 'What’s happening (optional)')} value={note} onChangeText={setNote} maxLength={140} /><Btn kind="danger" title={$t(K + 'ask', 'Ask for help')} disabled={busy} onPress={ask} /></> : null}
          <Btn small kind="ghost" title={$t(K + 'choose', 'Choose helpers')} onPress={() => navigation.navigate('SilentCheck')} style={{ marginTop: 8 }} /></Card>}
      {d.calls.map(c => <Card key={c.id} style={{ marginTop: S.md }}><Text style={T.h3}>{`${c.user.name} ${$t(K + 'needs', 'needs help')}`}</Text>{c.note ? <Text style={T.body}>{c.note}</Text> : null}
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}>
          <Btn small title={$t(K + 'im_coming', 'I’m coming')} disabled={busy || c.my === 'coming'} onPress={() => run(() => call('POST', `/safe-circle/${c.id}/answer`, { status: 'coming' }))} />
          <Btn small kind="ghost" title={$t(K + 'im_here', 'I’m with them')} disabled={busy || c.my === 'here'} onPress={() => run(() => call('POST', `/safe-circle/${c.id}/answer`, { status: 'here' }))} /></View></Card>)}
      <Btn small kind="ghost" title={$t(K + 'lines', 'Help lines')} onPress={() => navigation.navigate('PageView', { slug: 'sos-lane' })} style={{ marginTop: S.md }} /></>}
  </Screen>{toast}</View>;
}
