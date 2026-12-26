// R179 the one in-app player (features.inAppPlayer, OFF): web, Android and iOS through expo-video, as VideoClip. Play/pause, ±10 s,
// a progress bar (SeekBar), in-app fullscreen, mute, speed, quality when the server has HLS renditions (lib/stream.ts, the same
// remembered choice as VideoClip), the post's own captions, picture-in-picture where the phone has it, and loading/error/retry.
// One instance: a new `source` loads into the same player. Plain styling on purpose: it is restyled to the approved prototype.
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { useOneSound } from '../lib/oneSound';
import { setFlickMuted, startsMuted } from '../lib/sound';
import { SpeakerBtn } from './SpeakerBtn';
import { vfs } from '../theme/tokens';
import React, { useEffect, useReducer, useState } from 'react';
import { liveSheet } from '../theme/liveSheet';
import { Platform, Pressable, StyleSheet, Text, View } from 'react-native';
import { MoModal } from '../lib/motion';
import { useVideoPlayer, VideoView } from 'expo-video';
import { clipSource } from '../lib/showUrl';
import { useStream, useQuality } from '../lib/stream';
import { t as $t } from '../lib/config';
import { reduce, initial, SPEEDS, SEEK_STEP, type Source } from '../lib/playerState';
import { usePlayerSwitches } from '../lib/playerSwitches';
import { SeekBar } from './SeekBar';
import { CaptionView, type Caption } from './VideoClip';
import { endOf } from '../lib/movingWords';
import { Icon } from './Icon';
import { C, S, T } from '../theme/tokens';

export type PlayerProps = { source: Source | null; captions?: Caption[]; autoPlay?: boolean; startAt?: number; onClose?: () => void };

