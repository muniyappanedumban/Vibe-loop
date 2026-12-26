// R135 §3: Join clips projects that are kept on the server and open on any phone (features.studioJobs and Draftbox; OFF).
import { vsp } from '../theme/tokens';
import React, { useEffect, useRef, useState } from 'react';
import { View, Text } from 'react-native';
import { Card, Btn, Field } from './UI';
import { T, C } from '../theme/tokens';
import { call } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { Icon } from './Icon';
import { GROUNDS, INK } from './HubTiles';
import { uid } from '../lib/util';
import { DEVICE, deleteDraft } from '../lib/drafts';
import { toBody, fromBody, same, type Edit, type Project } from '../lib/studioProject';

/** `upload` puts every clip and the voice on the server first, and gives the edit back with their links. */
export function StudioProjects({ edit, upload, onOpen, busy, setBusy }: { edit: Edit; upload: () => Promise<Edit>; onOpen: (e: Edit) => void; busy: boolean; setBusy: (b: boolean) => void }) {
  const looped = useSwitch('loopLook'); const [items, setItems] = useState<Project[] | null>(null); const [title, setTitle] = useState(''); const [msg, setMsg] = useState('');
  const [cur, setCur] = useState<{ id: string; version: number } | null>(null); const [saved, setSaved] = useState<object | null>(null);
  const [newer, setNewer] = useState<Project | null>(null); const [fresh, setFresh] = useState(false); const [ask, setAsk] = useState<{ kind: 'open' | 'delete'; p: Project } | null>(null);
  const here = useRef(true); useEffect(() => { here.current = true; return () => { here.current = false; }; }, []);
  const fail = (e: any) => { if (here.current) setMsg(e?.message ?? $t("app.components.StudioProjects.did_not_work", "That didn't work. Try again.")); };
  const load = () => call<{ items: Project[] }>('GET', '/me/drafts?kind=studio').then(r => { if (here.current) setItems(r.items); });
  const some = edit.clips.length > 0 || !!edit.voice; const dirty = some && !same(toBody(title, edit), saved);

  const save = async (force = false) => {
    if (busy) return; setBusy(true); setMsg('');
    const id = cur?.id ?? uid('sp');
    try {
      const body = toBody(title, await upload());
      const d = await call<Project>('PUT', `/me/drafts/${id}`, { kind: 'studio', body, baseVersion: cur?.version, force, device: DEVICE });
      if (!here.current) return;
      setCur({ id, version: d.version }); setSaved(body); setNewer(null); setFresh(false); setMsg($t("app.components.StudioProjects.saved", "Saved. You can open it on any phone you sign in on."));
      if (items) load().catch(() => {});
    } catch (e: any) { if (here.current && e?.status === 409 && e?.body?.current) setNewer(e.body.current); else fail(e); } finally { if (here.current) setBusy(false); }
  };
  const open = (p: Project) => {
    const e = fromBody(p.body); const name = String(p.body?.title ?? ''); onOpen(e);
    setTitle(name); setCur({ id: p.id, version: p.version }); setSaved(toBody(name, e)); setNewer(null); setFresh(false); setAsk(null); setItems(null); setMsg('');
  };
  /** The saved project stays as it is; what comes next is saved as another one. */
  const start = () => { onOpen(fromBody(null)); setTitle(''); setCur(null); setSaved(null); setNewer(null); setAsk(null); setFresh(false); setMsg(''); };
  const del = async (p: Project) => {
    if (busy) return; setBusy(true); setMsg('');
    try { await deleteDraft(p.id); if (!here.current) return; setAsk(null); setItems(x => x?.filter(y => y.id !== p.id) ?? null); if (cur?.id === p.id) { setCur(null); setSaved(null); } }
    catch (e: any) { fail(e); } finally { if (here.current) setBusy(false); }
  };
  const row = { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 } as const;
  return <Card style={{ marginBottom: 12 }}><View testID="studio-projects">
    <Text style={T.h3}>{$t("app.components.StudioProjects.project", "Project")}</Text>
    <Field value={title} onChangeText={setTitle} placeholder={$t("app.components.StudioProjects.name", "Name your project")} maxLength={120} />
    <View style={row}>
      <Btn small title={$t("app.components.StudioProjects.save", "Save project")} disabled={busy || !dirty} onPress={() => save()} />
      <Btn small kind="ghost" title={$t("app.components.StudioProjects.mine", "My projects")} disabled={busy} onPress={() => { setMsg(''); if (items) setItems(null); else load().catch(fail); }} />
      {cur || some ? <Btn small kind="ghost" title={$t("app.components.StudioProjects.new", "New project")} disabled={busy} onPress={() => (dirty ? setFresh(true) : start())} /> : null}
    </View>
    {fresh ? <View><Text style={[T.small, { marginTop: 6 }]}>{$t("app.components.StudioProjects.new_sure", "Start a new project? What you haven't saved here is lost.")}</Text><View style={row}>
      <Btn small title={$t("app.components.StudioProjects.start_new", "Start new")} disabled={busy} onPress={start} />
      <Btn small kind="ghost" title={$t("app.components.StudioProjects.cancel", "Cancel")} onPress={() => setFresh(false)} /></View></View> : null}
    {msg ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginTop: 6 }]}>{msg}</Text> : null}
    {newer ? <View><Text style={[T.small, { marginTop: 6 }]}>{$t("app.components.StudioProjects.changed", "This project was changed on another phone.")}</Text><View style={row}>
      <Btn small title={$t("app.components.StudioProjects.open_newer", "Open the newer one")} disabled={busy} onPress={() => open(newer)} />
      <Btn small kind="ghost" title={$t("app.components.StudioProjects.keep_mine", "Keep mine instead")} disabled={busy} onPress={() => save(true)} /></View></View> : null}
    {items ? (items.length ? items.map((p, i) => <View key={p.id} style={looped ? { marginTop: 12 } : { marginTop: 10, borderTopWidth: 1, borderTopColor: C.line, paddingTop: vsp(8) }}>
      {looped ? <View style={{ minHeight: vsp(168), borderRadius: 30, padding: 16, justifyContent: 'space-between', backgroundColor: GROUNDS[i % GROUNDS.length] }}><View style={{ alignSelf: 'flex-end' }}><Icon name="film" size={30} color={INK} /></View><Text style={[T.h2, { color: INK }]}>{p.title || $t("app.components.StudioProjects.no_name", "No name")}</Text></View>
        : <Text style={T.body}>{p.title || $t("app.components.StudioProjects.no_name", "No name")}</Text>}
      {ask?.p.id === p.id ? <View><Text style={[T.small, { marginTop: 4 }]}>{ask.kind === 'delete' ? $t("app.components.StudioProjects.delete_sure", "Delete this project? It can't be brought back. Your videos stay.") : $t("app.components.StudioProjects.open_sure", "Open it? What you haven't saved here is lost.")}</Text><View style={row}>
        <Btn small kind={ask.kind === 'delete' ? 'danger' : 'prism'} title={ask.kind === 'delete' ? $t("app.components.StudioProjects.delete", "Delete") : $t("app.components.StudioProjects.open", "Open")} disabled={busy} onPress={() => (ask.kind === 'delete' ? del(p) : open(p))} />
        <Btn small kind="ghost" title={$t("app.components.StudioProjects.cancel", "Cancel")} onPress={() => setAsk(null)} /></View></View>
      : <View style={row}><Btn small kind="ghost" title={$t("app.components.StudioProjects.open", "Open")} disabled={busy} onPress={() => (dirty ? setAsk({ kind: 'open', p }) : open(p))} />
        <Btn small kind="ghost" title={$t("app.components.StudioProjects.delete", "Delete")} disabled={busy} onPress={() => setAsk({ kind: 'delete', p })} /></View>}
    </View>) : <Text style={[T.small, { marginTop: 8 }]}>{$t("app.components.StudioProjects.none", "No saved projects yet.")}</Text>) : null}
  </View></Card>;
}
