// R167-10 VibeArchive (tab vibeloop7): Save Stack collections, saved Drops and my archived Drops in one place (GET /me/vibe-archive). Changes stay in those screens.
// features.vibeArchive (strict OFF) and my own off, asked by the server.
import { useSectionOn } from '../lib/useSection';
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { Mo } from '../lib/motionKit';
import { Header, LoadState, Row, Screen } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { S, T } from '../theme/tokens';
import { ago } from '../lib/util';
import { vibeArchiveOn } from '../lib/vibeModules';

type Arch = { collections: { id: string; name: string; count: number }[]; saved: string[]; archived: string[]; archivedItems?: { id: string; text: string; at: number }[] };

export function VibeArchive({ navigation }: any) {
  const on = useConfig(s => vibeArchiveOn(s.cfg.features)); const stackOn = useSectionOn('SaveStack'); const moods = useSectionOn('OldMoods'); const back = useSectionOn('PostArchive'), stories = useSectionOn('BlinkArchive');
  const [d, setD] = useState<Arch | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { if (!online()) return; setErr(null); call<Arch>('GET', '/me/vibe-archive').then(setD).catch(e => setErr(e?.message ?? 'Could not load')); };
  useEffect(() => { if (on) load(); }, [on]);
  return <Screen onRefresh={on && online() ? async () => load() : undefined}>
    <Header title={$t("app.screens.VibeArchive.title", "Archive")} sub={$t("app.screens.VibeArchive.sub", "Everything you keep, together")} />
    {!on ? <OffNote text={$t("app.screens.VibeArchive.off", "Archive isn't available right now.")} of={['vibeArchive']} /> : <LoadState offline={!online()} loading={!d && !err} err={d ? null : err} onRetry={load} />}
    {on && d ? <Mo motionKey="glow.interest_chips" trigger={d.collections.length}>
      <Text style={[T.tiny, { marginTop: S.md }]}>{$t("app.screens.VibeArchive.collections", "Collections")}</Text>
      {d.collections.map(c => <Row key={c.id} icon="library" title={c.name} sub={String(c.count)} onPress={stackOn ? () => navigation.navigate('Saved') : undefined} />)}
      <Row icon="library" title={$t("app.screens.VibeArchive.saved", "Saved Drops")} sub={String(d.saved.length)} onPress={stackOn ? () => navigation.navigate('Saved') : undefined} />
      {moods ? <Row icon="lock" title={$t("app.chat.screens.OldMoods.title", "Old Moods")} sub={$t("app.chat.screens.OldMoods.sub", "Only you can see these")} onPress={() => navigation.navigate('OldMoods')} /> : null}
      <Text style={[T.tiny, { marginTop: S.md }]}>{$t("app.screens.VibeArchive.archived", "Archived Drops")}</Text>
      {!(d.archivedItems ?? d.archived).length ? <Text style={T.small}>{$t("app.screens.VibeArchive.none_archived", "No archived Drops yet. Archive one from its menu and it waits here.")}</Text> : null}
      {(d.archivedItems ?? d.archived.map(id => ({ id, text: '', at: 0 }))).map(x => <Row key={x.id} icon="library" title={x.text || $t("app.screens.VibeArchive.untitled", "Drop without words")} sub={x.at ? ago(x.at) : undefined} onPress={() => navigation.navigate('PostDetail', { id: x.id })} />)}
    </Mo> : null}
    {/* The one archive (S20.7): the pages that bring a post back and save a highlight are opened from here, also when the list above cannot load. */}
    {on && back ? <Row icon="eye" title={$t("app.screens.VibeArchive.bring_back", "Bring an archived post back")} onPress={() => navigation.navigate('PostArchive')} /> : null}
    {on && stories ? <Row icon="archive" title={$t("app.screens.VibeArchive.old_stories", "Old stories and highlights")} onPress={() => navigation.navigate('BlinkArchive')} /> : null}
  </Screen>;
}
