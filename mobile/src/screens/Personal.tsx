// CAT10K personal tools: Focus modes (M025), Tasks (M036) and Notes (M037).
// Server: /me/focus*, /me/planner/tasks*, /me/notes*. Each is switched by the admin catalogue (catalog.off in /app-config);
// the server refuses switched-off actions (403), so the screens only show what is on.
import React, { useCallback, useState } from 'react';
import { View, Text, ActivityIndicator } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { C, T } from '../theme/tokens';
import { Screen, Header, Card, Row, Btn, Field, Chip, Toggle, useToast, LoadError } from '../components/UI';
import { call, useSession } from '../lib/api';
import { itemId, useCatalogOn } from '../lib/catalog10k';

function useLoad<X>(path: string): [X | null, string | null, () => void] {
  const [d, setD] = useState<X | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { setErr(null); call<X>('GET', path).then(setD).catch(e => setErr(e.message)); }, [path]);
  useFocusEffect(load);
  return [d, err, load];
}

const MODES: [string, string][] = [['work', 'Work'], ['study', 'Study'], ['sleep', 'Sleep'], ['travel', 'Travel'], ['driving', 'Driving'], ['meeting', 'Meeting'], ['gaming', 'Gaming'], ['family', 'Family time'], ['custom', 'Custom']];
type Focus = { current: string | null; until: number | null; modes: Record<string, { mute: { hush: boolean; glow: boolean }; schedule: any; name: string | null }>; stats: Record<string, number> };

export function FocusModes() {
  const [d, err, reload] = useLoad<Focus>('/me/focus'); const { toast, show } = useToast();
  const run = async (fn: () => Promise<any>, ok?: string) => { try { await fn(); ok && show(ok); reload(); } catch (e: any) { show(e.message, 'err'); } };
  const onH = useCatalogOn(itemId(25, 1, 1), 'hush'), onG = useCatalogOn(itemId(25, 1, 1), 'glow'); const on = onH || onG;
  return (
    <View style={{ flex: 1 }}>
      <Screen>
        <Header title="Focus modes" sub="Hold back notifications while you work, study or sleep" />
        {!d ? (err ? <LoadError msg={err} onRetry={reload} /> : <ActivityIndicator color={C.violet} />) : (<>
          <Card>
            <Text style={T.h3}>{d.current ? `${MODES.find(m => m[0] === d.current)?.[1]} is on` : 'No focus mode on'}</Text>
            {d.until ? <Text style={T.small}>Until {new Date(d.until).toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}</Text> : null}
            {d.current ? <Btn small kind="ghost" title="Turn off" onPress={() => run(() => call('POST', '/me/focus/activate', { mode: null }), 'Focus off')} style={{ marginTop: 10 }} /> : null}
          </Card>
          {on ? MODES.map(([k, label]) => {
            const m = d.modes[k];
            return (
              <Card key={k} style={{ marginTop: 12 }}>
                <Text style={T.h3}>{k === 'custom' && m.name ? m.name : label}</Text>
                <Text style={T.small}>{d.stats[k] ? `${d.stats[k]} notifications held back` : 'Allowed people and chats still get through'}</Text>
                <Toggle label="Mute Hush" value={m.mute.hush} onChange={v => run(() => call('PUT', `/me/focus/${k}`, { mute: { hush: v } }))} />
                <Toggle label="Mute Glow" value={m.mute.glow} onChange={v => run(() => call('PUT', `/me/focus/${k}`, { mute: { glow: v } }))} />
                <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>
                  <Chip label="1 hour" onPress={() => run(() => call('POST', '/me/focus/activate', { mode: k, minutes: 60 }), `${label} on for 1 hour`)} />
                  <Chip label="Until I turn it off" onPress={() => run(() => call('POST', '/me/focus/activate', { mode: k }), `${label} on`)} />
                  <Chip label="Reset" onPress={() => run(() => call('DELETE', `/me/focus/${k}`), 'Reset')} />
                </View>
              </Card>);
          }) : <Card style={{ marginTop: 12 }}><Text style={T.small}>Focus modes are turned off right now.</Text></Card>}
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
        <Header title="Tasks" sub="Your to-dos, shared lists and reminders" />
        <Card>
          <Field label="New task" value={title} onChangeText={setTitle} placeholder="Buy tickets" />
          <Btn title="Add" disabled={!title.trim()} onPress={add} />
        </Card>
        {searchOn ? <Field label="Search" value={q} onChangeText={setQ} placeholder="Search tasks" /> : null}
        {!d ? (err ? <LoadError msg={err} onRetry={reload} /> : <ActivityIndicator color={C.violet} />) : !d.items.length ? <Text style={[T.small, { marginTop: 12 }]}>No tasks yet.</Text> : (
          <Card style={{ marginTop: 12 }}>{d.items.map(t => (
            <Row key={t.id} icon={t.done ? 'check' : 'clock'} title={t.title} tint={t.priority === 'high' ? C.danger : C.violet}
              sub={[t.due ? `Due ${new Date(t.due).toLocaleDateString('en-IN')}` : null, t.checklist.length ? `${t.checklist.filter(c => c.done).length}/${t.checklist.length} done` : null, t.owner ? 'Shared with you' : null].filter(Boolean).join(' · ') || undefined}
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
        <Header title="Notes" sub="Quick notes, saved links and private notes" />
        <Card>
          <Field label="New note or link" value={body} onChangeText={setBody} placeholder="Idea, list or https://…" multiline />
          {privOn ? <Toggle label="Private (encrypted on our server)" value={priv} onChange={setPriv} /> : null}
          <Btn title="Save" disabled={!body.trim()} onPress={add} />
        </Card>
        {searchOn ? <Field label="Search" value={q} onChangeText={setQ} placeholder="Search notes" /> : null}
        {!d ? (err ? <LoadError msg={err} onRetry={reload} /> : <ActivityIndicator color={C.violet} />) : !d.items.length ? <Text style={[T.small, { marginTop: 12 }]}>No notes yet.</Text> : (
          <Card style={{ marginTop: 12 }}>{d.items.map(n => (
            <Row key={n.id} icon={n.url ? 'globe' : n.private ? 'lock' : 'text'} title={n.title || (n.body || n.url || '').slice(0, 60)}
              sub={[n.pinned ? 'Pinned' : null, n.tags.length ? n.tags.map(t => `#${t}`).join(' ') : null, n.owner ? 'Shared with you' : null].filter(Boolean).join(' · ') || undefined}
              onPress={() => pin(n)} />))}</Card>)}
      </Screen>
      {toast}
    </View>
  );
}
