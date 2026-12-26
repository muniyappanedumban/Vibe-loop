// R72 slice 3 (vibeloop7): Flicks player parts, each behind its own admin switch (features.<name> === true, OFF by default).
// flicksSeekTap: double-tap the left or right third to go back / forward 5 s (a single tap there still reacts, as before).
// flicksSpeedChip: 1x / 1.5x / 2x / 0.5x for this viewer only (multiplies the author's own speed). flicksBuffering: a soft ring
// while the video waits for data. flicksWatchAgain: the Flick stops at its end with "Watch again" instead of looping.
import { vfs, vsp } from '../theme/tokens';
import { t as $t, useSwitch } from '../lib/config';
import { liveSheet } from '../theme/liveSheet';
import React, { useEffect, useRef, useState } from 'react';
import { View, Text, Pressable, StyleSheet, ActivityIndicator } from 'react-native';
import { Mo } from '../lib/motionKit';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { ScrollView } from 'react-native';
import { MoModal } from '../lib/motion';
import { call, online } from '../lib/api';
import { C, S, T } from '../theme/tokens';
import { Icon } from './Icon';
import { LoadState } from './UI';
import { useFlickRate } from './FlickMore';

import { nextChipRate, playRate, rateLabel } from '../lib/flickRate';
const STEP = 5;

