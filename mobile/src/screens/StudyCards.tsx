// Study cards (backend/app/flashcards.py, features.flashcards, OFF): your own question cards, which come back after 1, 2, 4… days, and one reminder a day. Only you see them.
import { t as $t } from '../lib/config';
import React, { useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Screen, useToast } from '../components/UI';
import { call } from '../lib/api';
import { useGet } from '../lib/useGet';
import { HOURS, hourLabel } from '../lib/studyHours';

type SCard = { id: string; front: string; back: string; subject: string; box: number; due: number };
const K = 'app.screens.StudyCards.'; const wrap = { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm } as const;

export function StudyCards() {
  const [subject, setSubject] = useState(''); const q = subject ? `&subject=${encodeURIComponent(subject)}` : '';
  const due = useGet<{ items: SCard[] }>(`/me/flashcards?due=true${q}`); const all = useGet<{ items: SCard[]; subjects: string[] }>(`/me/flashcards?due=false${q}`);
  const prog = useGet<{ cards: number; due: number; reviewsThisWeek: number }>('/me/study-progress'); const rem = useGet<{ hour: number | null }>('/me/study-reminder');
  const [seen, setSeen] = useState(false); const [f, setF] = useState({ front: '', back: '', subject: '' }); const [sure, setSure] = useState<string | null>(null); const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const again = () => Promise.all([due.load(), all.load(), prog.load()]);
  const act = async (run: () => Promise<unknown>, done?: string) => { if (busy) return; setBusy(true); try { await run(); if (done) show(done); } catch (e: any) { show(e?.message ?? $t(K + 'wrong', 'Something went wrong'), 'err'); } finally { setBusy(false); } };
  const now = due.d?.items[0];
  const answer = (result: 'again' | 'good' | 'easy') => act(async () => { await call('POST', `/me/flashcards/${now!.id}/review`, { result }); setSeen(false); await again(); });
  const add = () => act(async () => { await call('POST', '/me/flashcards', { ...f, subject: f.subject || subject }); setF({ front: '', back: '', subject: f.subject }); await again(); }, $t(K + 'added', 'Card added'));
  const subjects = all.d?.subjects ?? [];
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t(K + 'title', 'Study cards')} sub={$t(K + 'sub', 'Only you see them')} />
    {due.err && !due.d ? <LoadState err={due.err} onRetry={again} /> : !due.d ? <LoadState loading /> : <>
      {subjects.length > 1 ? <View style={[wrap, { marginTop: 0, marginBottom: S.md }]}><Chip label={$t(K + 'every', 'All subjects')} active={!subject} onPress={() => { setSubject(''); setSeen(false); }} />{subjects.map(x => <Chip key={x} label={x} active={subject === x} onPress={() => { setSubject(x); setSeen(false); }} />)}</View> : null}
      <Card style={{ marginBottom: S.md }}>{now ? <>
        <Text style={T.small}>{now.subject} · {$t(K + 'left', '{n} to do now').replace('{n}', String(due.d.items.length))}</Text>
        <Text style={[T.h3, { marginTop: S.sm }]}>{now.front}</Text>
        {seen ? <><Text style={[T.body, { marginTop: S.md }]} accessibilityLiveRegion="polite">{now.back}</Text>
          <View style={wrap}><Btn small kind="ghost" disabled={busy} title={$t(K + 'again', 'Again')} onPress={() => answer('again')} /><Btn small disabled={busy} title={$t(K + 'good', 'I knew it')} onPress={() => answer('good')} /><Btn small kind="ghost" disabled={busy} title={$t(K + 'easy', 'Easy')} onPress={() => answer('easy')} /></View></>
          : <Btn title={$t(K + 'show', 'Show the answer')} onPress={() => setSeen(true)} style={{ marginTop: S.md }} />}</>
        : <Text style={T.body}>{all.d?.items.length ? $t(K + 'done', 'Nothing to study now. Your cards come back when it is time.') : $t(K + 'none', 'No cards yet. Write your first one below.')}</Text>}
        {prog.d?.cards ? <Text style={[T.small, { marginTop: S.md }]}>{$t(K + 'week', '{n} cards · {r} answers this week').replace('{n}', String(prog.d.cards)).replace('{r}', String(prog.d.reviewsThisWeek))}</Text> : null}</Card>
      <Card style={{ marginBottom: S.md }}><Text style={[T.h3, { marginBottom: S.sm }]}>{$t(K + 'new', 'New card')}</Text>
        <Field label={$t(K + 'front', 'Question')} value={f.front} onChangeText={front => setF({ ...f, front })} multiline maxLength={500} /><Field label={$t(K + 'back', 'Answer')} value={f.back} onChangeText={back => setF({ ...f, back })} multiline maxLength={2000} />
        <Field label={$t(K + 'subject', 'Subject (optional)')} value={f.subject} onChangeText={x => setF({ ...f, subject: x })} maxLength={40} />
        <Btn small icon="plus" title={$t(K + 'add', 'Add card')} disabled={busy || !f.front.trim() || !f.back.trim()} onPress={add} style={{ alignSelf: 'flex-start' }} /></Card>
      {rem.d ? <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{$t(K + 'remind', 'Remind me once a day')}</Text><Text style={T.small}>{$t(K + 'remind_sub', 'Only on days when cards are waiting.')}</Text>
        <View style={wrap}><Chip label={$t(K + 'off', 'Off')} active={rem.d.hour == null} onPress={() => act(async () => rem.setD(await call('PUT', '/me/study-reminder', { hour: null })))} />{HOURS(rem.d.hour).map(h => <Chip key={h} label={hourLabel(h)} active={rem.d!.hour === h} onPress={() => act(async () => rem.setD(await call('PUT', '/me/study-reminder', { hour: h })))} />)}</View></Card> : null}
      {all.d?.items.length ? <Card><Text style={[T.h3, { marginBottom: S.sm }]}>{$t(K + 'mine', 'My cards')}</Text>{all.d.items.map(c => <View key={c.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 8, minHeight: 48 }}>
        <Text style={{ flex: 1, color: C.ink }} numberOfLines={2}>{c.front}</Text>
        {sure === c.id ? <><Btn small kind="danger" disabled={busy} title={$t(K + 'delete', 'Delete')} onPress={() => act(async () => { await call('DELETE', `/me/flashcards/${c.id}`); setSure(null); setSeen(false); await again(); })} /><Btn small kind="ghost" title={$t(K + 'keep', 'Keep')} onPress={() => setSure(null)} /></>
          : <Btn small iconOnly kind="ghost" icon="trash" title={$t(K + 'delete', 'Delete')} onPress={() => setSure(c.id)} />}</View>)}</Card> : null}
    </>}
  </Screen>{toast}</View>;
}
