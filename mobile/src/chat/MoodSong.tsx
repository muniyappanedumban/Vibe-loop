// R171 Status with a song (features.moodSong, OFF): the song on a Mood plays for whoever may see the Mood; the author adds, changes or
// removes it from the Sounds library (PUT /status/{id}/song). Nothing shows while the switch is off or the Mood has no song.
import { vsp } from '../theme/tokens';
import React, { useState } from 'react';
import { View, Text, TextInput, Pressable } from 'react-native';
import { t as $t, useConfig } from '../lib/config';
import { call, online } from '../lib/api';
import { AudioPlayer } from '../components/AudioPlayer';
import { CBtn, ct } from './ui';
import { CC } from './theme';

type Song = { id: string; title: string; artist?: string; url: string; durationSec?: number };

export function MoodSong({ id, song, mine, onChange }: { id: string; song?: Song | null; mine: boolean; onChange?: (s: Song | null) => void }) {
  const on = useConfig(c => (c.cfg.features as any)?.moodSong === true);
  const [open, setOpen] = useState(false); const [q, setQ] = useState(''); const [hits, setHits] = useState<Song[] | null>(null); const [err, setErr] = useState('');
  if (!on) return null;
  const find = () => { if (!online()) return setErr($t('app.chat.MoodSong.offline', "You're offline."));
    setErr(''); call<{ items: Song[] }>('GET', `/sounds${q.trim() ? `?q=${encodeURIComponent(q.trim())}` : ''}`).then(r => setHits(r.items.slice(0, 12))).catch(e => setErr(e.message)); };
  const put = (soundId: string | null) => call<{ song: Song | null }>('PUT', `/status/${id}/song`, { soundId }).then(r => { onChange?.(r.song); setOpen(false); setHits(null); }).catch(e => setErr(e.message));
  return (
    <View style={{ gap: 6 }}>
      {song ? <AudioPlayer url={song.url} title={song.title} sub={song.artist} durationSec={song.durationSec} /> : null}
      {mine ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
        <CBtn small kind="ghost" title={song ? $t('app.chat.MoodSong.change', 'Change song') : $t('app.chat.MoodSong.add', 'Add a song')} onPress={() => { setOpen(!open); if (!hits) find(); }} />
        {song ? <CBtn small kind="ghost" title={$t('app.chat.MoodSong.remove', 'Remove song')} onPress={() => put(null)} /> : null}
      </View> : null}
      {mine && open ? <View style={{ gap: 4 }}>
        <TextInput value={q} onChangeText={setQ} onSubmitEditing={find} placeholder={$t('app.chat.MoodSong.search', 'Search songs')} accessibilityLabel={$t('app.chat.MoodSong.search', 'Search songs')}
          style={{ borderWidth: 1, borderColor: CC.line, borderRadius: 10, padding: vsp(10), color: CC.ink }} />
        {(hits ?? []).map(s => <Pressable key={s.id} accessibilityRole="button" onPress={() => put(s.id)} style={{ minHeight: 44, justifyContent: 'center' }}>
          <Text style={ct.h3}>{s.title}{s.artist ? ` · ${s.artist}` : ''}</Text></Pressable>)}
        {hits && !hits.length ? <Text style={ct.small}>{$t('app.chat.MoodSong.none', 'No songs found.')}</Text> : null}
      </View> : null}
      {err ? <Text style={ct.small} accessibilityRole="alert">{err}</Text> : null}
    </View>
  );
}