export function FlickParts({ player, uri, baseSpeed, trimmed, onTap, plain, chipStyle, clean }: { chipStyle?: any; player: any; uri: string; baseSpeed: number; trimmed: boolean; onTap: () => void; /** simple mode: a double tap likes, so it can't also jump 5 s */ plain?: boolean; clean?: boolean }) {
  const seekOn = useSwitch('flicksSeekTap') && !plain, speedOn = useSwitch('flicksSpeedChip'), bufOn = useSwitch('flicksBuffering'), againOn = useSwitch('flicksWatchAgain') && !trimmed;
  const [picked, setPicked] = useState<number | null>(null); const [loading, setLoading] = useState(false); const [ended, setEnded] = useState(false);   // the viewer's pick for this Flick (null = the post's own speed)
  const [seek, setSeek] = useState<{ side: 'back' | 'fwd'; n: number }>({ side: 'fwd', n: 0 });
  const taps = useRef<{ at: number; side: string; h: any }>({ at: 0, side: '', h: null });
  useEffect(() => { setPicked(null); useFlickRate.getState().set(null); setEnded(false); setLoading(false); }, [uri]);   // a speed picked in the sheet is for this Flick only (the owner saw 0.5x stick on every video)
  const sheetOn = useSwitch('flicksMoreSheet'); const sheetPick = useFlickRate(x => x.rate);   // R171: the speed picked in the "..." sheet (null = none)
  // what plays: the sheet's pick if there is one, else the chip's, else the post's own speed (one rule, lib/flickRate.ts)
  const effective = playRate(sheetOn && sheetPick != null ? sheetPick : speedOn ? picked : null, baseSpeed);
  useEffect(() => { if (!speedOn && !sheetOn) return; try { player.playbackRate = effective; } catch {} }, [player, effective, speedOn, sheetOn]);
  useEffect(() => { if (!bufOn) return; let sub: any; try { sub = player.addListener('statusChange', (ev: any) => setLoading((ev?.status ?? ev) === 'loading')); } catch {} return () => { try { sub?.remove(); } catch {} }; }, [player, bufOn]);
  useEffect(() => { if (!againOn) return; let sub: any; try { sub = player.addListener('playToEnd', () => setEnded(true)); } catch {} return () => { try { sub?.remove(); } catch {} }; }, [player, againOn]);   // VideoClip stops looping while this switch is on
  useEffect(() => () => clearTimeout(taps.current.h), []);
  const tap = (side: 'back' | 'fwd') => {
    const now = Date.now(), t = taps.current;
    if (t.side === side && now - t.at < 280) { clearTimeout(t.h); t.at = 0;
      try { const dur = player.duration || 0; const to = Math.max(0, Math.min(dur ? dur - 0.2 : Infinity, (player.currentTime ?? 0) + (side === 'fwd' ? STEP : -STEP))); player.currentTime = to; } catch {}
      setSeek(x => ({ side, n: x.n + 1 })); return; }
    t.at = now; t.side = side; clearTimeout(t.h); t.h = setTimeout(onTap, 280);
  };
  const again = () => { setEnded(false); try { player.currentTime = 0; player.play(); } catch {} };
  return (
    <>
      {seekOn ? <>
        <Pressable onPress={() => tap('back')} style={[s.zone, { left: 0 }]} accessibilityRole="button" accessibilityLabel={$t("app.components.FlickParts.back_5", "Double-tap to go back 5 seconds")} />
        <Pressable onPress={() => tap('fwd')} style={[s.zone, { right: 0 }]} accessibilityRole="button" accessibilityLabel={$t("app.components.FlickParts.fwd_5", "Double-tap to go forward 5 seconds")} />
        {seek.n ? <View pointerEvents="none" style={[s.seekLbl, seek.side === 'fwd' ? { right: 30 } : { left: 30 }]}><Mo motionKey="glow.r72_flicks_video_double_tap_seek_ripple" now trigger={seek.n} key={seek.n}><Text style={s.seekT}>{seek.side === 'fwd' ? '+5s' : '-5s'}</Text></Mo></View> : null}
      </> : null}
      {speedOn && !clean && !(plain && sheetOn) ? <Pressable onPress={() => setPicked(nextChipRate(effective))} hitSlop={10} accessibilityRole="button" accessibilityLabel={$t("app.components.FlickParts.speed", "Playback speed {n}x. Tap to change").replace('{n}', rateLabel(effective))} style={[s.chip, chipStyle]}>
        <Mo motionKey="glow.r72_flicks_video_speed_chip_cycle" trigger={effective}><Text style={s.chipT}>{rateLabel(effective)}</Text></Mo></Pressable> : null}
      {bufOn && loading ? <View pointerEvents="none" style={s.center}><Mo motionKey="glow.r72_flicks_video_buffering_ring_soft"><ActivityIndicator size="large" color="rgba(255,255,255,0.85)" accessibilityLabel={$t("app.components.FlickParts.loading", "Loading video")} /></Mo></View> : null}
      {againOn && ended ? <View style={s.center}><Mo motionKey="glow.r72_flicks_video_watch_again_loop_arrow"><Pressable hitSlop={{ top: 3, bottom: 3, left: 12, right: 12 }} onPress={again} accessibilityRole="button" style={s.again}><Text style={s.chipT}>{$t("app.components.FlickParts.watch_again", "Watch again")}</Text></Pressable></Mo></View> : null}
    </>
  );
}

const s = liveSheet(() => StyleSheet.create({
  zone: { position: 'absolute', top: 120, bottom: 220, width: '30%' },
  seekLbl: { position: 'absolute', top: '45%' },
  seekT: { color: '#fff', fontWeight: '800', fontSize: vfs(18), backgroundColor: 'rgba(0,0,0,0.45)', borderRadius: 16, overflow: 'hidden', paddingHorizontal: vsp(12), paddingVertical: vsp(6) },
  chip: { position: 'absolute', right: 14, top: 154, minWidth: 36, height: 30, borderRadius: 15, backgroundColor: 'rgba(0,0,0,0.45)', alignItems: 'center', justifyContent: 'center', paddingHorizontal: vsp(8) },
  chipT: { color: '#fff', fontWeight: '700', fontSize: vfs(13) },
  center: { position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, alignItems: 'center', justifyContent: 'center' },
  disc: { width: 22, height: 22, borderRadius: 11, backgroundColor: '#222', borderWidth: 2, borderColor: 'rgba(255,255,255,0.7)', alignItems: 'center', justifyContent: 'center' },
  again: { backgroundColor: 'rgba(0,0,0,0.6)', borderRadius: 22, paddingHorizontal: vsp(18), paddingVertical: vsp(10) },
}));

