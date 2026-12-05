import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { t as $t } from '../lib/config';
import { call } from '../lib/api';
import { C, S, T } from '../theme/tokens';
import { Card, Btn, Chip, Section, Field } from '../components/UI';
import { CREATOR_CATEGORIES, Identity, parseCreatorLinks, shownIdentity } from '../lib/multiIdentity';

/** L1179 (features.multiIdentity, OFF; shown by AccountMode only when the switch is on): one account, a personal and a creator profile.
 * The creator one needs a professional account mode, reached above through the account-mode upgrade and its "confirm it's you". */
export function MultiIdentity({ show }: { show: (msg: string, kind?: 'err') => void }) {
  const [id, setId] = useState<Identity | null>(null); const [busy, setBusy] = useState(false); const [editing, setEditing] = useState(false);
  const [name, setName] = useState(''); const [bio, setBio] = useState(''); const [links, setLinks] = useState(''); const [cat, setCat] = useState<string>('creator');
  const fill = (v: Identity) => { setId(v); const c = v.creator; setName(c?.name ?? ''); setBio(c?.bio ?? ''); setLinks((c?.links ?? []).join('\n')); setCat(c?.category ?? 'creator'); };
  useEffect(() => { call<Identity>('GET', '/me/identity').then(fill).catch(() => setId(null)); }, []);
  const send = async (path: string, body: Record<string, unknown>, done: string) => {
    if (busy) return; setBusy(true);
    try { fill(await call<Identity>('PUT', path, body)); setEditing(false); show(done); }
    catch (e: any) { show(e.message, 'err'); }
    finally { setBusy(false); }
  };
  const saveCreator = () => {
    if (!id) return;
    const l = parseCreatorLinks(links, id.linksMax);
    if (l.bad.length) { show($t("app.screens.MultiIdentity.links_https", "Links must start with https://"), 'err'); return; }
    if (l.tooMany) { show($t("app.screens.MultiIdentity.links_too_many", "Up to {n} links").replace('{n}', String(id.linksMax)), 'err'); return; }
    send('/me/identity/creator', { name: name.trim() || null, bio: bio.trim(), links: l.links, category: cat }, $t("app.screens.MultiIdentity.saved", "Creator profile saved"));
  };
  if (!id) return null;
  const shown = shownIdentity(id);
  return (
    <Section title={$t("app.screens.MultiIdentity.title", "Profile people see")}><Card>
      <Text style={[T.small, { marginBottom: 8 }]}>{$t("app.screens.MultiIdentity.about", "One account, two profiles. Followers, privacy and blocks stay the same; people see the one you pick.")}</Text>
      <View style={{ flexDirection: 'row', gap: 8 }}>
        <Chip label={$t("app.screens.MultiIdentity.personal", "Personal")} active={shown === 'personal'} onPress={() => shown !== 'personal' && send('/me/identity/active', { active: 'personal' }, $t("app.screens.MultiIdentity.now_personal", "People now see your personal profile"))} />
        <Chip label={$t("app.screens.MultiIdentity.creator", "Creator")} active={shown === 'creator'} onPress={() => id.creatorAvailable && id.creator && shown !== 'creator' ? send('/me/identity/active', { active: 'creator' }, $t("app.screens.MultiIdentity.now_creator", "People now see your creator profile")) : undefined} />
      </View>
      {!id.creatorAvailable ? <Text style={[T.small, { marginTop: 8, color: C.inkSoft }]}>{$t("app.screens.MultiIdentity.needs_pro", "A creator profile needs a Professional account. Choose Professional above.")}</Text> : null}
      {id.creatorAvailable && !id.creator && !editing ? <View style={{ marginTop: 8 }}><Btn small title={$t("app.screens.MultiIdentity.set_up", "Set up creator profile")} onPress={() => setEditing(true)} /></View> : null}
      {id.creatorAvailable && id.creator && !editing ? <View style={{ marginTop: 8 }}><Btn small kind="ghost" title={$t("app.screens.MultiIdentity.edit", "Edit creator profile")} onPress={() => setEditing(true)} /></View> : null}
      {editing ? <View style={{ marginTop: S.md }}>
        <Field label={$t("app.screens.MultiIdentity.name", "Creator name")} value={name} onChangeText={setName} placeholder={id.personal.name} maxLength={60} />
        <Field label={$t("app.screens.MultiIdentity.bio", "Creator bio")} value={bio} onChangeText={setBio} multiline maxLength={300} />
        <Field label={$t("app.screens.MultiIdentity.links", "Links, one per line")} value={links} onChangeText={setLinks} multiline autoCapitalize="none" />
        <Text style={[T.tiny, { marginBottom: 6 }]}>{$t("app.screens.MultiIdentity.category", "Category")}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: 8 }}>{CREATOR_CATEGORIES.map(c => <Chip key={c} label={c} active={cat === c} onPress={() => setCat(c)} />)}</View>
        <View style={{ flexDirection: 'row', gap: 8 }}><Btn small title={$t("app.screens.MultiIdentity.save", "Save")} disabled={busy} onPress={saveCreator} /><Btn small kind="ghost" title={$t("app.screens.AccountMode.cancel", "Cancel")} onPress={() => setEditing(false)} /></View>
      </View> : null}
    </Card></Section>
  );
}
