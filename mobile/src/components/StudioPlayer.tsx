// Creator Studio 1.0: the film as it stands now, played clip by clip from the files themselves (nothing is made for this). Cuts, speed, turns, zoom,
// words and texts show at their times; joins, colour, cleaned sound and music are heard and seen in the quick look the server makes ("See it whole").
import React, { useEffect, useRef, useState } from 'react';
import { Image, Text, View } from 'react-native';
import { useVideoPlayer, VideoView } from 'expo-video';
import { clipSource } from '../lib/showUrl';
import { mediaUri } from './AudioPlayer';
import { at, items, len, starts, total, type Clip, type Project } from '../lib/studioEdit';

const FILE_PIC = /\.(png|jpe?g|webp|heic)$/i;      // extra pictures show here at once; extra videos show in the quick look the server makes
const AR = { '9:16': 9 / 16, '16:9': 16 / 9, '1:1': 1, '4:5': 4 / 5 } as const;
function Film({ c, src, all, playing, onSrc }: { all: boolean; c: Clip; src: number; playing: boolean; onSrc: (s: number) => void }) {
  const player = useVideoPlayer(clipSource(mediaUri(c.url)), p => { p.timeUpdateEventInterval = 0.1; p.currentTime = src; });
  const L = useRef({ onSrc, playing }); L.current = { onSrc, playing };
  const back = c.reverse || c.kind === 'still';      // a player can't run backwards: the picture is set step by step, without sound
  useEffect(() => { try { player.playbackRate = c.speed; player.volume = Math.min(1, c.sound); player.muted = c.sound === 0 || back; } catch {} }, [player, c.speed, c.sound, back]);
  useEffect(() => { try { if (playing && !back) player.play(); else player.pause(); } catch {} }, [player, playing, back]);
  useEffect(() => { try { if (!playing || back || Math.abs((player.currentTime ?? 0) - src) > 0.6) player.currentTime = src; } catch {} }, [player, src, playing, back]);
  useEffect(() => { let s: any; try { s = player.addListener('timeUpdate', (e: any) => { if (L.current.playing && !back) L.current.onSrc(e.currentTime); }); } catch {} return () => { try { s?.remove(); } catch {} }; }, [player, back]);
  return <VideoView player={player} style={{ width: '100%', height: '100%' }} contentFit={all ? 'contain' : 'cover'} nativeControls={false} />;
}
export function StudioPlayer({ p, t, playing, height, onTime, onEnd, words = true }: { p: Project; t: number; playing: boolean; height: number; onTime: (t: number) => void; onEnd: () => void; words?: boolean }) {
  const a = at(p.clips, t), c = p.clips[a.i]; const s = starts(p.clips), all = total(p.clips); const w = height * AR[p.shape]; const own = !!c && (c.kind !== 'video' || c.reverse);
  const L = useRef({ t, onTime, onEnd, all }); L.current = { t, onTime, onEnd, all }; const [bad, setBad] = useState<string | null>(null);
  const to = (x: number) => { if (x >= L.current.all - 0.04) { L.current.onTime(L.current.all); L.current.onEnd(); } else L.current.onTime(x); };
  useEffect(() => { if (!playing || !own) return; const z = setInterval(() => to(L.current.t + 0.1), 100); return () => clearInterval(z); }, [playing, own]);      // photos, held pictures and clips played backwards have no player that tells the time
  if (!c) return <View style={{ height, width: w, alignSelf: 'center', borderRadius: 16, backgroundColor: '#0B1020' }} />;
  const part = Math.max(0, Math.min(1, (t - s[a.i]) / len(c))), z = c.zoomTo === null ? c.zoom : c.zoom + (c.zoomTo - c.zoom) * part;
  const move: any = { width: '100%', height: '100%', transform: [{ translateX: (0.5 - c.x) * (z - 1) * w }, { translateY: (0.5 - c.y) * (z - 1) * height }, { scale: z }, { rotate: `${c.turn}deg` }, { scaleX: c.flip ? -1 : 1 }] };
  const cap = words ? items(p, 'captions').find(i => t >= i.at && t < i.until) : undefined, k = p.captions, size = { small: 0.045, medium: 0.06, big: 0.08 }[k.size] * Math.min(w, height * 0.75);
  const said = cap && Array.isArray(cap.words) && k.mark ? cap.words.reduce((n: number, x: any, i: number) => (t >= x.at ? i : n), -1) : -1;
  return <View style={{ height, width: w, maxWidth: '100%', alignSelf: 'center', borderRadius: 16, overflow: 'hidden', backgroundColor: '#0B1020' }} accessible accessibilityLabel={c.name}>
    <View style={move}>{c.kind === 'photo' ? <Image source={{ uri: mediaUri(c.url) }} onError={() => setBad(c.url)} resizeMode={p.fit === 'fill' ? 'cover' : 'contain'} style={{ width: '100%', height: '100%' }} />
      : <Film key={c.id} all={p.fit !== 'fill'} c={c} src={a.src} playing={playing} onSrc={x => { const n = s[a.i] + (x - c.start) / c.speed; if (x >= c.end - 0.03) to(s[a.i] + len(c) + 0.001); else if (n > L.current.t - 0.5) L.current.onTime(Math.max(0, n)); }} />}</View>
    {bad === c.url ? <Text style={{ position: 'absolute', top: 12, left: 12, right: 12, color: '#fff' }}>{c.name}</Text> : null}
    {words ? items(p, 'broll').filter(i => (i.w ?? 1) < 1 && FILE_PIC.test(String(i.src)) && t >= i.at && t < i.until).map(i => { const z = w * i.w, g = (t - i.at) / Math.max(0.1, i.until - i.at), x = (i.x ?? 0.5) + (typeof i.xTo === 'number' ? (i.xTo - (i.x ?? 0.5)) * g : 0); const tall = i.mask ? z : undefined;
      return <Image key={i.id} source={{ uri: mediaUri(i.src) }} resizeMode={i.mask ? 'cover' : 'contain'} style={{ position: 'absolute', width: z, height: tall ?? z, left: (w - z) * x, top: (height - z) * (i.y ?? 0.5), opacity: i.see ?? 1, borderRadius: i.mask === 'circle' ? z / 2 : i.mask === 'round' ? z / 8 : 0 }} />; }) : null}
    {words ? items(p, 'overlay').filter(i => i.layer?.kind === 'text' && t >= i.at && t < i.until).map(i => <Text key={i.id} pointerEvents="none" style={{ position: 'absolute', left: 8, right: 8, top: (i.layer.y ?? 0.5) * height - 18, textAlign: 'center', color: i.layer.color ?? '#fff', fontWeight: '800', fontSize: Math.max(12, w * 0.09 * (i.layer.scale ?? 1)), textShadowColor: '#000', textShadowRadius: 6 }}>{i.layer.value}</Text>) : null}
    {words ? items(p, 'overlay').filter(i => i.layer?.kind === 'image' && typeof i.layer.src === 'string' && t >= i.at && t < i.until).map(i => { const z = w * 0.3 * (i.layer.scale ?? 1); return <Image key={i.id} source={{ uri: mediaUri(i.layer.src) }} resizeMode="contain" style={{ position: 'absolute', width: z, height: z, left: (i.layer.x ?? 0.5) * w - z / 2, top: (i.layer.y ?? 0.5) * height - z / 2 }} />; }) : null}
    {cap ? <View pointerEvents="none" style={{ position: 'absolute', left: 8, right: 8, alignItems: 'center', ...(k.place === 'top' ? { top: height * 0.08 } : k.place === 'middle' ? { top: height * 0.45 } : { bottom: height * 0.08 }) }}>
      <View style={{ maxWidth: '96%', borderRadius: 8, paddingHorizontal: 8, paddingVertical: 4, backgroundColor: k.box ? 'rgba(0,0,0,0.65)' : 'transparent' }}>
        <Text style={{ color: k.colour, fontWeight: '800', fontSize: Math.max(11, size), textAlign: 'center', textShadowColor: '#000', textShadowRadius: k.box ? 0 : 5 }}>{String(cap.text).split(/\s+/).map((x, i) => <Text key={i} style={i === said ? { color: k.mark! } : undefined}>{i ? ' ' : ''}{x}</Text>)}</Text>
        {cap.alt ? <Text style={{ color: k.colour, fontWeight: '600', fontSize: Math.max(10, size * 0.8), textAlign: 'center' }}>{cap.alt}</Text> : null}</View></View> : null}
  </View>;
}
