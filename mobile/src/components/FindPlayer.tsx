// "Find a player": a game with somebody you don't know (features.gameMatch, OFF). The server pairs people (game_play.py); no words are exchanged and no name is shown.
import { Ev } from '../lib/motionEvent';
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn } from './UI';
import { t as $t, useConfig } from '../lib/config';
import { call, online } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { onEvent } from '../lib/realtime';
import { PHONE_SCREEN, phonesFor, switchOf } from '../lib/phoneGames';

type Ans = { status: 'none' | 'waiting' | 'matched'; game?: { id: string } };
export function FindPlayer({ game, navigation, onWait }: { game: string; navigation: any; /** In line or not any more: a screen with two of these shows only this one meanwhile. */ onWait?: (w: boolean) => void }) {
  const on = useConfig(s => (s.cfg.features as any).gameMatch === true && (s.cfg.features as any)[`game_${switchOf(game)}`] === true) && online(); const path = `/games/match/${game}`;
  const skill = useConfig(s => (s.cfg.features as any).gameSkill === true); const [wait, setWait] = useState(false); const [old, setOld] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null); const waiting = useRef(false); waiting.current = wait; const here = useRef(true);
  const stop = () => { if (waiting.current) { waiting.current = false; setWait(false); call('DELETE', path).catch(() => {}); } };
  const open = (id: string) => { stop(); setMsg(null); (navigation.push ?? navigation.navigate)(PHONE_SCREEN[game], { gameId: id }); };   // its own screen: this one may hold a game against the computer
  const look = () => { const who = scope(); return call<Ans>('GET', path).then(r => { if (same(who)) setOld(r.game?.id ?? null); return same(who) ? r : null; }); };
  useEffect(() => { if (!on) return; here.current = true; look().catch(() => {}); const back = navigation.addListener('focus', () => { here.current = true; look().catch(() => {}); }), away = navigation.addListener('blur', () => { here.current = false; stop(); }); return () => { here.current = false; back(); away(); stop(); }; }, [on, game]);   // nobody is paired while they are somewhere else
  useEffect(() => {
    if (!wait) return;
    let asked = Date.now();
    const check = () => look().then(async r => { if (r?.status === 'waiting' && waiting.current && skill && Date.now() - asked > 9000) { asked = Date.now(); const who = scope(), m = await call<Ans>('POST', '/games/match', { game, more: true }); r = same(who) ? m : null; }   // after a while anybody will do
      if (!r || !waiting.current) return; if (r.game) open(r.game.id); else if (r.status === 'none') { setWait(false); setMsg($t("app.components.FindPlayer.nobody", "Nobody is free right now. Try again later.")); } }).catch(() => {});
    const t = setInterval(check, 5000), off = onEvent('game.updated', ev => { if (!ev?.convId) check(); }); return () => { clearInterval(t); off(); };
  }, [wait]);
  useEffect(() => { onWait?.(wait); }, [wait]);
  if (!on) return null;
  const find = async () => {
    setBusy(true); setMsg(null); const who = scope();
    try { const r = await call<Ans>('POST', '/games/match', { game }); if (!same(who)) return;
      if (!here.current) { if (!r.game) call('DELETE', path).catch(() => {}); }   // they left while we asked: out of the line; a game already found is offered when they come back
      else if (r.game) open(r.game.id); else setWait(true); } catch (e: any) { setMsg(e?.message ?? 'Could not look for a player'); } finally { setBusy(false); }
  };
  return <View style={{ marginBottom: S.sm }}>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{wait ? <Btn small kind="ghost" title={$t("app.components.FindPlayer.stop", "Stop looking")} onPress={stop} />
      : <>{old ? <Btn small title={$t("app.components.FindPlayer.go_on", "Go on with your game")} onPress={() => open(old)} /> : null}<Btn small kind="ghost" icon="users" title={phonesFor(game) === 4 ? $t("app.components.FindPlayer.find_3", "Find 3 players") : $t("app.components.FindPlayer.find", "Find a player")} disabled={busy} onPress={find} /></>}</View>
    {wait ? <Ev motionKey="glow.game_shared_lobby_join" kind="rise"><Text accessibilityLiveRegion="polite" style={[T.small, { marginTop: 4 }]}>{$t("app.components.FindPlayer.looking", "Looking for a player. Stay on this screen.")}</Text></Ev> : msg ? <Text accessibilityRole="alert" style={[T.small, { marginTop: 4 }]}>{msg}</Text> : null}</View>;
}