export function MediaPlayer({ source, captions = [], autoPlay = true, startAt, onClose }: PlayerProps) {
  const ins = useSafeAreaInsets();   // over the whole screen the bar stays above the phone's own buttons, and beside the camera hole when the phone lies on its side
  const [s, send] = useReducer(reduce, initial);
  const { src, renditions } = useStream(source?.uri ?? '');
  const [quality, setQuality] = useQuality();
  const player = useVideoPlayer(source ? clipSource(src) : null, p => { p.timeUpdateEventInterval = 0.5; }); useOneSound(player);   // one sound app-wide, stops behind other screens
  const [menu, setMenu] = useState<null | 'speed' | 'quality'>(null);
  const sw = usePlayerSwitches();      // R184 item 3: presentation switches (app-enforced)

  // a new video: the same player, a new source (the person's sound and speed stay)
  useEffect(() => { if (source) send({ t: 'load', source: { ...source, hasCaptions: captions.length > 0 }, startAt }); else send({ t: 'close' }); }, [source?.uri]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const subs = [
      player.addListener('statusChange', (e: any) => { if (e.status === 'readyToPlay') send({ t: 'ready', duration: player.duration }); if (e.status === 'error') send({ t: 'error', message: e.error?.message ?? 'error' }); }),
      player.addListener('timeUpdate', (e: any) => send({ t: 'time', position: e.currentTime })),
      player.addListener('playToEnd', () => send({ t: 'ended' })),
    ];
    return () => subs.forEach(x => { try { x.remove(); } catch {} });
  }, [player]);
  // the state drives the player, never the other way round
  useEffect(() => { try { player.muted = s.muted; player.playbackRate = s.speed; } catch {} }, [player, s.muted, s.speed]);
  useEffect(() => { if (source) send({ t: 'mute', on: startsMuted(sw.soundOnDefault) }); }, [source?.uri, sw.soundOnDefault]);      // as last chosen; off when the admin's switch says so (R184 item 3)
  useEffect(() => { if (s.status === 'ready' && autoPlay && sw.autoplay) send({ t: 'play' }); }, [s.status === 'ready']);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { try { if (s.status === 'playing') player.play(); else if (s.status === 'paused' || s.status === 'ended') player.pause(); } catch {} }, [player, s.status]);
  useEffect(() => { if (s.status === 'loading' && s.tries > 0) try { player.replace(clipSource(src)); } catch {} }, [s.status, s.tries]);   // eslint-disable-line react-hooks/exhaustive-deps
  const seek = (to: number) => { send({ t: 'seek', to }); try { player.currentTime = Math.max(0, to); } catch {} };

  if (!source) return null;
  const shown = s.captions ? captions.filter(c => s.position >= c.at && s.position < (c.until ?? c.at + 3)) : [];
  const body = <View style={[st.box, s.fullscreen && st.full]} testID="media-player">
    <VideoView player={player} style={StyleSheet.absoluteFill} nativeControls={false} contentFit="contain" allowsPictureInPicture={Platform.OS !== 'web'}
      onPictureInPictureStart={() => send({ t: 'pip', on: true })} onPictureInPictureStop={() => send({ t: 'pip', on: false })} />
    {shown.map((c, i) => <CaptionView key={i} c={c} sec={s.position} until={endOf(c, captions)} />)}
    {s.status === 'loading' ? <Text style={[st.note, st.txt]} accessibilityLiveRegion="polite">{$t("app.components.MediaPlayer.loading", "Loading…")}</Text> : null}
    {s.status === 'error' ? <View style={st.note}><Text style={st.txt}>{$t("app.components.MediaPlayer.error", "This video can't play right now.")}</Text>
      {s.tries < 3 ? <Pressable hitSlop={{ top: 13, bottom: 13, left: 12, right: 12 }} onPress={() => send({ t: 'retry' })} accessibilityRole="button"><Text style={st.btn}>{$t("app.components.MediaPlayer.retry", "Try again")}</Text></Pressable> : null}</View> : null}
    <View pointerEvents="none" style={st.shade} />
    {/* play, pause and the time are on the seek bar; the row under it has the rest, so that full screen and close fit on a phone */}
    <SeekBar player={player} t={s.position} trim={null} paused={s.status !== 'playing'} onPaused={p => send({ t: p ? 'pause' : 'play' })} onSeek={x => send({ t: 'seek', to: x })} bottom={52} />
    <View style={[st.bar, s.fullscreen && { paddingBottom: S.xs + ins.bottom, paddingLeft: S.xs + ins.left, paddingRight: S.xs + ins.right }]}>
      <Pressable style={st.hit} onPress={() => seek(s.position - SEEK_STEP)} accessibilityRole="button" accessibilityLabel={$t("app.components.MediaPlayer.back10", "Back 10 seconds")}><Text style={st.btn}>−10</Text></Pressable>
      {s.length > 0 ? null : <Pressable style={st.hit} onPress={() => send({ t: 'toggle' })} accessibilityRole="button" accessibilityLabel={s.status === 'playing' ? $t("app.components.MediaPlayer.pause", "Pause") : $t("app.components.MediaPlayer.play", "Play")}><Icon name={s.status === 'playing' ? 'pause' : 'play'} size={26} color="#fff" /></Pressable>}
      <Pressable style={st.hit} onPress={() => seek(s.position + SEEK_STEP)} accessibilityRole="button" accessibilityLabel={$t("app.components.MediaPlayer.fwd10", "Forward 10 seconds")}><Text style={st.btn}>+10</Text></Pressable>
      <View style={{ flex: 1 }} />
      <SpeakerBtn muted={s.muted} onPress={() => { setFlickMuted(!s.muted); send({ t: 'mute' }); }} disc={{ backgroundColor: 'transparent' }} />
      {sw.speedChip ? <Pressable style={st.hit} onPress={() => setMenu(menu === 'speed' ? null : 'speed')} accessibilityRole="button" accessibilityLabel={$t("app.components.MediaPlayer.speed", "Speed")}><Text style={st.btn}>{s.speed}×</Text></Pressable> : null}
      {renditions.length ? <Pressable style={st.hit} onPress={() => setMenu(menu === 'quality' ? null : 'quality')} accessibilityRole="button" accessibilityLabel={$t("app.components.MediaPlayer.quality", "Quality")}><Text style={st.btn}>{quality === 'auto' ? $t("app.components.MediaPlayer.auto", "Auto") : quality}</Text></Pressable> : null}
      {captions.length && sw.captions ? <Pressable style={st.hit} onPress={() => send({ t: 'captions' })} accessibilityRole="button" accessibilityState={{ selected: s.captions }}><Text style={[st.btn, !s.captions && st.off]}>{$t("app.components.MediaPlayer.cc", "CC")}</Text></Pressable> : null}
      <Pressable style={st.hit} onPress={() => send({ t: 'fullscreen' })} accessibilityRole="button" accessibilityLabel={s.fullscreen ? $t("app.components.MediaPlayer.exit_full", "Exit full screen") : $t("app.components.MediaPlayer.full", "Full screen")}><Text style={[st.btn, { fontSize: vfs(22), lineHeight: 26 }]}>{s.fullscreen ? '⤡' : '⤢'}</Text></Pressable>
      {onClose ? <Pressable style={st.hit} onPress={() => { send({ t: 'close' }); onClose(); }} accessibilityRole="button" accessibilityLabel={$t("app.components.MediaPlayer.close", "Close")}><Icon name="close" size={22} color="#fff" /></Pressable> : null}
    </View>
    {menu ? <View style={[st.menu, s.fullscreen && { bottom: 56 + ins.bottom, right: S.sm + ins.right }]}>{(menu === 'speed' ? SPEEDS.map(x => [String(x), `${x}×`] as const) : (['auto', ...renditions] as string[]).map(q => [q, q === 'auto' ? $t("app.components.MediaPlayer.auto", "Auto") : q] as const)).map(([k, label]) =>
      <Pressable hitSlop={{ top: 4, bottom: 4, left: 12, right: 12 }} key={k} onPress={() => { if (menu === 'speed') send({ t: 'speed', to: Number(k) }); else setQuality(k); setMenu(null); }} accessibilityRole="button"><Text style={st.btn}>{label}</Text></Pressable>)}</View> : null}
  </View>;
  return s.fullscreen ? <MoModal visible animationType="fade" supportedOrientations={['portrait', 'landscape']} onRequestClose={() => send({ t: 'fullscreen', on: false })}>{body}</MoModal> : body;
}

