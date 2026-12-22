// The party in a small window while the person uses other pages (partyWindow, OFF). The same video part as the party page, so it stays in step with everyone.
import { useFlickMuted, setFlickMuted } from '../lib/sound';
import { vfs, vsp } from '../theme/tokens';
import React, { useEffect, useRef, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { DragBox } from '../chat/CallParts';
import { call, useSession } from '../lib/api';
import { t as $t, useFeature } from '../lib/config';
import { flash } from '../lib/flash';
import { goTo, useRoute } from '../lib/guard';
import { partyPos } from '../lib/partyClock';
import { closePartyWindow, openPartyWindow, usePartyWindow, windowStays, type PartyNow } from '../lib/partyWindow';
import { usePlaying } from '../lib/playingNow';
import { onEvent } from '../lib/realtime';
import { SyncedVideo } from '../screens/Chains';
import { mediaUri } from '../screens/Studio';
import { liveSheet } from '../theme/liveSheet';
import { Icon } from './Icon';

const K = 'app.components.PartyWindow.'; const W = 196, H = 160;
export function PartyWindow() {
  const main = useFeature('watchParty'), on = useFeature('partyWindow') && main; const now = usePartyWindow(s => s.now); const me = useSession(s => (s.token ? s.activeId : null)); const route = useRoute(s => s.name);
  const other = usePlaying(s => s.playing); const who = useRef(me);
  useEffect(() => { if (!on || who.current !== me) closePartyWindow(); who.current = me; }, [on, me]);      // switched off, signed out or another account
  useEffect(() => { if (other) closePartyWindow(); }, [other]);      // something else plays now: one sound at a time
  return on && me && now && windowStays(route) ? <Small key={now.convId} now={now} me={me} /> : null;
}

function Small({ now, me }: { now: PartyNow; me: string }) {
  const { convId, state, at } = now; const ref = useRef<any>(null); const [muted, setMuted] = useFlickMuted(); const last = useRef(now); last.current = now;
  useEffect(() => {
    let live = true; const put = (s: any) => { openPartyWindow(convId, last.current.who, s, Date.now()); ref.current?.apply?.(s); };
    const over = (say: string) => { closePartyWindow(); flash(say); };
    call<any>('GET', `/conv/${encodeURIComponent(convId)}/party`).then(s => { if (!live) return; if (s?.mediaUrl) put(s); else closePartyWindow(); }).catch((e: any) => { if (live && [403, 404].includes(e?.status)) closePartyWindow(); });
    const offs = ['party.state', 'party.start', 'party.sync', 'party.admitted'].map(k => onEvent(k, (e: any) => { if (e.convId === convId && e.state) put(e.state); }));
    offs.push(onEvent('party.end', (e: any) => { if (e.convId === convId) over($t(K + 'ended', 'The party has ended')); }), onEvent('party.removed', (e: any) => { if (e.convId === convId) over($t(K + 'removed', 'You are no longer in the party')); }));
    return () => { live = false; offs.forEach(f => f()); };
  }, [convId, me]);
  const full = () => goTo('WatchParty', { convId });
  return <DragBox w={W} h={H} y={250} onTap={full} label={$t(K + 'name', 'Party in a small window')}>
    <View style={st.box}>
      <Pressable accessibilityRole="button" accessibilityLabel={$t(K + 'open', 'Open the party')} onPress={full} style={{ flex: 1, backgroundColor: '#000', overflow: 'hidden' }}>
        <SyncedVideo key={state.mediaUrl} ref={ref} small muted={muted} uri={mediaUri(state.mediaUrl)!} initial={{ ...state, pos: partyPos({ pos: state.pos ?? 0, playing: !!state.playing, at }, Date.now()) }} onUser={() => {}} steer={false} compact onHeart={() => {}} /></Pressable>
      <View style={st.bar}><Text numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75} style={st.word}>{state.title || $t(K + 'party', 'Party')}</Text>
        <Pressable accessibilityRole="button" accessibilityLabel={muted ? $t(K + 'sound_on', 'Sound on') : $t(K + 'sound_off', 'Sound off')} accessibilityState={{ selected: muted }} hitSlop={4} onPress={() => setMuted(!muted)} style={[st.btn, { width: undefined, paddingHorizontal: vsp(10) }, muted && { backgroundColor: '#fff' }]}><Text style={{ fontSize: vfs(12), fontWeight: '800', color: muted ? '#122A83' : '#fff' }}>{$t(K + 'mute', 'Mute')}</Text></Pressable>
        <Pressable accessibilityRole="button" accessibilityLabel={$t(K + 'stop', 'Close the small window')} hitSlop={4} onPress={closePartyWindow} style={st.btn}><Icon name="close" size={18} color="#fff" /></Pressable></View></View></DragBox>;
}
const st = liveSheet(() => StyleSheet.create({
  box: { flex: 1, borderRadius: 22, overflow: 'hidden', backgroundColor: '#1B3DAE', borderWidth: 1, borderColor: 'rgba(255,255,255,.35)' },
  bar: { height: 48, backgroundColor: '#1B3DAE', flexDirection: 'row', alignItems: 'center', gap: 6, paddingLeft: vsp(12), paddingRight: vsp(6) }, word: { flex: 1, color: '#fff', fontSize: vfs(13), fontWeight: '700' },
  btn: { width: 36, height: 36, borderRadius: 18, alignItems: 'center', justifyContent: 'center', backgroundColor: 'rgba(255,255,255,.22)' },
}));
