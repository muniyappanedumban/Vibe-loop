// One picker for "who sees it": chosen people, or everyone except some. By @ID, name or (chosenPickNumber) a phone number; friends first; saved groups. lib/chosenRules.ts has the rules.
import { inkOn } from '../lib/contrast';
import React, { useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, LoadState, Segmented } from './UI';
import { Icon } from './Icon';
import { call, online } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { t as $t, useConfig } from '../lib/config';
import { asNumber, Chosen, Person, toggled } from '../lib/chosenRules';

type Group = { name: string; people: Person[] };
export function ChosenPicker({ value, onChange }: { value: Chosen; onChange: (c: Chosen) => void }) {
  const f = useConfig(s => s.cfg.features) as any; const numberOn = f.chosenPickNumber === true && f.contactMatch === true; const groupsOn = f.chosenPosts === true || f.chosenFlicks === true;
  const [q, setQ] = useState(''); const [friends, setFriends] = useState<Person[]>([]); const [hits, setHits] = useState<Person[] | null>(null); const [groups, setGroups] = useState<Group[] | null>(null); const [noGroups, setNoGroups] = useState<string | null>(null);   // null = not read yet: a save sends the whole list, so nothing is saved over groups that were not read
  const [said, setSaid] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [name, setName] = useState('');
  const num = numberOn ? asNumber(q) : null;
  const readGroups = () => { const me = scope(); setNoGroups(null); call<{ items: Group[] }>('GET', '/me/share-groups').then(r => { if (same(me)) setGroups(r.items); }).catch((e: any) => { if (same(me)) setNoGroups(e?.message || $t('app.ux6.load_failed', "Couldn't load this. Try again.")); }); };
  useEffect(() => { if (!online()) return; let live = true; const me = scope();
    call<any>('GET', '/friends').then(r => { if (live && same(me)) setFriends(r?.friends ?? []); }).catch((e: any) => { if (live && same(me)) setSaid(e?.message ?? null); });
    if (groupsOn) readGroups();
    return () => { live = false; }; }, [groupsOn]);
  useEffect(() => { const k = q.trim().replace(/^@/, ''); setSaid(null); if (k.length < 2 || asNumber(q) || !online()) { setHits(null); return; } let live = true;
    const t = setTimeout(() => call<any>('GET', `/search/v2?q=${encodeURIComponent(k)}&type=people&limit=10`).then(r => { if (live) setHits(r?.people ?? []); }).catch((e: any) => { if (live) setSaid(e?.message ?? null); }), 250);
    return () => { live = false; clearTimeout(t); }; }, [q]);
  const byNumber = () => { if (!num || busy) return; const me = scope(); setBusy(true); setSaid(null);
    call<{ items: Person[] }>('POST', '/me/chosen/number', { phone: num }).then(r => { if (!same(me)) return; setHits(r.items); if (!r.items.length) setSaid($t("app.components.ChosenPicker.no_number", "Nobody to show. Only people who let others find them by number appear here.")); })
      .catch((e: any) => { if (same(me)) setSaid(e?.message ?? null); }).finally(() => setBusy(false)); };
  const saveGroups = (next: Group[]) => { if (busy) return; const me = scope(); setBusy(true); setSaid(null);
    call<{ items: Group[] }>('PUT', '/me/share-groups', { items: next.map(g => ({ name: g.name, ids: g.people.map(p => p.id) })) }).then(r => { if (same(me)) { setGroups(r.items); setName(''); } }).catch((e: any) => { if (same(me)) setSaid(e?.message ?? null); }).finally(() => setBusy(false)); };
  const picked = new Set(value.people.map(p => p.id)); const rows = [...value.people, ...(hits ?? friends.slice(0, 30)).filter(p => !picked.has(p.id))];
  return <Card style={{ marginTop: S.sm }}>
    <Segmented options={[{ key: 'only', label: $t("app.components.ChosenPicker.only", "Only these people") }, { key: 'except', label: $t("app.components.ChosenPicker.except", "Everyone except") }]} value={value.mode} onChange={(k: string) => onChange({ ...value, mode: k as Chosen['mode'] })} />
    <Text style={[T.small, { marginVertical: S.sm }]}>{value.mode === 'only' ? $t("app.components.ChosenPicker.only_why", "Nobody else can find it, and they don’t see who else you picked.") : $t("app.components.ChosenPicker.except_why", "The people you pick can’t find it and aren’t told.")}</Text>
    {groupsOn && !groups && noGroups ? <LoadState err={noGroups} onRetry={readGroups} /> : null}
    {groups?.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.sm }}>{groups.map(g => <Chip key={g.name} icon="user" label={`${g.name} (${g.people.length})`} onPress={() => onChange({ ...value, people: [...value.people, ...g.people.filter(p => !picked.has(p.id))] })} />)}</View> : null}
    <Field placeholder={numberOn ? $t("app.components.ChosenPicker.find_number", "Name, @ID or phone number") : $t("app.components.ChosenPicker.find", "Name or @ID")} accessibilityLabel={numberOn ? $t("app.components.ChosenPicker.find_number", "Name, @ID or phone number") : $t("app.components.ChosenPicker.find", "Name or @ID")} value={q} onChangeText={v => { setQ(v); setHits(null); }} maxLength={40} autoCapitalize="none" autoCorrect={false} />
    {num ? <Btn small title={$t("app.components.ChosenPicker.look_up", "Look up this number")} disabled={busy} onPress={byNumber} /> : null}
    {hits && !hits.length && !num && !said ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginVertical: S.sm }]}>{$t("app.components.ChosenPicker.nobody", "Nobody found")}</Text> : null}
    {said ? <Text accessibilityLiveRegion="polite" style={[T.small, { marginVertical: S.sm }]}>{said}</Text> : null}
    {rows.map(p => { const on = picked.has(p.id); return <Pressable key={p.id} onPress={() => onChange(toggled(value, p))} accessibilityRole="checkbox" accessibilityState={{ checked: on }} accessibilityLabel={p.name} style={{ flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: 48 }}>
      <View style={{ flex: 1 }}><Text style={T.body} numberOfLines={1}>{p.name}</Text>{p.handle ? <Text style={T.small} numberOfLines={1}>{'@' + p.handle.replace(/^@/, '')}</Text> : null}</View>
      <View style={{ width: 24, height: 24, borderRadius: 8, borderWidth: 2, borderColor: on ? C.violet : C.line, backgroundColor: on ? C.violet : 'transparent', alignItems: 'center', justifyContent: 'center' }}>{on ? <Icon name="check" size={14} color={inkOn(C.violet)} /> : null}</View>
    </Pressable>; })}
    {groupsOn && groups && value.people.length ? <View style={{ marginTop: S.sm }}>
      <Field label={$t("app.components.ChosenPicker.group_name", "Save these people as a group")} value={name} onChangeText={setName} maxLength={40} />
      <Btn small kind="ghost" title={$t("app.components.ChosenPicker.save_group", "Save group")} disabled={busy || !name.trim()} onPress={() => saveGroups([...groups.filter(g => g.name !== name.trim()), { name: name.trim(), people: value.people }])} />
    </View> : null}
    {groups?.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>{groups.map(g => <Btn key={g.name} small kind="ghost" title={`${$t("app.components.ChosenPicker.delete_group", "Delete group")} ${g.name}`} disabled={busy} onPress={() => saveGroups(groups.filter(x => x !== g))} />)}</View> : null}
  </Card>;
}
/** The author's own Drop: who it is for, changed and saved here. */
export function ChosenOfPost({ postId, onSaid }: { postId: string; onSaid: (m: string, err?: 'err') => void }) {
  const [c, setC] = useState<Chosen | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { let live = true; call<Chosen>('GET', `/posts/${encodeURIComponent(postId)}/chosen`).then(r => { if (live) setC({ mode: r.mode, people: r.people }); }).catch((e: any) => { if (live) onSaid(e?.message ?? '', 'err'); }); return () => { live = false; }; }, [postId]);
  if (!c) return null;
  const save = () => { const me = scope(); setBusy(true); call<Chosen>('PUT', `/posts/${encodeURIComponent(postId)}/chosen`, { mode: c.mode, ids: c.people.map(p => p.id) }).then(r => { if (same(me)) { setC({ mode: r.mode, people: r.people }); onSaid($t("app.components.ChosenPicker.saved", "Saved. Anyone you took off can’t open it any more.")); } })
    .catch((e: any) => { if (same(me)) onSaid(e?.message ?? '', 'err'); }).finally(() => setBusy(false)); };
  return <><ChosenPicker value={c} onChange={setC} /><Btn small title={$t("app.components.ChosenPicker.save", "Save who sees it")} disabled={busy || !c.people.length} style={{ marginTop: S.sm }} onPress={save} /></>;
}
