// Audit A/P4 a song on the Glow profile (features.profileSong, OFF). Visitors press play; it never starts by itself and nothing is downloaded before that.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { useIsFocused } from '@react-navigation/native';
import { t as $t, useConfig } from '../lib/config';
import { call, online, useSession } from '../lib/api';
import { AudioPlayer } from './AudioPlayer';
import { Btn, Card, Chip, Field, LoadState } from './UI';
import { S, T } from '../theme/tokens';

export type Song = { id: string; title: string; artist: string; url: string; durationSec: number };
const useOn = () => useConfig(s => (s.cfg.features as any).profileSong === true);
const name = (s: Song) => [s.title, s.artist].filter(Boolean).join(' · ');

export function ProfileSong({ song }: { song?: Song | null }) {
  const on = useOn(); const [open, setOpen] = useState(false);
  const focused = useIsFocused(); useEffect(() => setOpen(false), [song?.id, focused]);   // another screen on top stops it
  if (!on || !song) return null;
  return <View style={{ marginTop: S.sm, alignItems: open ? 'stretch' : 'flex-start' }}>{open ? <AudioPlayer start url={song.url} title={song.title} sub={song.artist} durationSec={song.durationSec} />
    : <Btn small kind="ghost" icon="play" title={name(song)} onPress={() => setOpen(true)} />}</View>;
}

/** Edit profile: pick the song, or take it away. */
export function ProfileSongCard({ show }: { show: (m: string, k?: any) => void }) {
  const on = useOn(); const account = useSession(s => s.activeId); const [song, setSong] = useState<Song | null | undefined>(); const [err, setErr] = useState<string | null>(null);
  const [q, setQ] = useState(''); const [found, setFound] = useState<Song[] | null>(null); const [busy, setBusy] = useState(false); const here = () => useSession.getState().activeId === account;
  const load = () => { setErr(null); call<{ song: Song | null }>('GET', '/me/profile-song').then(r => { if (here()) setSong(r.song); }).catch(e => { if (here()) setErr(e.message); }); };
  useEffect(() => { setSong(undefined); setFound(null); if (on && online()) load(); }, [on, account]);
  if (!on) return null;
  const run = async (f: () => Promise<void>) => { if (busy) return; setBusy(true); try { await f(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const find = () => run(async () => { const r = await call<{ items: (Song & { source: string; by: { id: string } | null })[] }>('GET', `/sounds${q.trim() ? `?q=${encodeURIComponent(q.trim())}` : ''}`); if (here()) setFound(r.items.filter(s => s.source === 'library' || s.by?.id === account)); });
  const pick = (sound: string | null) => run(async () => { const r = await call<{ song: Song | null }>('PUT', '/me/profile-song', { sound }); if (here()) { setSong(r.song); setFound(null); show($t("app.components.ProfileSong.saved", "Saved")); } });
  return <Card style={{ marginBottom: 12 }}>
    <Text style={T.h3}>{$t("app.components.ProfileSong.title", "Profile song")}</Text>
    <Text style={T.small}>{$t("app.components.ProfileSong.hint", "People who open your Glow profile can play it. It never starts by itself.")}</Text>
    {song === undefined ? <LoadState loading={!err} err={err} onRetry={load} /> : <View style={{ gap: S.sm, marginTop: S.sm }}>
      {song ? <><ProfileSong song={song} /><Btn small kind="ghost" disabled={busy} title={$t("app.components.ProfileSong.remove", "Remove song")} onPress={() => pick(null)} /></> : null}
      <Field label={$t("app.components.ProfileSong.search", "Search songs")} value={q} onChangeText={setQ} maxLength={60} onSubmitEditing={find} returnKeyType="search" />
      <Btn small disabled={busy} title={$t("app.components.ProfileSong.find", "Find")} onPress={find} />
      {found ? found.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>{found.map(s => <Chip key={s.id} label={name(s)} active={s.id === song?.id} onPress={() => pick(s.id)} />)}</View>
        : <Text style={T.small}>{$t("app.components.ProfileSong.none", "No songs found.")}</Text> : null}</View>}
  </Card>;
}