const st = liveSheet(() => StyleSheet.create({
  box: { width: '100%', aspectRatio: 9 / 16, maxHeight: 640, backgroundColor: '#000', borderRadius: 12, overflow: 'hidden' },
  full: { flex: 1, aspectRatio: undefined, maxHeight: undefined, borderRadius: 0 },
  bar: { position: 'absolute', left: 0, right: 0, bottom: 0, flexDirection: 'row', alignItems: 'center', paddingHorizontal: S.xs, paddingBottom: S.xs, minHeight: 52 }, hit: { minWidth: 40, minHeight: 44, flexShrink: 1, alignItems: 'center', justifyContent: 'center' }, shade: { position: 'absolute', left: 0, right: 0, bottom: 0, height: 100, backgroundColor: 'rgba(0,0,0,0.6)' },
  menu: { position: 'absolute', right: S.sm, bottom: 56, padding: S.sm, gap: S.sm, borderRadius: 10, backgroundColor: 'rgba(0,0,0,0.8)' },
  note: { position: 'absolute', top: '45%', alignSelf: 'center', alignItems: 'center', gap: S.sm },
  txt: { ...T.small, color: '#fff' }, btn: { ...T.small, color: '#fff', fontWeight: '700', minWidth: 32, textAlign: 'center' }, off: { color: C.inkSoft },
}));
