// RAJI folders (RAJI page sample 5; server raji_folders.py; features.rajiFolders, OFF): one piece of work in one place. A folder only points to chats, drafts, films,
// notes and files where they already live; taking something out never deletes it. Pages of text are kept here, with their older versions.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Linking, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { Btn, Chip, Field, Header, LoadState, Row, Screen, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { Card, Text } from './rjiKit';
import { mediaUri } from '../components/AudioPlayer';
import { C, S, T } from '../theme/tokens';
import { call } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { confirm } from '../lib/dialog';
import { heldText, holdText } from '../lib/keepText';
import { heldPage } from '../lib/keepTextRule';
import { dateTime } from '../lib/locale';
import { uploadMedia } from '../lib/uploads';
import { placeOf, type Thing } from '../lib/rajiFolders';

const K = 'app.screens.RajiFolders.'; const w = (k: string, en: string) => $t(K + k, en);
type Folder = { id: string; name: string; at: number; count?: number; items?: Thing[] }; type Page = { id: string; title: string; body: string; version: number; at: number; older: { version: number; at: number; title: string }[] };
const NAMES: [Thing['kind'], string][] = [['chat', 'Chats with RAJI'], ['page', 'Pages'], ['draft', 'Drafts and films'], ['note', 'Notes'], ['file', 'Files']];
const ICON = { chat: 'comment', page: 'text', draft: 'image', note: 'bookmark', file: 'link' } as Record<Thing['kind'], any>; const say = (e: any) => e?.message ?? w('failed', 'That did not work. Please try again.'); const row = { flexDirection: 'row', flexWrap: 'wrap', gap: S.sm } as const;

export function RajiFolders({ route, navigation }: any) {
  const on = useConfig(x => (x.cfg.features as any).rji === true && (x.cfg.features as any).rajiFolders === true); const id = route?.params?.id as string | undefined, page = route?.params?.page as string | undefined;
  if (!on) return <Screen><Header title={w('title', 'Folders')} /><OffNote text={w('off', 'Folders are not available right now.')} of={['rji', 'rajiFolders']} /></Screen>;
  return page ? <OnePage key={page} id={page} /> : id ? <OneFolder key={id} id={id} navigation={navigation} /> : <All navigation={navigation} />;
}

