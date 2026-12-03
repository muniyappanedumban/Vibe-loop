// Notes & plans (features.myPlans, OFF): who it's shared with, folders, and a copy to keep. Nobody is put into anything: the server sends an invitation first.
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Platform, Share, Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { call, online, useSession } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { findPeople, notesText, type ExportNote } from '../lib/plans';
import { Btn, Card, Chip, Field, LoadState } from '../components/UI';

type Friend = { id: string; name: string; handle: string };
export type Folder = { id: string; name: string };
type Run = (method: string, path: string, body?: any) => Promise<boolean>;
const wrap = { flexDirection: 'row' as const, flexWrap: 'wrap' as const, gap: S.sm };

/** My friends, read when somebody is to be picked or named. null: not read yet. */
export function useFriends(want: boolean) {
  const me = useSession(s => s.activeId); const [list, setList] = useState<Friend[] | null>(null); const [err, setErr] = useState<string | null>(null); const [n, setN] = useState(0);
  useEffect(() => {
    setList(null); setErr(null); if (!want || !online()) return; let live = true; const who = scope();
    call<{ friends: Friend[] }>('GET', '/friends').then(r => { if (live && same(who)) setList(r.friends ?? []); }).catch(e => { if (live && same(who)) setErr(e.message); }); return () => { live = false; };
  }, [want, me, n]);
  return { list, err, again: () => setN(x => x + 1) };
}

/** Chips to pick friends. Somebody picked earlier who is no friend any more stays picked until they're taken out. */
export function People({ value, onChange }: { value: string[]; onChange: (ids: string[]) => void }) {
  const { list, err, again } = useFriends(true); const [q, setQ] = useState('');
  if (!list) return <LoadState loading={!err && online()} err={err} offline={!online()} onRetry={again} />;
  const others = value.filter(id => !list.some(f => f.id === id)); const flip = (id: string) => onChange(value.includes(id) ? value.filter(x => x !== id) : [...value, id]);
  if (!list.length && !others.length) return <Text style={T.small}>{$t("app.screens.planShare.no_friends", "Add friends in Hush first. Then you can share with them.")}</Text>;
  return <View style={{ gap: S.sm }}>
    {list.length > 8 ? <Field label={$t("app.screens.planShare.find", "Find a friend")} value={q} onChangeText={setQ} maxLength={40} autoCapitalize="none" /> : null}
    <View style={wrap}>{findPeople(list, q, value).map(f => <Chip key={f.id} label={f.name} active={value.includes(f.id)} onPress={() => flip(f.id)} />)}
      {others.map(id => <Chip key={id} label={$t("app.screens.planShare.someone", "Someone else")} active onPress={() => flip(id)} />)}</View>
    <Text style={T.small}>{$t("app.screens.planShare.asked", "They get an invitation and choose whether to accept.")}</Text>
  </View>;
}

/** On my own note or to-do. */
export function ShareWith({ shared, path, run, busy }: { shared: string[]; path: string; run: Run; busy: boolean }) {
  const [pick, setPick] = useState<string[] | null>(null);
  if (!pick) return <Btn small kind="ghost" icon="users" title={shared.length ? `${$t("app.screens.planShare.shared_with", "Shared with")} ${shared.length}` : $t("app.screens.planShare.share", "Share")} onPress={() => setPick(shared)} />;
  const changed = [...pick].sort().join() !== [...shared].sort().join();
  return <View style={{ width: '100%', gap: S.sm }}><People value={pick} onChange={setPick} />
    <View style={wrap}><Btn small disabled={busy || !changed} title={$t("app.screens.planShare.save", "Save")} onPress={async () => { if (await run('PATCH', path, { shared: pick })) setPick(null); }} />
      <Btn small kind="ghost" title={$t("app.screens.planShare.close", "Close")} onPress={() => setPick(null)} /></View></View>;
}

/** Who comes to my plan; for somebody else's plan: my own answer. */
export function Answers({ plan, mine, run, busy }: { plan: { id: string; owner?: string; guests?: string[]; rsvp?: Record<string, string>; myRsvp?: string | null }; mine: boolean; run: Run; busy: boolean }) {
  const guests = mine ? plan.guests ?? [] : []; const { list } = useFriends(guests.length > 0);
  const WORD: Record<string, string> = { yes: $t("app.screens.planShare.yes", "Coming"), maybe: $t("app.screens.planShare.maybe", "Maybe"), no: $t("app.screens.planShare.no", "Not coming") };
  if (!mine) return <View style={wrap}>{Object.keys(WORD).map(a => <Chip key={a} label={WORD[a]} active={plan.myRsvp === a} onPress={() => { if (!busy) run('POST', `/me/planner/events/${plan.owner}/${plan.id}/rsvp`, { answer: a }); }} />)}</View>;
  return <>{guests.map(id => <Text key={id} style={T.small}>{list?.find(f => f.id === id)?.name ?? $t("app.screens.planShare.someone", "Someone else")}: {WORD[plan.rsvp?.[id] ?? ''] ?? $t("app.screens.planShare.waiting", "No answer yet")}</Text>)}</>;
}

