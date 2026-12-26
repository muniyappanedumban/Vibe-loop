// Creator Studio 1.0: the film as it stands now, played clip by clip from the files themselves (nothing is made for this). Cuts, speed, turns, zoom,
// words and texts show at their times; joins, colour, cleaned sound and music are heard and seen in the quick look the server makes ("See it whole").
import { useOneSound, useScreenFocused } from '../lib/oneSound';
import { vsp } from '../theme/tokens';
import React, { useEffect, useRef, useState } from 'react';
import { Image, Pressable, Text, View } from 'react-native';
import { useVideoPlayer, VideoView } from 'expo-video';
import { clipSource } from '../lib/showUrl';
import { mediaUri } from './AudioPlayer';
import { t as $t } from '../lib/config';
import { PeopleOver, FallOver } from './StudioPerson';
import { arriving, at, items, len, starts, total, type Clip, type Item, type Project } from '../lib/studioEdit';

const FILE_PIC = /\.(png|jpe?g|webp|heic)$/i;      // extra pictures show here at once; extra videos show in the quick look the server makes
const AR = { '9:16': 9 / 16, '16:9': 16 / 9, '1:1': 1, '4:5': 4 / 5 } as const;
/** Behind another screen the player is released, not kept (owner 20 Dec: memory on the realme). */
function Film(p: Parameters<typeof FilmOn>[0]) { return useScreenFocused() ? <FilmOn {...p} /> : <View style={{ width: '100%', height: '100%', backgroundColor: '#000' }} />; }
function FilmOn({ c, src, all, playing, onSrc, quiet = false }: { quiet?: boolean; all: boolean; c: Clip; src: number; playing: boolean; onSrc: (s: number) => void }) {
  const player = useVideoPlayer(clipSource(mediaUri(c.url)), p => { p.timeUpdateEventInterval = 0.1; p.currentTime = src; }); useOneSound(player);   // one sound app-wide, stops behind other screens
  const L = useRef({ onSrc, playing }); L.current = { onSrc, playing };
  const back = c.reverse || c.kind === 'still';      // a player can't run backwards: the picture is set step by step, without sound
  useEffect(() => { try { player.playbackRate = c.speed; player.volume = Math.min(1, c.sound); player.muted = c.sound === 0 || back || quiet; } catch {} }, [player, c.speed, c.sound, back, quiet]);
  useEffect(() => { try { if (playing && !back) player.play(); else player.pause(); } catch {} }, [player, playing, back]);
  useEffect(() => { try { if (!playing || back || Math.abs((player.currentTime ?? 0) - src) > 0.6) player.currentTime = src; } catch {} }, [player, src, playing, back]);
  useEffect(() => { let s: any; try { s = player.addListener('timeUpdate', (e: any) => { if (L.current.playing && !back) L.current.onSrc(e.currentTime); }); } catch {} return () => { try { s?.remove(); } catch {} }; }, [player, back]);
  return <VideoView player={player} style={{ width: '100%', height: '100%' }} contentFit={all ? 'contain' : 'cover'} nativeControls={false} />;
}
/** The same bar and arrow the film gets, drawn here at once. */
function BarOrArrow({ i, t, w, h, over }: { /** captions come at the bottom while it is there: it stands above them, as in the film */ over: boolean; i: Item; t: number; w: number; h: number }) {
  const l = i.layer, px = Math.max(8, Math.min(w, h) * 0.05 * (l.scale ?? 1)), dark = parseInt(l.color.slice(1, 3), 16) * 0.299 + parseInt(l.color.slice(3, 5), 16) * 0.587 + parseInt(l.color.slice(5, 7), 16) * 0.114 > 150, ink = dark ? '#0C1224' : '#FFFFFF', d = Math.max(0.2, i.until - i.at);
  if (l.kind === 'name') { const right = l.side === 'right', away = Math.min(1, Math.max(0, 1 - (t - i.at) / Math.min(0.45, d / 3)) ** 3 + Math.max(0, 1 - (i.until - t) / Math.min(0.3, d / 3)) ** 2);
    return <View pointerEvents="none" style={{ position: 'absolute', top: (over && (l.y ?? 0.5) > 0.6 ? 0.6 : l.y ?? 0.5) * h, ...(right ? { right: w * 0.05 } : { left: w * 0.05 }), transform: [{ translateX: (right ? 1 : -1) * away * w }, { translateY: -px * (l.line ? 1.4 : 0.9) }], maxWidth: w * 0.88, backgroundColor: l.color, borderRadius: px * 0.35, paddingVertical: px * 0.25, paddingHorizontal: px * 0.6 }}>
      <Text numberOfLines={1} style={{ color: ink, fontWeight: '800', fontSize: px }}>{l.value}</Text>{l.line ? <Text numberOfLines={1} style={{ color: ink, fontSize: px * 0.62 }}>{l.line}</Text> : null}</View>; }
  const x = (l.x ?? 0.5) * w, y = (l.y ?? 0.5) * h, side = l.from ?? 'bottom', across = side === 'left' || side === 'right', u = px * 0.55, tri: any = { width: 0, height: 0, borderWidth: u, borderColor: 'transparent', ...(side === 'bottom' ? { borderTopWidth: 0, borderBottomColor: l.color } : side === 'top' ? { borderBottomWidth: 0, borderTopColor: l.color } : side === 'left' ? { borderRightWidth: 0, borderLeftColor: l.color } : { borderLeftWidth: 0, borderRightColor: l.color }) };
  const place: any = side === 'bottom' ? { top: y, left: x - 200, width: 400 } : side === 'top' ? { bottom: h - y, left: x - 200, width: 400 } : side === 'left' ? { right: w - x, top: y - 50, height: 100 } : { left: x, top: y - 50, height: 100 };
  return <View pointerEvents="none" style={{ position: 'absolute', alignItems: 'center', ...place, flexDirection: side === 'bottom' ? 'column' : side === 'top' ? 'column-reverse' : side === 'left' ? 'row-reverse' : 'row' }}><View style={tri} /><View style={{ backgroundColor: l.color, ...(across ? { width: px * 1.8, height: u * 0.5 } : { height: px * 1.8, width: u * 0.5 }) }} />
    {l.value ? <View style={{ backgroundColor: l.color, borderRadius: px * 0.35, paddingHorizontal: px * 0.45, paddingVertical: px * 0.2 }}><Text numberOfLines={1} style={{ color: ink, fontWeight: '700', fontSize: px * 0.8 }}>{l.value}</Text></View> : null}</View>;
}
export function StudioPlayer({ p, t, playing, height, onTime, onEnd, words = true, onTap, quiet = false }: { /** the sound button above the tracks: only this page, the film keeps its sound */ quiet?: boolean; /** the next tap says what to follow: the clip is shown as it was filmed */ onTap?: (v: { x: number; y: number; ar: number; all: boolean }) => void; p: Project; t: number; playing: boolean; height: number; onTime: (t: number) => void; onEnd: () => void; words?: boolean }) {
  const a = at(p.clips, t), c = p.clips[a.i]; const s = starts(p.clips), all = total(p.clips); const w = height * AR[p.shape]; const own = !!c && (c.kind !== 'video' || c.reverse);
  const L = useRef({ t, onTime, onEnd, all }); L.current = { t, onTime, onEnd, all }; const [bad, setBad] = useState<string | null>(null); const [wide, setWide] = useState(0);
  const to = (x: number) => { if (x >= L.current.all - 0.04) { L.current.onTime(L.current.all); L.current.onEnd(); } else L.current.onTime(x); };
  useEffect(() => { if (!playing || !own) return; const z = setInterval(() => to(L.current.t + 0.1), 100); return () => clearInterval(z); }, [playing, own]);      // photos, held pictures and clips played backwards have no player that tells the time
  if (!c) return <View style={{ height, width: w, alignSelf: 'center', borderRadius: 16, backgroundColor: '#0B1020' }} />;
  const part = Math.max(0, Math.min(1, (t - s[a.i]) / len(c))), z = onTap ? 1 : c.zoomTo === null ? c.zoom : c.zoom + (c.zoomTo - c.zoom) * part;
  const move: any = { width: '100%', height: '100%', transform: [{ translateX: (0.5 - c.x) * (z - 1) * w }, { translateY: (0.5 - c.y) * (z - 1) * height }, { scale: z }, { rotate: `${c.turn}deg` }, { scaleX: c.flip ? -1 : 1 }] };
  const cap = words ? items(p, 'captions').find(i => t >= i.at && t < i.until) : undefined, k = p.captions, size = { small: 0.045, medium: 0.06, big: 0.08 }[k.size] * Math.min(w, height * 0.75);
  const said = cap && Array.isArray(cap.words) && k.mark ? cap.words.reduce((n: number, x: any, i: number) => (t >= x.at ? i : n), -1) : -1;
  const come = cap ? arriving(k.move, cap, t) : null, px = Math.min(w, height) * 0.03;
  return <View onLayout={e => setWide(e.nativeEvent.layout.width)} style={{ height, width: w, maxWidth: '100%', alignSelf: 'center', borderRadius: 16, overflow: 'hidden', backgroundColor: '#0B1020' }} accessible accessibilityLabel={c.name}>
    <View style={move}>{c.kind === 'photo' ? <Image source={{ uri: mediaUri(c.url) }} onError={() => setBad(c.url)} resizeMode={p.fit === 'fill' ? 'cover' : 'contain'} style={{ width: '100%', height: '100%' }} />
      : <Film key={c.id} quiet={quiet} all={p.fit !== 'fill'} c={c} src={a.src} playing={playing} onSrc={x => { const n = s[a.i] + (x - c.start) / c.speed; if (x >= c.end - 0.03) to(s[a.i] + len(c) + 0.001); else if (n > L.current.t - 0.5) L.current.onTime(Math.max(0, n)); }} />}</View>
    {bad === c.url ? <Text style={{ position: 'absolute', top: 12, left: 12, right: 12, color: '#fff' }}>{c.name}</Text> : null}
    {words ? items(p, 'broll').filter(i => (i.w ?? 1) < 1 && FILE_PIC.test(String(i.src)) && t >= i.at && t < i.until).map(i => { const z = w * i.w, g = (t - i.at) / Math.max(0.1, i.until - i.at), x = (i.x ?? 0.5) + (typeof i.xTo === 'number' ? (i.xTo - (i.x ?? 0.5)) * g : 0); const tall = i.mask ? z : undefined;
      return <Image key={i.id} source={{ uri: mediaUri(i.src) }} resizeMode={i.mask ? 'cover' : 'contain'} style={{ position: 'absolute', width: z, height: tall ?? z, left: (w - z) * x, top: (height - z) * (i.y ?? 0.5), opacity: i.see ?? 1, borderRadius: i.mask === 'circle' ? z / 2 : i.mask === 'round' ? z / 8 : 0 }} />; }) : null}
    {words ? <><FallOver p={p} t={t} w={wide || w} h={height} /><PeopleOver p={p} t={t} w={wide || w} h={height} /></> : null}
    {words ? items(p, 'overlay').filter(i => i.layer?.kind === 'text' && t >= i.at && t < i.until).map(i => <Text key={i.id} pointerEvents="none" style={{ position: 'absolute', left: 8, right: 8, top: (i.layer.y ?? 0.5) * height - 18, textAlign: 'center', color: i.layer.color ?? '#fff', fontWeight: '800', fontSize: Math.max(12, w * 0.09 * (i.layer.scale ?? 1)), textShadowColor: '#000', textShadowRadius: 6 }}>{i.layer.value}</Text>) : null}
    {words ? items(p, 'overlay').filter(i => i.layer?.kind === 'image' && typeof i.layer.src === 'string' && t >= i.at && t < i.until).map(i => { const z = w * 0.3 * (i.layer.scale ?? 1); return <Image key={i.id} source={{ uri: mediaUri(i.layer.src) }} resizeMode="contain" style={{ position: 'absolute', width: z, height: z, left: (i.layer.x ?? 0.5) * w - z / 2, top: (i.layer.y ?? 0.5) * height - z / 2 }} />; }) : null}
    {words ? items(p, 'overlay').filter(i => (i.layer?.kind === 'name' || i.layer?.kind === 'point') && t >= i.at && t < i.until).map(i => <BarOrArrow key={i.id} i={i} t={t} w={wide || w} h={height} over={k.place === 'bottom' && items(p, 'captions').some(c => c.at < i.until && c.until > i.at)} />) : null}
    {words && p.progress ? <View pointerEvents="none" style={{ position: 'absolute', left: 0, ...(p.progress.place === 'top' ? { top: 0 } : { bottom: 0 }), height: Math.max(3, height * 0.008), width: `${Math.min(100, t / Math.max(0.1, all) * 100)}%`, backgroundColor: p.progress.colour }} /> : null}
    {cap ? <View pointerEvents="none" style={{ position: 'absolute', left: 8, right: 8, alignItems: 'center', ...(k.place === 'top' ? { top: height * 0.08 } : k.place === 'middle' ? { top: height * 0.45 } : { bottom: height * 0.08 }) }}>
      <View style={{ maxWidth: '96%', borderRadius: 8, paddingHorizontal: vsp(8), paddingVertical: vsp(4), backgroundColor: k.box ? 'rgba(0,0,0,0.65)' : 'transparent', opacity: come!.see, transform: [{ translateY: come!.low * px }, { scale: come!.big }] }}>
        <Text style={{ color: k.colour, fontWeight: '800', fontSize: Math.max(11, size), textAlign: 'center', textShadowColor: '#000', textShadowRadius: k.box ? 0 : 5 }}>{String(cap.text).trim().split(/\s+/).map((x, i) => (k.move === 'word' && i !== come!.from ? null : <Text key={i} style={i >= come!.to ? { color: 'transparent', textShadowColor: 'transparent' } : i === said && k.move !== 'word' ? { color: k.mark! } : undefined}>{i && k.move !== 'word' ? ' ' : ''}{x}</Text>))}</Text>
        {cap.alt ? <Text style={{ color: k.colour, fontWeight: '600', fontSize: Math.max(10, size * 0.8), textAlign: 'center' }}>{cap.alt}</Text> : null}</View></View> : null}
    {onTap ? <Pressable accessibilityRole="button" accessibilityLabel={$t('app.components.StudioPlayer.tap', 'Tap what the film should follow')} onPress={e => { const n = e.nativeEvent as any; onTap({ x: Math.max(0, Math.min(1, (n.offsetX ?? n.locationX) / (wide || w))), y: Math.max(0, Math.min(1, (n.offsetY ?? n.locationY) / height)), ar: (wide || w) / height, all: p.fit !== 'fill' }); }} style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, borderWidth: 3, borderColor: '#FFC23D', borderRadius: 16 }} /> : null}
  </View>;
}