function All({ navigation }: any) {
  const [xs, setXs] = useState<Folder[] | null>(null), [most, setMost] = useState(0), [err, setErr] = useState<string | null>(null), [name, setName] = useState(''), [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const load = useCallback(() => { setErr(null); call<{ items: Folder[]; most: number }>('GET', '/raji/folders').then(r => { setXs(r.items); setMost(r.most); }, e => setErr(say(e))); }, []); useFocusEffect(useCallback(() => { load(); }, [load]));
  const add = async () => { if (busy || !name.trim()) return; setBusy(true); try { const f = await call<Folder>('POST', '/raji/folders', { name: name.trim() }); setName(''); navigation.push('RajiFolders', { id: f.id }); } catch (e) { show(say(e), 'err'); } finally { setBusy(false); } };
  return <View style={{ flex: 1 }}><Screen><Header title={w('title', 'Folders')} sub={w('sub', 'One piece of work in one place: chats, drafts, films, notes and files')} />
    <Card><Field label={w('new', 'New folder')} placeholder={w('new_eg', 'For example: Shop opening')} value={name} onChangeText={setName} maxLength={60} onSubmitEditing={add} /><Btn small icon="plus" title={w('make', 'Make the folder')} disabled={busy || !name.trim() || (!!xs && xs.length >= most)} onPress={add} />
      {xs && xs.length >= most ? <Text style={[T.small, { marginTop: S.sm }]}>{w('full', 'You have {n} folders, as many as you can. Delete one to make another.').replace('{n}', String(xs.length))}</Text> : null}</Card>
    <LoadState loading={!xs && !err} err={err} onRetry={load} empty={xs && !xs.length ? w('none', 'No folders yet.') : null} />
    {xs?.length ? <Card>{xs.map(f => <Row key={f.id} icon="bookmark" title={f.name} sub={`${f.count === 1 ? w('one', '1 thing') : w('many', '{n} things').replace('{n}', String(f.count ?? 0))} · ${dateTime(f.at)}`} onPress={() => navigation.push('RajiFolders', { id: f.id })} />)}</Card> : null}
  </Screen>{toast}</View>;
}

function OneFolder({ id, navigation }: { id: string; navigation: any }) {
  const [f, setF] = useState<Folder | null>(null), [err, setErr] = useState<string | null>(null), [adding, setAdding] = useState(false), [pick, setPick] = useState<Thing[] | null>(null), [kind, setKind] = useState<Thing['kind']>('chat'), [name, setName] = useState<string | null>(null), [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const load = useCallback(() => { setErr(null); call<Folder>('GET', `/raji/folders/${id}`).then(setF, e => setErr(say(e))); }, [id]); useFocusEffect(useCallback(() => { load(); }, [load]));
  const run = async (p: () => Promise<unknown>) => { if (busy) return; setBusy(true); try { await p(); } catch (e) { show(say(e), 'err'); } finally { setBusy(false); } }; const set = (m: string, path: string, b?: any) => run(() => call<Folder>(m as any, `/raji/folders/${id}${path}`, b).then(setF));
  const open = () => { setAdding(!adding); if (!pick) call<{ items: Thing[] }>('GET', '/raji/folders/pick').then(r => setPick(r.items), e => { setPick([]); show(say(e), 'err'); }); };
  const file = (brand: boolean) => run(async () => { const D = require('expo-document-picker'); const r = await D.getDocumentAsync({ copyToCacheDirectory: true, multiple: false }); const a = r.canceled ? null : r.assets[0]; if (!a) return; const up = await uploadMedia(a.uri, a.mimeType ?? 'application/octet-stream', a.name ?? 'file');
    setF(await call<Folder>('POST', `/raji/folders/${id}/items`, { kind: 'file', id: 'file', url: up.url, name: (a.name ?? '').slice(0, 80), brand })); });
  const out = async (x: Thing) => { if (x.kind === 'page' && !(await confirm({ title: w('page_delete', 'Delete this page?'), message: w('page_delete_sub', 'Its older versions go too. This can’t be undone.'), ok: w('delete', 'Delete'), destructive: true }))) return; await set('DELETE', `/items/${x.kind}/${encodeURIComponent(x.id)}`); };
  const gone = async () => { if (!(await confirm({ title: w('delete_ask', 'Delete this folder?'), message: w('delete_sub', 'Its pages are deleted. Chats, drafts, films, notes and files stay where they are.'), ok: w('delete', 'Delete'), destructive: true }))) return; await run(async () => { await call('DELETE', `/raji/folders/${id}`); navigation.goBack(); }); };
  const go = (x: Thing) => { if (x.kind === 'page') return navigation.push('RajiFolders', { page: x.id }); if (x.kind === 'file') { if (x.view) Linking.openURL(mediaUri(x.view)).catch(e => show(say(e), 'err')); else show(w('checking', 'This file is still being checked.')); return; } const p = placeOf(x); if (p) navigation.navigate(p.to, p.params, p.to === 'Main' ? { pop: true } : undefined); };
  if (!f) return <Screen><Header title={w('title', 'Folders')} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>; const have = new Set(f.items!.map(x => x.kind + x.id)), free = (pick ?? []).filter(x => x.kind === kind && !have.has(x.kind + x.id)), no = w('untitled', 'No name');
  return <View style={{ flex: 1 }}><Screen><Header title={f.name} sub={w('in', 'Everything stays where it lives. The folder only shows it here.')} />
    <View style={[row, { marginBottom: S.md }]}><Btn small icon="plus" title={adding ? w('done', 'Done') : w('add', 'Put something in')} onPress={open} /><Btn small kind="ghost" icon="text" title={w('page', 'New page')} disabled={busy} onPress={() => run(async () => { const p = await call<Page>('POST', `/raji/folders/${id}/pages`, { title: '', body: '' }); navigation.push('RajiFolders', { page: p.id }); })} /></View>
    {adding ? <Card><View style={[row, { marginBottom: S.sm }]}>{NAMES.filter(([k]) => k !== 'page').map(([k, l]) => <Chip key={k} label={w('k_' + k, l)} active={kind === k} onPress={() => setKind(k)} />)}</View>
      {kind === 'file' ? <View style={row}><Btn small kind="ghost" icon="link" title={w('file', 'A file')} disabled={busy} onPress={() => file(false)} /><Btn small kind="ghost" icon="palette" title={w('brand', 'A brand file: logo, colours, letters')} disabled={busy} onPress={() => file(true)} /></View>
        : !pick ? <LoadState loading /> : free.length ? free.map(x => <Row key={x.id} icon={ICON[x.kind]} title={x.title || no} sub={x.at ? dateTime(x.at) : undefined} right={<Btn small kind="ghost" title={w('put', 'Put in')} disabled={busy} onPress={() => set('POST', '/items', { kind: x.kind, id: x.id })} />} />) : <Text style={T.small}>{w('nothing', 'Nothing more of this kind.')}</Text>}</Card> : null}
    {!f.items!.length ? <LoadState empty={w('empty', 'This folder is empty.')} /> : null}
    {NAMES.map(([k, l]) => { const xs = f.items!.filter(x => x.kind === k); return xs.length ? <Card key={k}><Text style={[T.h3, { marginBottom: S.xs }]}>{w('k_' + k, l)}</Text>{xs.map(x => <Row key={x.id} icon={x.brand ? 'palette' : x.type === 'film' ? 'film' : ICON[k]} title={x.title || no} sub={[x.brand ? w('is_brand', 'Brand file') : '', x.type === 'film' ? w('film', 'Film') : '', x.at ? dateTime(x.at) : ''].filter(Boolean).join(' · ') || undefined} onPress={() => go(x)}
      right={<Btn small kind="ghost" title={k === 'page' ? w('delete', 'Delete') : w('out', 'Take out')} disabled={busy} onPress={() => out(x)} />} />)}</Card> : null; })}
    <Card>{name === null ? <View style={row}><Btn small kind="ghost" title={w('rename', 'Change the name')} onPress={() => setName(f.name)} /><Btn small kind="danger" title={w('delete_folder', 'Delete the folder')} onPress={gone} /></View>
      : <><Field label={w('name', 'Name')} value={name} onChangeText={setName} maxLength={60} /><View style={row}><Btn small title={w('save', 'Save')} disabled={busy || !name.trim()} onPress={() => set('PATCH', '', { name: name.trim() }).then(() => setName(null))} /><Btn small kind="ghost" title={w('no', 'No')} onPress={() => setName(null)} /></View></>}</Card>
  </Screen>{toast}</View>;
}

function OnePage({ id }: { id: string }) {
  const [p, setP] = useState<Page | null>(null), [err, setErr] = useState<string | null>(null), [title, setTitle] = useState(''), [body, setBody] = useState(''), [busy, setBusy] = useState(false), [old, setOld] = useState<{ version: number; at: number; title: string; body: string } | null>(null), [list, setList] = useState(false); const { toast, show } = useToast();
  const take = (x: Page) => { setP(x); setTitle(x.title); setBody(x.body); setOld(null); }; const drop = useRef<() => void>(() => {}); const HELD = `raji.page.${id}`;
  const load = () => { setErr(null); call<Page>('GET', `/raji/pages/${id}`).then(async x => { take(x); const h = await heldText(HELD); drop.current = h.drop; const mine = heldPage(h.t, x); if (mine) { setTitle(mine.title); setBody(mine.body); show(w('back_again', 'Your words from last time are back. Tap Save to keep them.')); } else if (h.t) h.drop(); }, e => setErr(say(e))); }; useEffect(load, [id]);
  const now = useRef({ p, title, body }); now.current = { p, title, body }; const changed = !!p && (p.title !== title.trim() || p.body !== body);
  useEffect(() => () => { const n = now.current; if (n.p && (n.p.title !== n.title.trim() || n.p.body !== n.body)) call('PUT', `/raji/pages/${id}`, { title: n.title, body: n.body, baseVersion: n.p.version }).then(holdText(HELD, JSON.stringify({ title: n.title, body: n.body }))).catch(() => {}); }, [id]);      // leaving the page keeps what was written; without internet it stays on the phone and is back next time
  const run = async (f: () => Promise<Page>, done: string) => { if (busy) return; setBusy(true); try { take(await f()); drop.current(); show(done); } catch (e) { show(say(e), 'err'); } finally { setBusy(false); } };
  if (!p) return <Screen><Header title={w('a_page', 'Page')} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  return <View style={{ flex: 1 }}><Screen><Header title={title.trim() || w('a_page', 'Page')} sub={changed ? w('not_saved', 'Not saved yet') : w('saved_at', 'Saved {t}').replace('{t}', dateTime(p.at))} right={<Btn small title={w('save', 'Save')} disabled={busy || !changed} onPress={() => run(() => call<Page>('PUT', `/raji/pages/${id}`, { title, body, baseVersion: p.version }), w('saved', 'Saved'))} />} />
    <Card><Field label={w('heading', 'Title')} value={title} onChangeText={setTitle} maxLength={120} /><Field label={w('text', 'Text')} value={body} onChangeText={setBody} multiline maxLength={20000} style={{ minHeight: 220, textAlignVertical: 'top' }} /></Card>
    {p.older.length ? <Card><Row icon="clock" title={w('older', 'Older versions')} sub={String(p.older.length)} onPress={() => setList(!list)} />{list ? p.older.map(x => <View key={x.version}><Row title={dateTime(x.at)} sub={x.title || undefined} onPress={() => (old?.version === x.version ? setOld(null) : call<any>('GET', `/raji/pages/${id}/older/${x.version}`).then(setOld, e => show(say(e), 'err')))} />
      {old?.version === x.version ? <View style={{ paddingBottom: S.sm }}><Text selectable style={[T.body, { color: C.ink }]}>{old.body || w('blank', 'Nothing was written yet.')}</Text><Btn small kind="ghost" title={w('back', 'Bring this one back')} disabled={busy || changed} style={{ marginTop: S.sm, alignSelf: 'flex-start' }} onPress={() => run(() => call<Page>('POST', `/raji/pages/${id}/older/${x.version}`), w('is_back', 'It is back. The other one is kept too.'))} /></View> : null}</View>) : null}</Card> : null}
  </Screen>{toast}</View>;
}
