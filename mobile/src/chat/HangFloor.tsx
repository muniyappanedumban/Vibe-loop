// Hangout (features.hangout, OFF): another view of a group voice call. Everybody stands on one floor; walk near somebody and they get louder, walk away and they
// get quiet. Only the loudness on this phone changes: every voice still reaches every phone, so the page says that it is not private.
import React, { useMemo, useRef, useState } from 'react';
import { PanResponder, Platform, Pressable, Text, View } from 'react-native';
import Svg, { Circle, Defs, Ellipse, LinearGradient, Path, Rect, Stop } from 'react-native-svg';
import { t as $t } from '../lib/config';
import { S, vfs } from '../theme/tokens';
import { CAvatar } from './ui';
import { CallSound } from './CallMedia';
import { beside, heard, hold, loud, nextPlace, PLACES, type At, type Place } from './hangRules';

const K = 'app.chat.HangFloor.', W = '#FFFFFF', web = Platform.OS === 'web';
export type Stander = { id: string; name: string; hue?: number; avatar?: string | null; at: At; muted?: boolean; stream?: any };
const WHITE = { color: W, textAlign: 'center' as const };

export function HangFloor({ people, mine, at, muted, onWalk }: { people: Stander[]; mine: { name: string; hue?: number; avatar?: string | null }; at: At; muted: boolean; onWalk: (a: At) => void }) {
  const [size, setSize] = useState({ w: 0, h: 0 }), [place, setPlace] = useState<Place>('night'), live = useRef({ size, at, onWalk }), from = useRef<At>(at); live.current = { size, at, onWalk };
  const pan = useMemo(() => PanResponder.create({ onStartShouldSetPanResponder: () => true, onMoveShouldSetPanResponder: () => true, onPanResponderTerminationRequest: () => false,
    onPanResponderGrant: () => { from.current = live.current.at; },
    onPanResponderMove: (_, g) => { const l = live.current; if (l.size.w && l.size.h) l.onWalk(hold(from.current[0] + (g.dx / l.size.w) * 100, from.current[1] + (g.dy / l.size.h) * 100)); } }), []);
  const step = (x: number, y: number) => onWalk(hold(at[0] + x, at[1] + y));
  const keys = web ? { tabIndex: 0, onKeyDown: (e: any) => { const d = ({ ArrowLeft: [-5, 0], ArrowRight: [5, 0], ArrowUp: [0, -5], ArrowDown: [0, 5] } as any)[e.key]; if (d) { e.preventDefault(); step(d[0], d[1]); } } } : {};
  const words = (v: number) => { const h = heard(v); return h === 'well' ? $t(K + 'well', 'near you') : h === 'soft' ? $t(K + 'soft', 'quiet') : $t(K + 'far', 'too far to hear'); };
  const spot = (a: At, px: number) => ({ position: 'absolute' as const, width: 96, left: (a[0] / 100) * size.w - 48, top: (a[1] / 100) * size.h - px / 2 - 8, alignItems: 'center' as const, zIndex: a[1] }), big = (a: At) => Math.round(40 + a[1] * 0.2);
  const [sky, ground] = PLACES[place], best = people.reduce<{ n: string; v: number }>((m, p) => { const v = loud(at, p.at); return v > m.v ? { n: p.name, v } : m; }, { n: '', v: 0 });
  return <View style={{ width: '100%', maxWidth: 620, alignSelf: 'center', gap: S.sm }}>
    {people.map(p => <CallSound key={p.id} stream={p.stream} level={loud(at, p.at)} />)}
    <View onLayout={e => setSize({ w: e.nativeEvent.layout.width, h: e.nativeEvent.layout.height })} style={{ width: '100%', height: 400, borderRadius: 26, overflow: 'hidden', backgroundColor: sky }}>
      <Svg width="100%" height="100%" pointerEvents="none" style={{ position: 'absolute' }}><Defs><LinearGradient id="hangSky" x1="0" y1="0" x2="0" y2="1"><Stop offset="0" stopColor={sky} /><Stop offset="1" stopColor={ground} /></LinearGradient></Defs><Rect width="100%" height="100%" fill="url(#hangSky)" />
        {size.w ? <><Ellipse cx={size.w / 2} cy={size.h * 0.52} rx={size.w * 0.44} ry={size.h * 0.36} fill="rgba(255,255,255,0.06)" stroke="rgba(255,255,255,0.18)" strokeWidth={2} strokeDasharray="7 9" />
          <Path d={`M${size.w / 2 - 14} ${size.h * 0.52 - 32}a36 36 0 1 0 42 20`} fill="none" stroke="rgba(255,255,255,0.22)" strokeWidth={12} strokeLinecap="round" /><Circle cx={size.w / 2} cy={size.h * 0.52} r={13} fill="rgba(255,178,30,0.5)" /></> : null}</Svg>
      {size.w ? people.map(p => { const v = loud(at, p.at), px = big(p.at); return <Pressable key={p.id} onPress={() => onWalk(beside(p.at))} accessibilityRole="button" accessibilityLabel={`${p.name}, ${words(v)}${p.muted ? `, ${$t(K + 'mic_off', 'microphone off')}` : ''}`} accessibilityHint={$t(K + 'walk_to', 'Walks to this person')} style={spot(p.at, px)}>
        <View style={{ borderRadius: px, padding: 4, borderWidth: 3, borderColor: v > 0.02 ? `rgba(255,178,30,${(0.25 + v * 0.75).toFixed(2)})` : 'transparent', opacity: 0.55 + v * 0.45 }}><CAvatar name={p.name} h={p.hue ?? 190} size={px} uri={p.avatar as any} /></View>
        <Text style={[WHITE, { fontSize: vfs(13), fontWeight: '700' }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{p.name}</Text><Text style={[WHITE, { fontSize: vfs(12) }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{p.muted ? $t(K + 'mic_off', 'microphone off') : words(v)}</Text></Pressable>; }) : null}
      {size.w ? <View {...pan.panHandlers} {...(keys as any)} accessible accessibilityRole="adjustable" accessibilityLabel={$t(K + 'me', 'You. Drag to walk')} accessibilityValue={{ text: best.v >= 0.5 ? $t(K + 'next_to', 'Next to {name}').replace('{name}', best.n) : best.v > 0.02 ? $t(K + 'close_to', '{name} is quiet').replace('{name}', best.n) : $t(K + 'alone', 'Nobody is near') }}
        accessibilityActions={[{ name: 'increment', label: $t(K + 'right', 'Walk right') }, { name: 'decrement', label: $t(K + 'left', 'Walk left') }, { name: 'up', label: $t(K + 'back', 'Walk back') }, { name: 'down', label: $t(K + 'front', 'Walk to the front') }]}
        onAccessibilityAction={e => { const d = ({ increment: [8, 0], decrement: [-8, 0], up: [0, -8], down: [0, 8] } as any)[e.nativeEvent.actionName]; if (d) step(d[0], d[1]); }} style={[spot(at, big(at)), { zIndex: 200 }, web ? ({ touchAction: 'none', cursor: 'grab', userSelect: 'none' } as any) : null]}>
        <View style={{ borderRadius: 60, padding: 4, borderWidth: 3, borderColor: W }}><CAvatar name={mine.name} h={mine.hue ?? 215} size={big(at)} uri={mine.avatar as any} /></View>
        <Text style={[WHITE, { fontSize: vfs(13), fontWeight: '800' }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{muted ? $t(K + 'you_muted', 'You, muted') : $t(K + 'you', 'You')}</Text></View> : null}
    </View>
    <Pressable onPress={() => setPlace(nextPlace(place))} accessibilityRole="button" style={{ minHeight: 44, alignSelf: 'center', justifyContent: 'center', paddingHorizontal: S.md }}><Text style={[WHITE, { fontSize: vfs(14), fontWeight: '700' }]}>{$t(K + 'place', 'Another place')}</Text></Pressable>
    <Text style={[WHITE, { fontSize: vfs(13), opacity: 0.85 }]}>{$t(K + 'private', 'Far away means quiet, not private: everyone on the call still gets your voice.')}</Text>
  </View>;
}
