// A film on the TV from the player (owner, 15 Dec; playerTv OFF): the list of TVs, and the phone as the remote. The TV plays the file itself; this phone is silent meanwhile.
import { vfs } from '../theme/tokens';
import React, { useEffect, useRef } from 'react';
import { Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { flash } from '../lib/flash';
import { clock } from '../lib/playerState';
import type { Item } from '../lib/playing';
import { usePlaying } from '../lib/playingNow';
import { canTv, leaveTv, look, louder, pick, send, stopLooking, tvPause, tvPlay, tvSeek, useTv } from '../lib/tv';
import { mayCast, onPlay, typeOf } from '../lib/tvRules';
import { useSession } from '../lib/api';
import { isNarrow } from '../lib/mediaView';
import { Btn } from './UI';
import { Pill, Round } from './VideoControls';
import { S, T } from '../theme/tokens';

const K = 'app.components.OnTv.';
const full = (it: Item) => { const { apiUrl } = useSession.getState(); return it.uri.startsWith('/') ? apiUrl + it.uri : it.uri; };
/** May this one go to a TV from this phone? */
export const tvFits = (it: Item): boolean => { const { apiUrl, activeId } = useSession.getState(), u = full(it); return canTv() && mayCast(it, u, isNarrow(u.startsWith(apiUrl) ? u.slice(apiUrl.length) : u, activeId)); };

type Hooks = { it: Item; on: boolean; playing: boolean; place: () => number; /** where the TV is now, kept as our own place */ onPlace: (t: number, len: number) => void; onBack: (t: number) => void; onEnd: () => void };
/** The player and the TV kept together. Answers the TV's name while one plays for us. */
export function useOnTv(h: Hooks): string | null {
  const { device, state, position, length } = useTv(); const ref = useRef(h); ref.current = h; const was = useRef(device);
  useEffect(() => { if (!h.on && device) leaveTv(); }, [h.on, device]);      // switched off, by the admin or by the person
  useEffect(() => { const { it, place, onBack } = ref.current;
    if (device && !was.current) go(it, place()); else if (!device && was.current) onBack(useTv.getState().position);
    was.current = device; }, [device]);
  useEffect(() => { if (!device || !h.playing) return; usePlaying.setState({ playing: false }); go(h.it, ref.current.place()); }, [device, h.playing, h.it.key]);      // every "play" of the app goes to the TV, never to both
  useEffect(() => { if (device && (state === 'playing' || state === 'paused')) ref.current.onPlace(position, length); }, [position, length, state]);
  useEffect(() => { if (device && state === 'ended') ref.current.onEnd(); }, [state]);
  useEffect(() => () => leaveTv(), []);      // the player is closed: so is the TV, or nobody could stop it
  return device;
}
function go(it: Item, at: number) {
  if (!tvFits(it)) { flash($t(K + 'not_this', 'This one can\'t be shown on a TV. It plays on your phone.'), 'err'); useTv.setState({ position: 0 }); leaveTv(); usePlaying.setState({ playing: true }); return; }
  const u = full(it), s = useTv.getState(); if (onPlay(s.sent, s.state, u) === 'play') tvPlay(); else { usePlaying.setState({ playing: false }); send(u, typeOf(it.uri, it.kind), it.title || 'LoopVib', at); }
}

/** The list of TVs, inside the player's own sheet. */
export function TvList({ done }: { done: () => void }) {
  const { devices, device, joining, failed } = useTv();
  useEffect(() => { void look(); return stopLooking; }, []); useEffect(() => { if (device) done(); }, [device]);
  return <><Text style={T.small}>{$t(K + 'same', 'Your phone and the TV must be on the same Wi-Fi.')}</Text>
    {devices.map(d => <Btn key={d.id} kind="ghost" title={d.name} disabled={joining} onPress={() => void pick(d.id)} />)}
    <Text accessibilityLiveRegion="polite" style={T.small}>{failed ? $t(K + 'failed', 'Could not connect to the TV. Please try again.') : joining ? $t(K + 'joining', 'Connecting…') : devices.length ? '' : $t(K + 'looking', 'Looking for a TV…')}</Text></>;
}

/** In place of the picture's buttons while the TV plays. */
export function TvRemote({ device, onBack, onNext }: { device: string; onBack: () => void; onNext?: () => void }) {
  const { state, position, length } = useTv(); const runs = state === 'playing' || state === 'loading'; const to = (x: number) => tvSeek(Math.max(0, Math.min(length || x, x))); const white = { color: '#fff', fontWeight: '700' as const, textAlign: 'center' as const };
  return <View style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, backgroundColor: '#0A1230', alignItems: 'center', justifyContent: 'center', gap: S.md, padding: S.lg }}>
    <Text accessibilityRole="header" style={[white, { fontSize: vfs(18) }]}>{$t(K + 'on', 'Playing on {tv}').replace('{tv}', device)}</Text>
    <Text accessibilityLiveRegion="polite" style={white}>{state === 'error' ? $t(K + 'bad', 'The TV can\'t play this one.') : state === 'loading' ? $t(K + 'starting', 'Starting…') : `${clock(position)}${length ? ' / ' + clock(length) : ''}`}</Text>
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}><Round text="−10" label={$t(K + 'back10', 'Back 10 seconds')} onPress={() => to(position - 10)} />
      <Round big name={runs ? 'pause' : 'play'} label={runs ? $t(K + 'pause', 'Pause') : $t(K + 'play', 'Play')} onPress={() => runs ? tvPause() : usePlaying.setState({ playing: true })} />
      <Round text="+10" label={$t(K + 'fwd10', 'Forward 10 seconds')} onPress={() => to(position + 10)} />{onNext ? <Round name="chevron" label={$t(K + 'next', 'Next')} onPress={onNext} /> : null}</View>
    <View style={{ flexDirection: 'row', gap: 12 }}><Pill label={$t(K + 'quieter', 'Quieter')} onPress={() => louder(-0.1)} /><Pill label={$t(K + 'louder', 'Louder')} onPress={() => louder(0.1)} /></View>
    <Btn title={$t(K + 'back', 'Back to my phone')} onPress={leaveTv} /><Pill label={$t(K + 'small', 'Make the player small')} onPress={onBack} /></View>;
}