/** Folders above the notes: look at one, add one, remove the open one (its notes stay). */
export function Folders({ list, open, setOpen, run, busy }: { list: Folder[]; open: string | null; setOpen: (id: string | null) => void; run: Run; busy: boolean }) {
  const [name, setName] = useState<string | null>(null); const [sure, setSure] = useState(false); useEffect(() => setSure(false), [open]);
  return <View style={{ gap: S.sm, marginTop: S.md }}>
    <View style={wrap}>{list.length ? <Chip label={$t("app.screens.planShare.all", "All notes")} active={!open} onPress={() => setOpen(null)} /> : null}
      {list.map(f => <Chip key={f.id} label={f.name} active={open === f.id} onPress={() => setOpen(f.id)} />)}
      <Chip icon="plus" label={$t("app.screens.planShare.new_folder", "New folder")} active={name !== null} onPress={() => setName(name === null ? '' : null)} /></View>
    {name !== null ? <Card style={{ gap: S.sm }}><Field label={$t("app.screens.planShare.folder_name", "Folder name")} value={name} onChangeText={setName} maxLength={40} />
      <Btn small disabled={busy || !name.trim()} title={$t("app.screens.planShare.add_folder", "Add folder")} onPress={async () => { if (await run('POST', '/me/notes/folders', { name: name.trim() })) setName(null); }} /></Card> : null}
    {open ? (sure ? <View style={{ gap: S.sm }}><Text style={T.small}>{$t("app.screens.planShare.folder_sure", "The folder goes. The notes in it stay.")}</Text>
      <View style={wrap}><Btn small kind="danger" disabled={busy} title={$t("app.screens.planShare.remove_folder", "Remove folder")} onPress={async () => { if (await run('DELETE', `/me/notes/folders/${open}`)) setOpen(null); }} /><Btn small kind="ghost" title={$t("app.screens.planShare.keep", "Keep")} onPress={() => setSure(false)} /></View></View>
      : <View style={wrap}><Btn small kind="ghost" title={$t("app.screens.planShare.remove_folder", "Remove folder")} onPress={() => setSure(true)} /></View>) : null}
  </View>;
}

/** My own notes as a text: a file in a browser, the phone's share window in the app. Private notes only when asked for. */
export function ExportNotes({ show }: { show: (m: string, k?: any) => void }) {
  const [open, setOpen] = useState(false); const [priv, setPriv] = useState(false); const [busy, setBusy] = useState(false);
  if (!open) return <Btn small kind="ghost" icon="download" title={$t("app.screens.planShare.export", "Save a copy of my notes")} onPress={() => { setPriv(false); setOpen(true); }} />;
  const go = async () => {
    if (busy) return; setBusy(true); const who = scope();
    try {
      const text = notesText(await call<ExportNote[]>('GET', '/me/notes/export?fmt=json', undefined, 60000), priv); if (!same(who)) return;
      if (!text) { show($t("app.screens.planShare.nothing", "There's nothing to save."), 'err'); return; }
      if (Platform.OS === 'web') { const a = document.createElement('a'); const url = URL.createObjectURL(new Blob([text], { type: 'text/plain' })); a.href = url; a.download = 'vibeloop-notes.txt'; a.click(); setTimeout(() => URL.revokeObjectURL(url), 4000); }
      else await Share.share({ title: $t("app.screens.planShare.file_title", "My notes"), message: text });
      if (same(who)) setOpen(false);
    } catch (e: any) { if (same(who)) show(e.message, 'err'); } finally { setBusy(false); }
  };
  return <Card style={{ gap: S.sm }}><Text style={T.small}>{$t("app.screens.planShare.export_hint", "The copy isn't locked: whoever has it can read it.")}</Text>
    <View style={wrap}><Chip label={$t("app.screens.planShare.with_private", "With my private notes")} active={priv} onPress={() => setPriv(!priv)} /></View>
    <View style={wrap}><Btn small disabled={busy} title={$t("app.screens.planShare.save_copy", "Save copy")} onPress={go} /><Btn small kind="ghost" title={$t("app.screens.planShare.close", "Close")} onPress={() => setOpen(false)} /></View></Card>;
}
