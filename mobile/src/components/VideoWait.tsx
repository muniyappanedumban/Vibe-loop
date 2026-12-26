// The cover over a video that is not moving yet (lib/videoWait has the rules). It listens to the player; it never starts or stops it, except on Try again.
import React, { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Image, Pressable, StyleSheet, Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { ERROR_AFTER, fresh, look, SPIN_AFTER, step, type WaitEvent } from '../lib/videoWait';
import { liveSheet } from '../theme/liveSheet';
import { S, vfs } from '../theme/tokens';

export function useVideoWait(player: any, uri: string, on: boolean, wanted: boolean) {
  const w = useRef(fresh(Date.now())); const [seen, setSeen] = useState<'none' | 'spin' | 'error'>('none'); const want = useRef(wanted); want.current = wanted; const t = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [shown, setShown] = useState(false);   // a frame of the video itself is on the screen: the cover picture has done its work
  const tell = (e?: WaitEvent) => { if (e === 'frame') setShown(true); if (!on) return; const now = Date.now(); if (e) w.current = step(w.current, e, now); setSeen(look(w.current, now, want.current)); if (t.current) clearTimeout(t.current);
    const left = w.current.failed ? ERROR_AFTER : w.current.loading && want.current ? SPIN_AFTER : 0; const rest = left - (now - w.current.since); if (left && rest > 0) t.current = setTimeout(() => tell(), rest + 10); };
  const say = useRef(tell); say.current = tell;
  useEffect(() => {
    if (!on) { setSeen('none'); return; } w.current = fresh(Date.now()); const subs: any[] = [];
    try {
      subs.push(player.addListener('statusChange', (ev: any) => { const st = ev?.status ?? ev; say.current(st === 'error' ? 'error' : st === 'loading' ? 'loading' : st === 'readyToPlay' ? 'ready' : undefined); }));
      subs.push(player.addListener('playingChange', (ev: any) => { if (ev?.isPlaying ?? ev) say.current('moving'); }));
      if (player.status === 'error') say.current('error'); else say.current();
    } catch { /* released */ }
    return () => { subs.forEach(x => { try { x.remove(); } catch { /* released */ } }); if (t.current) clearTimeout(t.current); };
  }, [player, uri, on]);
  useEffect(() => { setShown(false); }, [player, uri]);
  useEffect(() => { if (wanted && w.current.loading) w.current = { ...w.current, since: Date.now() }; say.current(); }, [wanted]);
  return { seen, tell, shown };
}
/** The video's own cover picture, until its first frame is there: a person sees the video at once, not a black page. `whole`: a wide one fits whole, as the video itself does in a feed card. */
export function ClipCover({ uri, fit = 'cover', whole = false }: { uri: string; fit?: 'cover' | 'contain'; whole?: boolean }) {
  const [wide, setWide] = useState(false); const [bad, setBad] = useState(false); useEffect(() => { setWide(false); setBad(false); }, [uri]);
  const size = (e: any) => { const n = e?.nativeEvent, z = n?.source ?? n?.target; const width = z?.width || z?.naturalWidth, height = z?.height || z?.naturalHeight; if (width && height) setWide(width > height * 1.05); };      // a browser tells the picture itself
  return bad ? null : <View pointerEvents="none" accessibilityElementsHidden importantForAccessibility="no-hide-descendants" style={StyleSheet.absoluteFill}>
    <Image source={{ uri }} fadeDuration={0} resizeMode={whole && wide ? 'contain' : fit} onLoad={size} onError={() => setBad(true)} style={s.fill} /></View>;
}
export function VideoWait({ seen, onAgain, up = 0 }: { seen: 'none' | 'spin' | 'error'; onAgain: () => void; up?: number }) {
  if (seen === 'none') return null;
  if (seen === 'spin') return <View pointerEvents="none" accessible accessibilityRole="progressbar" accessibilityLabel={$t('app.components.VideoWait.loading', 'The video is loading')} style={s.mid}><View style={s.disc}><ActivityIndicator size="large" color="#fff" /></View></View>;
  return <View pointerEvents="box-none" style={[s.mid, { gap: S.md, padding: S.lg, backgroundColor: 'rgba(0,0,0,0.6)' }, up ? { paddingBottom: up } : null]}><Text accessibilityRole="alert" style={s.words}>{$t('app.components.VideoWait.failed', 'This video did not load. Check your connection.')}</Text>
    <Pressable onPress={onAgain} accessibilityRole="button" style={s.again}><Text style={s.words}>{$t('app.components.UI.try_again', 'Try again')}</Text></Pressable></View>;
}
const s = liveSheet(() => StyleSheet.create({ fill: { width: '100%', height: '100%' }, disc: { width: 64, height: 64, borderRadius: 32, alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(0,0,0,0.35)' }, mid: { position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, alignItems: 'center', justifyContent: 'center' }, words: { color: '#fff', fontWeight: '700', fontSize: vfs(14), textAlign: 'center' },
  again: { minHeight: 44, paddingHorizontal: S.lg, borderRadius: 22, justifyContent: 'center', backgroundColor: 'rgba(0,0,0,0.6)', borderWidth: 1, borderColor: 'rgba(255,255,255,0.5)' } }));
