// L998 Match Vibes (features.matchVibes, OFF): fan rooms on Explore (Drift). A room opens an hour before the match and closes 6 hours after.
// Pick a side (your supporter badge), react, and chat. The room always says "No betting": there are no odds, stakes, money predictions or
// fantasy points anywhere. Nothing at all while OFF.
import { vsp } from '../theme/tokens';
import { linkInk } from '../lib/linkInk';
import { t as $t, useConfig } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, TextInput, AppState } from 'react-native';
import { call, online } from '../lib/api';
import { C, S, T } from '../theme/tokens';
import { Chip } from './UI';
import { Icon } from './Icon';
import { Match, MATCH_REACTIONS, NO_BETTING, minutesTo, sideTeam } from '../lib/matchVibes';

type Room = { match: Match; sides: { home: number; away: number }; mySide: string | null; reactions: Record<string, number>; canWrite: boolean;
  messages: { id: string; text: string; side?: string | null; mine: boolean; user?: { name?: string } | null }[] };

const REACT_LABEL = {
  flame: () => $t("app.components.MatchVibes.react_flame", "Fire"), heart: () => $t("app.components.MatchVibes.react_heart", "Love it"), star: () => $t("app.components.MatchVibes.react_star", "Star play"),
  bolt: () => $t("app.components.MatchVibes.react_bolt", "Power"), trophy: () => $t("app.components.MatchVibes.react_trophy", "Winner"), smile: () => $t("app.components.MatchVibes.react_smile", "Happy"),
};

export function MatchVibes() {
  const on = useConfig(x => (x.cfg.features as any).matchVibes === true);
  const [list, setList] = useState<Match[]>([]); const [open, setOpen] = useState<string | null>(null); const [room, setRoom] = useState<Room | null>(null);
  const [txt, setTxt] = useState(''); const [err, setErr] = useState<string | null>(null);
  useEffect(() => { if (on && online()) call<{ items: Match[] }>('GET', '/matches').then(r => setList(r.items ?? [])).catch(() => {}); }, [on]);
  const load = (mid: string) => call<Room>('GET', `/matches/${mid}/room`).then(r => { setRoom(r); setErr(null); }).catch(e => { setRoom(null); setErr(e?.message ?? 'Could not load'); });
  useEffect(() => {
    if (!on || !open) return;
    load(open); const i = setInterval(() => { if (AppState.currentState !== 'background') load(open); }, 5000); return () => clearInterval(i);
  }, [on, open]);
  if (!on || !list.length) return null;
  const act = (path: string, body: object) => { if (!open) return; call('POST', `/matches/${open}/${path}`, body).then(() => load(open)).catch(e => setErr(e?.message ?? 'Not sent')); };
  const send = () => { const t = txt.trim(); if (!t) return; setTxt(''); act('messages', { text: t }); };
  return (
    <View style={{ marginBottom: S.md }}>
      <Text style={[T.tiny, { marginBottom: 6 }]}>{$t("app.components.MatchVibes.title", "MATCH VIBES")}</Text>
      {list.map(m => (
        <View key={m.id} style={{ borderRadius: 12, borderWidth: 1, borderColor: C.line, backgroundColor: C.surface, marginBottom: S.sm }}>
          <Pressable accessibilityRole="button" onPress={() => setOpen(open === m.id ? null : m.id)} style={{ padding: vsp(12) }}>
            <Text style={[T.small, { fontWeight: '700' }]}>{`${m.home} vs ${m.away}`}</Text>
            <Text style={T.tiny}>{m.state === 'open' ? $t("app.components.MatchVibes.live", "Fan room open") : $t("app.components.MatchVibes.opens_in", "Room opens in {n} min").replace('{n}', String(minutesTo(m.opensAt, Date.now())))}{m.venue ? ` · ${m.venue}` : ''}</Text>
          </Pressable>
          {open === m.id ? <View style={{ paddingHorizontal: vsp(12), paddingBottom: vsp(12) }}>
            <Text style={[T.tiny, { color: C.pink, fontWeight: '700', marginBottom: 6 }]} accessibilityRole="text">{room?.match.noBetting ?? NO_BETTING}</Text>
            {err ? <Text style={[T.small, { color: C.inkSoft }]}>{err}</Text> : null}
            {room ? <>
              <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginBottom: 8 }}>
                <Chip label={`${m.home} · ${room.sides.home}`} active={room.mySide === 'home'} onPress={() => act('side', { side: 'home' })} />
                <Chip label={`${m.away} · ${room.sides.away}`} active={room.mySide === 'away'} onPress={() => act('side', { side: 'away' })} />
              </View>
              <View style={{ flexDirection: 'row', gap: 10, marginBottom: 8 }}>
                {MATCH_REACTIONS.map(e => <Pressable hitSlop={{ top: 12, bottom: 12, left: 4, right: 4 }} key={e} accessibilityRole="button" accessibilityLabel={`${REACT_LABEL[e]()}, ${room.reactions[e] ?? 0}`} onPress={() => act('react', { emoji: e })} style={{ flexDirection: 'row', alignItems: 'center', gap: 4 }}><Icon name={e} size={20} color={C.violet} /><Text style={[T.small, { color: C.ink }]}>{room.reactions[e] ?? 0}</Text></Pressable>)}
              </View>
              {room.messages.slice(-30).map(x => (
                <Text key={x.id} style={[T.small, { marginBottom: 4 }]}>
                  <Text style={{ fontWeight: '700', color: C.ink }}>{x.mine ? $t("app.components.MatchVibes.you", "You") : x.user?.name ?? ''}</Text>
                  {sideTeam(m, x.side) ? <Text style={{ color: linkInk() }}>{` [${sideTeam(m, x.side)}]`}</Text> : null}{`  ${x.text}`}
                </Text>))}
              {room.canWrite ? <View style={{ flexDirection: 'row', gap: 8, marginTop: 6 }}>
                <TextInput value={txt} onChangeText={setTxt} maxLength={300} placeholder={$t("app.components.MatchVibes.say", "Say something to the fans")} onSubmitEditing={send} style={{ flex: 1, borderWidth: 1, borderColor: C.line, borderRadius: 10, paddingHorizontal: vsp(10), color: C.ink }} />
                <Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} accessibilityRole="button" onPress={send} style={{ justifyContent: 'center', paddingHorizontal: vsp(12) }}><Text style={{ color: linkInk(), fontWeight: '700' }}>{$t("app.components.MatchVibes.send", "Send")}</Text></Pressable>
              </View> : null}
            </> : null}
          </View> : null}
        </View>))}
    </View>
  );
}
