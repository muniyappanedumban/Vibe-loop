// Owner 16 Dec (yes to the features page): moving photos (features.movingPhotos, OFF). Server: photo_paper_extras.py.
import { vfs, vsp } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { t as $t, useSwitch } from '../lib/config';
import { call } from '../lib/api';
import { useFlickMuted } from '../lib/sound';
import { movingName, movingQuery } from '../lib/movingPhoto';
import { showUrl } from '../lib/showUrl';
import { Icon } from './Icon';
import { VideoClip } from './VideoClip';

/** Lies over a photo that can move: a small button that plays its film once, over the photo. Nothing for any other photo. */
export function MovingOver({ uri, h }: { uri?: string | null; h: number }) {
  const on = useSwitch('movingPhotos'); const name = on ? movingName(uri) : null; const [film, setFilm] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [no, setNo] = useState(false); const [muted] = useFlickMuted();   // the kept choice; the film lies under the photo's own touch area, so no button on it
  useEffect(() => { setFilm(null); setNo(false); }, [uri]);
  useEffect(() => { if (!film) return; const t = setTimeout(() => setFilm(null), 8000); return () => clearTimeout(t); }, [film]);   // the longest film is 5 seconds
  if (!name || no) return null;
  const play = () => { if (film) return setFilm(null); if (busy) return; setBusy(true); call<{ url: string }>('GET', `/media/moving/${name}${movingQuery(uri!)}`).then(r => setFilm(r.url)).catch(() => setNo(true)).finally(() => setBusy(false)); };
  return <View pointerEvents="box-none" style={StyleSheet.absoluteFill}>
    {film ? <View pointerEvents="none" style={StyleSheet.absoluteFill}><VideoClip uri={showUrl(film)!} h={h} once muted={muted} onEnd={() => setFilm(null)} onError={() => { setFilm(null); setNo(true); }} /></View> : null}
    <Pressable onPress={play} accessibilityRole="button" accessibilityState={{ busy }} accessibilityLabel={film ? $t("app.components.MovingPhoto.stop", "Stop the moving photo") : $t("app.components.MovingPhoto.play", "Play the moving photo")} hitSlop={10}
      style={{ position: 'absolute', left: 10, bottom: 10, flexDirection: 'row', alignItems: 'center', gap: 5, borderRadius: 999, paddingHorizontal: vsp(11), paddingVertical: vsp(7), backgroundColor: 'rgba(10,12,24,0.62)' }}>
      <Icon name={film ? 'pause' : 'play'} size={13} color="#fff" /><Text style={{ color: '#fff', fontSize: vfs(12), fontWeight: '700' }}>{$t("app.components.MovingPhoto.moving", "Moving")}</Text></Pressable></View>;
}