import { ownKey } from '../lib/ownPhoneKeys';
const HINT = () => ownKey('vl.flicks.swipeHintSeen');
/** flicksSwipeHint: the first time someone opens Flicks, "Swipe up for more" until they swipe once. Kept on this phone. */
export function useSwipeHint(swiped: boolean) {
  const on = useSwitch('flicksSwipeHint'); const [show, setShow] = useState(false);
  useEffect(() => { if (on) AsyncStorage.getItem(HINT()).then(v => setShow(!v)).catch(() => {}); }, [on]);
  useEffect(() => { if (on && swiped && show) { setShow(false); AsyncStorage.setItem(HINT(), '1').catch(() => {}); } }, [swiped, on, show]);
  return on && show;
}
export function SwipeHint() {
  return <View pointerEvents="none" style={s.center}><Mo motionKey="glow.r72_flicks_video_swipe_up_hint"><View style={s.again}><Text style={s.chipT}>{$t("app.components.FlickParts.swipe_up", "Swipe up for more Flicks")}</Text></View></Mo></View>;
}

/** flicksSoundPage: the sound line becomes a disc; a tap opens the sound and the other Drops that use it (GET /posts/{id}/sound). */
export function FlickSound({ postId, has, navigation, children }: { postId: string; has: boolean; navigation: any; children: React.ReactNode }) {
  const on = useSwitch('flicksSoundPage') && has; const [open, setOpen] = useState(false); const [taps, setTaps] = useState(0);
  const [d, setD] = useState<{ sound: any; posts: any[] } | null>(null); const [err, setErr] = useState<string | null>(null);
  if (!on) return <>{children}</>;
  const go = () => { setTaps(n => n + 1); setOpen(true); setErr(null); if (!online()) return setErr('You are offline');
    call<any>('GET', `/posts/${postId}/sound`).then(setD).catch((e: any) => setErr(e?.message ?? 'Could not load this sound')); };
  return <>
    <Pressable onPress={go} accessibilityRole="button" accessibilityLabel={$t("app.components.FlickParts.open_sound", "Open this sound")} style={{ flexShrink: 1, flexDirection: 'row', alignItems: 'center', gap: 6 }}>
      <Mo motionKey="glow.r72_flicks_video_sound_page_spin" trigger={taps}><View style={s.disc}><Icon name="music" size={12} color="#fff" /></View></Mo>{children}</Pressable>
    {open ? <MoModal visible transparent animationType="slide" onRequestClose={() => setOpen(false)}>
      <Pressable style={{ flex: 1, backgroundColor: 'rgba(0,0,0,0.5)' }} onPress={() => setOpen(false)} accessibilityRole="button" accessibilityLabel={$t("app.components.FlickParts.close", "Close")} />
      <View style={{ maxHeight: '60%', backgroundColor: C.bg, borderTopLeftRadius: 20, borderTopRightRadius: 20, padding: S.md }}>
        {err ? <LoadState err={err} onRetry={go} /> : !d ? <ActivityIndicator color={C.violet} /> : <>
          <Text style={T.h3}>{d.sound.title}</Text><Text style={T.small}>{d.sound.artist}{d.sound.uses ? ` · ${d.sound.uses} ${$t("app.components.FlickParts.uses", "uses")}` : ''}</Text>
          <ScrollView style={{ marginTop: S.sm }}>{d.posts.map((x: any) => <Pressable hitSlop={{ top: 4, bottom: 4, left: 12, right: 12 }} key={x.id} onPress={() => { setOpen(false); navigation.navigate('Comments', { id: x.id }); }} accessibilityRole="button" style={{ paddingVertical: vsp(8), borderBottomWidth: 1, borderColor: C.line }}><Text style={T.body} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{x.text || $t("app.components.FlickParts.untitled", "A Drop")}</Text></Pressable>)}</ScrollView>
        </>}
      </View>
    </MoModal> : null}
  </>;
}
