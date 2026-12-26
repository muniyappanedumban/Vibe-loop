// Chain film (features.chainFilm, OFF): the ring of a story chain. Each friend's part is one piece of the ring; the piece that plays fills up, the button
// in the middle holds the film, and the faces under it jump to a person's part. It is another handle on the same player (screens/Chains.tsx).
import React, { useRef } from 'react';
import { Pressable, ScrollView, Text, View } from 'react-native';
import Svg, { Circle, G } from 'react-native-svg';
import { t as $t } from '../lib/config';
import { S, vfs } from '../theme/tokens';
import { Icon } from '../components/Icon';
import { Avatar } from '../components/UI';
import { firsts, ringPiece, PIECES } from './chainRules';

const K = 'app.engines.ChainRing.', R = 42, LONG = 2 * Math.PI * R;
export type ChainFrame = { id: string; by: string; user?: { id?: string; name?: string; hue?: number; avatar?: string | null } | null };
export function ChainRing({ frames, at, playing, ended, onPlay, onJump }: { frames: ChainFrame[]; at: number; playing: boolean; ended: boolean; onPlay: () => void; onJump: (i: number) => void }) {
  const n = frames.length, many = n > PIECES, row = useRef<any>(null), nameOf = (f: ChainFrame) => (f.by === 'me' ? $t(K + 'you', 'You') : f.user?.name || $t(K + 'someone', 'Someone')), faces = firsts(frames), cur = frames[at]!;
  const label = ended ? $t(K + 'again', 'Play the chain again') : playing ? $t(K + 'pause', 'Pause the chain') : $t(K + 'play', 'Play the chain');
  return <View style={{ alignItems: 'center', gap: S.sm }}>
    <Pressable onPress={onPlay} accessibilityRole="button" accessibilityLabel={label} accessibilityValue={{ text: `${nameOf(cur)}, ${at + 1} / ${n}` }} style={{ width: 104, height: 104, alignItems: 'center', justifyContent: 'center' }}>
      <Svg width={104} height={104} viewBox="0 0 100 100" pointerEvents="none" style={{ position: 'absolute' }}><Circle cx={50} cy={50} r={33} fill="rgba(10,12,24,0.6)" /><G transform="rotate(-90 50 50)">
        {many ? <><Circle cx={50} cy={50} r={R} fill="none" stroke="rgba(255,255,255,0.35)" strokeWidth={6} /><Circle cx={50} cy={50} r={R} fill="none" stroke="#FFB21E" strokeWidth={6} strokeDasharray={`${((at + 1) / n) * LONG} ${LONG}`} /></>
          : frames.map((f, i) => { const p = ringPiece(i, n, LONG); return <Circle key={f.id} cx={50} cy={50} r={R} fill="none" strokeLinecap={n > 1 ? 'round' : 'butt'} strokeWidth={i === at ? 8 : 5} stroke={i === at ? '#FFB21E' : i < at ? '#FFFFFF' : 'rgba(255,255,255,0.4)'} strokeDasharray={`${p.on} ${LONG - p.on}`} strokeDashoffset={-p.from} />; })}</G></Svg>
      <Icon name={playing && !ended ? 'pause' : 'play'} size={26} color="#FFFFFF" /></Pressable>
    <ScrollView ref={row} horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6, paddingHorizontal: S.md, flexGrow: 1, justifyContent: 'center' }} style={{ alignSelf: 'stretch', flexGrow: 0 }}>
      {faces.map(i => { const f = frames[i]!, on = whose(f) === whose(cur); return <Pressable key={f.id} onPress={() => onJump(i)} accessibilityRole="button" accessibilityState={{ selected: on }} accessibilityLabel={$t(K + 'part_of', 'The part of {name}').replace('{name}', nameOf(f))} style={{ width: 48, height: 48, borderRadius: 24, alignItems: 'center', justifyContent: 'center', borderWidth: 3, borderColor: on ? '#FFB21E' : 'transparent' }}>
        <Avatar name={nameOf(f)} hue={f.user?.hue} size={38} uri={f.user?.avatar as any} /></Pressable>; })}</ScrollView>
    <Text style={{ color: '#FFFFFF', fontSize: vfs(13), fontWeight: '700' }} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{$t(K + 'one_film', 'One film by {n} friends').replace('{n}', String(faces.length))}</Text>
  </View>;
}
const whose = (f: ChainFrame) => (f.by === 'me' ? 'me' : f.user?.id ?? f.by);
