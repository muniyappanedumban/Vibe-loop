// In-app video player (owner order, 7 Dec): plays inside LoopVib in a full-screen sheet instead of
// handing the file to an outside app. Native controls (play, seek, fullscreen, volume), playback speed,
// loading, error and retry. Only one instance is open at a time because the caller mounts it on demand.
import { useOneSound } from '../lib/oneSound';
import { startsMuted } from '../lib/sound';
import { vsp } from '../theme/tokens';
import React, { useEffect, useState } from 'react';
import { liveSheet } from '../theme/liveSheet';
import { Pressable, StyleSheet, Text, View, ActivityIndicator } from 'react-native';
import { MoModal } from '../lib/motion';   // the motion system's modal: Reduce Motion is respected (owner, 8 Dec)
import { VideoView, useVideoPlayer } from 'expo-video';
import { R, S, T } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { clipSource } from '../lib/showUrl';
import { inkOn } from '../lib/contrast';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { OpenInPlayer } from './OpenInPlayer';
import { VideoControls } from './VideoControls';
import { usePlayerSwitches } from '../lib/playerSwitches';

const SPEEDS = [0.5, 1, 1.5, 2];

export default function InAppVideo({ uri, title, onClose }: { uri: string; title?: string; onClose: () => void }) {
  const ins = useSafeAreaInsets();
  const [attempt, setAttempt] = useState(0);
  const [failed, setFailed] = useState(false);
  const [loading, setLoading] = useState(true);
  const [speed, setSpeed] = useState(1);
  const sw = usePlayerSwitches();      // R184 item 3: presentation switches (app-enforced)
  const player = useVideoPlayer(clipSource(uri), p => { p.loop = false; p.playbackRate = 1; p.muted = startsMuted(sw.soundOnDefault); }); useOneSound(player);   // one sound app-wide, stops behind other screens
  useEffect(() => {
    setFailed(false); setLoading(true);
    let sub: any;
    try {
      sub = player.addListener('statusChange', (e: any) => {
        if (e?.status === 'error') { setFailed(true); setLoading(false); }
        else if (e?.status === 'readyToPlay') setLoading(false);
      });
    } catch { setFailed(true); setLoading(false); }
    return () => { try { sub?.remove?.(); } catch {} };
  }, [player, attempt]);
  const pick = (v: number) => { setSpeed(v); try { player.playbackRate = v; } catch {} };
  const retry = () => { setAttempt(a => a + 1); try { player.replace(clipSource(uri)); } catch {} };

  return (
    <MoModal visible animationType="fade" presentationStyle="fullScreen" onRequestClose={onClose} supportedOrientations={['portrait', 'landscape']}>
      <View style={st.wrap}>
        <View style={[st.top, { paddingTop: ins.top + S.sm, paddingLeft: ins.left + S.lg, paddingRight: ins.right + S.lg }]/* Close stays clear of the clock and the notch */}>
          <Pressable hitSlop={{ top: 5, bottom: 5, left: 4, right: 4 }} onPress={onClose} accessibilityRole="button" accessibilityLabel={$t('app.components.InAppVideo.close', 'Close video')} style={st.btn}>
            <Text style={st.btnT}>{$t('app.components.InAppVideo.close_short', 'Close')}</Text>
          </Pressable>
          {title ? <Text numberOfLines={1} style={st.title}>{title}</Text> : <View style={{ flex: 1 }} />}
          <OpenInPlayer uri={uri} title={title} before={onClose} at={() => player.currentTime} />
        </View>
        {failed ? (
          <View style={st.center}>
            <Text style={st.msg} accessibilityRole="alert">{$t('app.components.InAppVideo.failed', 'This video could not play. Check your connection and try again.')}</Text>
            <Pressable hitSlop={{ top: 5, bottom: 5, left: 12, right: 12 }} onPress={retry} accessibilityRole="button" style={st.btn}><Text style={st.btnT}>{$t('app.components.InAppVideo.retry', 'Try again')}</Text></Pressable>
          </View>
        ) : (
          <View style={{ flex: 1 }}>
            <VideoView key={attempt} player={player} style={StyleSheet.absoluteFill} contentFit="contain" nativeControls={false} />
            <VideoControls player={player} bottom={sw.speedChip ? 12 : ins.bottom + 12} speeds={false} />{/* the app's own buttons; the speeds are in the row below */}
            {loading ? <View style={st.loading} pointerEvents="none"><ActivityIndicator color="#FFFFFF" /><Text style={st.msg}>{$t('app.components.InAppVideo.loading', 'Loading')}</Text></View> : null}
          </View>
        )}
        {sw.speedChip ? <View style={[st.speeds, { paddingBottom: ins.bottom + S.lg }]} accessibilityRole="radiogroup">
          {SPEEDS.map(v => (
            <Pressable hitSlop={{ top: 7, bottom: 7, left: 4, right: 4 }} key={v} onPress={() => pick(v)} accessibilityRole="radio" accessibilityState={{ selected: speed === v }} accessibilityLabel={`${v}x`} style={[st.chip, speed === v && st.chipOn]}>
              <Text style={[st.chipT, speed === v && st.chipTOn]}>{v}x</Text>
            </Pressable>
          ))}
        </View> : null}
      </View>
    </MoModal>
  );
}

const st = liveSheet(() => StyleSheet.create({
  wrap: { flex: 1, backgroundColor: '#000' },
  top: { flexDirection: 'row', alignItems: 'center', gap: S.md, paddingHorizontal: S.lg, paddingTop: S.xl, paddingBottom: S.sm },
  title: { flex: 1, ...T.small, color: '#FFFFFF' } as any,
  btn: { paddingVertical: S.sm, paddingHorizontal: S.md, borderRadius: R.pill, backgroundColor: 'rgba(255,255,255,0.14)' },
  btnT: { color: '#FFFFFF', fontWeight: '700' },
  center: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: S.lg, padding: S.xl },
  loading: { position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, alignItems: 'center', justifyContent: 'center', gap: S.sm },
  msg: { color: '#FFFFFF', textAlign: 'center' },
  speeds: { flexDirection: 'row', justifyContent: 'center', gap: S.sm, padding: S.lg },
  chip: { paddingVertical: vsp(6), paddingHorizontal: vsp(12), borderRadius: R.pill, borderWidth: 1, borderColor: 'rgba(255,255,255,0.4)' },
  chipOn: { backgroundColor: '#FFFFFF', borderColor: '#FFFFFF' },
  chipT: { color: '#FFFFFF', fontWeight: '700' },
  chipTOn: { color: inkOn('#FFFFFF') },
}));
