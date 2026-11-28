// CAT10K M094.A02 quick notes (vibeloop4): private notes to yourself, pin, search, optional reminder.
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Field, Btn, Chip, LoadError, useToast } from '../components/UI';
import { call } from '../lib/api';

const IN = [{ k: 'none', l: 'No reminder', ms: 0 }, { k: '1h', l: 'In 1 hour', ms: 3_600_000 }, { k: 'eve', l: 'This evening', ms: -1 }, { k: 'tmr', l: 'Tomorrow 9 am', ms: -2 }];
const when = (k: string) => { const d = new Date(); if (k === '1h') return Date.now() + 3_600_000;
  if (k === 'eve') { d.setHours(19, 0, 0, 0); return d.getTime() > Date.now() ? d.getTime() : d.getTime() + 86_400_000; }
  if (k === 'tmr') { d.setDate(d.getDate() + 1); d.setHours(9, 0, 0, 0); return d.getTime(); } return null; };

export function QuickNotes() {
  const { toast, show } = useToast();
  const [rows, setRows] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const [text, setText] = useState(''); const [rem, setRem] = useState('none'); const [q, setQ] = useState('');
  const load = () => { setErr(null); call<any>('GET', `/me/notes${q.trim() ? `?q=${encodeURIComponent(q.trim())}` : ''}`).then(r => setRows(r.items)).catch(e => setErr(e.message)); };
  useEffect(load, []);
  const add = () => call('POST', '/me/notes', { text, remindAt: when(rem) }).then(() => { setText(''); setRem('none'); load(); }).catch(e => show(e.message, 'err'));
  return <Screen>
    <Header title="Quick notes" sub="Only you can see these" />
    <Card style={{ marginBottom: 10 }}>
      <Field placeholder="Write a note…" value={text} onChangeText={setText} multiline maxLength={2000} />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginVertical: 6 }}>{IN.map(o => <Chip key={o.k} label={o.l} active={rem === o.k} onPress={() => setRem(o.k)} />)}</View>
      <Btn title="Save note" disabled={!text.trim()} onPress={add} />
    </Card>
    <Field placeholder="Search notes" value={q} onChangeText={setQ} onEndEditing={load} returnKeyType="search" />
    {err ? <LoadError msg={err} onRetry={load} /> : !rows ? <Text style={T.small}>Loading…</Text> : !rows.length ? <Text style={T.small}>No notes yet.</Text> :
      rows.map(n => <Card key={n.id} style={{ marginTop: 8 }}>
        <Text style={T.body}>{n.pinned ? '📌 ' : ''}{n.text}</Text>
        {n.remindAt ? <Text style={T.small}>{n.reminded ? 'Reminded' : 'Reminder'} · {new Date(n.remindAt).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })}</Text> : null}
        <View style={{ flexDirection: 'row', gap: 6, marginTop: 6 }}>
          <Btn small kind="ghost" title={n.pinned ? 'Unpin' : 'Pin'} onPress={() => call('PUT', `/me/notes/${n.id}`, { pinned: !n.pinned }).then(load)} />
          <Btn small kind="ghost" title="Delete" onPress={() => call('DELETE', `/me/notes/${n.id}`).then(load)} /></View>
      </Card>)}
    {toast}
  </Screen>;
}
