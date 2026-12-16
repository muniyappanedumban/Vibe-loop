import { OffNote } from '../components/OffNote';
// R51: the Games section (Hush and Glow). Reads the ONE registry from the server (GET /games/registry, vibeloop2 200bfb69);
// shows only games the admin turned on, lets the person switch each one off or on for themselves, shows the rules, and plays
// a game here or starts it in a chat. A game that isn't built yet is never shown as playable.
import { EmptyArt } from '../components/EmptyArt';
import { t as $t } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable } from 'react-native';
import { Screen, Header, Card, Btn, Toggle, Chip } from '../components/UI';
import { C, T, S } from '../theme/tokens';
import { call, online } from '../lib/api';
import { useConfig } from '../lib/config';
import { Fx, useMotion } from '../lib/motion';
import { gamesOn } from '../lib/games';
import { tabAlias } from '../lib/tabs';
import { mineNow, tookOne, tookRegistry } from '../lib/myGames';
import { regModes, regRules } from '../lib/gameRegShape';
import { gameSoundsOn, useMySounds } from '../components/GameSound';
import { OrderOnTop, useIsWaiting } from '../shop/WaitingOrder';
import { inChat } from '../lib/phoneGames';
import { GAMES30, GROUP_NAMES, MODE_NAMES, type GameDef, type Group } from '../lib/gameCatalog';

type Reg = GameDef & { open?: boolean; mine?: boolean; judged?: boolean; admin?: boolean };
/** Which screen plays a game on this phone today (only the built ones). */
export const LOCAL_ROUTE: Record<string, string> = { badminton: 'GameBadminton', volleyball: 'GameVolleyball', tictactoe: 'GameGrid', memory: 'GameMemory', schoolquiz: 'GameQuiz', dotsboxes: 'GameDots', snakeladder: 'GameSnakes', reaction: 'GameReaction', colorsequence: 'GameColours', maze: 'GameMaze', pallanguzhi: 'GamePallanguzhi', thisorthat: 'GameThisOrThat', emojimystery: 'GameEmoji', riddles: 'GameRiddles', quizduel: 'GameDuel', gillidanda: 'GameGilli', lattu: 'GameLattu', paperplane: 'GamePlane', fivestones: 'GameFiveStones', nondi: 'GameNondi', kancha: 'GameKancha', carromtarget: 'GameCarromTarget', pocketcarrom: 'GamePocketCarrom', paperboat: 'GameBoat', ashtachamma: 'GameAshta', chowkabara: 'GameChowka', kabaddi: 'GameKabaddi', khokho: 'GameKhoKho', lagori: 'GameLagori', antakshari: 'GameAntakshari', drawguess: 'GameDraw', wordchain: 'GameWordChain', ludo: 'GameLudo', mokshapatam: 'GameSnakes', carrom: 'GameCarrom', chess: 'GameChess', cricket: 'GameCricket', football: 'GameFootball', footballmatch: 'GameFootballMatch', roadrace: 'GameRoad', railyard: 'GameRail', akhada: 'GameAkhada' };   // R79: Gilli-Danda (gillidanda2) and Kabaddi hidden: screens kept, no entry
export function GamesHub({ navigation }: any) {
  const waiting = useIsWaiting();      // an order is on its way: it stays on top, and nothing can be won
  const moEnter = useMotion('both.r132_screen_gaming_section_enter');   // R132 (OFF until the admin)
  const on = useConfig(x => gamesOn(x.cfg.features)); const [reg, setReg] = useState<Reg[] | null>(null); const [group, setGroup] = useState<Group | 'all'>('all');
  const comps = useConfig(x => ['competitions', 'gamingPassport', 'gameRewards', 'internships'].some(k => (x.cfg.features as Record<string, unknown>)[k] === true));   // R78, OFF
  const history = useConfig(x => (x.cfg.features as Record<string, unknown>).gameHistory === true);
  const sounds = useConfig(x => gameSoundsOn(x.cfg.features)); const [mySounds, setMySounds] = useMySounds();
  const [rules, setRules] = useState<string | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { if (!online()) { setErr('Games need a connection.'); return; } call<Reg[]>('GET', '/games/registry').then(r => { const rows = (Array.isArray(r) ? r : (r as any)?.items ?? []).filter((g: any) => !g.hidden); tookRegistry(rows); setReg(rows.map((g: Reg) => mineNow(g, useConfig.getState().cfg.features as any))); setErr(null); }).catch(e => setErr(e?.message ?? 'Could not load games')); };
  usePulled(() => { if (on) load(); });
  useEffect(() => { if (on) load(); }, [on]);
  if (!on) return <Screen><Header title={$t("app.screens.GamesHub.games", "Games")} /><OffNote text={$t("app.screens.GamesHub.games_are_turned_off_by_vibeloop", "Games are turned off by LoopVib.")} /></Screen>;
  const toggle = (g: Reg, v: boolean) => call<any>('PUT', `/me/games/${g.id}`, { on: v }).then(r => { const mine = r?.mine ?? v; tookOne(g.id, mine); setReg(xs => (xs ?? []).map(x => (x.id === g.id ? { ...x, mine, open: r?.open === true && mine } : x))); setErr(null); }).catch(e => setErr(e?.message ?? 'Not changed'));
  // Only what the admin allows is listed (the server's `open` already includes the person's own switch; their switch stays visible to turn back on).
  const list = (reg ?? []).filter(g => g.built !== false).filter(g => g.open || (g.mine === false && g.admin)).filter(g => group === 'all' || g.group === group);
  return <OrderOnTop><Screen><View testID="games-hub">
    <Fx on={moEnter} kind="rise"><Header title={$t("app.screens.GamesHub.games", "Games")} sub={$t("app.screens.GamesHub.classic_and_new_games_play_here_or_with_", "Classic and new games. Play here, or with friends in a chat.")} /></Fx>
    {err ? <Text style={[T.small, { color: C.danger }]} accessibilityRole="alert">{err}</Text> : null}
    {comps && !waiting ? <Btn small kind="ghost" icon="star" title={$t("app.screens.GamesHub.competitions", "Competitions")} style={{ marginBottom: S.md }} onPress={() => navigation.navigate('Competitions')} /> : null}
    {history ? <Btn small kind="ghost" icon="clock" title={$t("app.screens.GameHistory.title", "My games")} style={{ marginBottom: S.md }} onPress={() => navigation.navigate('GameHistory')} /> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.md }}>
      <Chip label={$t("app.screens.GamesHub.all", "All")} active={group === 'all'} onPress={() => setGroup('all')} />
      {(Object.keys(GROUP_NAMES) as Group[]).map(k => <Chip key={k} label={GROUP_NAMES[k]} active={group === k} onPress={() => setGroup(k)} />)}
    </View>
    {sounds ? <View style={{ flexDirection: 'row', alignItems: 'center', marginBottom: S.md }}><Text style={[T.body, { flex: 1 }]}>{$t("app.screens.GamesHub.game_sounds", "Game sounds")}</Text><Toggle label={$t("app.screens.GamesHub.game_sounds", "Game sounds")} value={mySounds} onChange={setMySounds} /></View> : null}
    {reg && !list.length ? <><EmptyArt k="both.r132_screen_gaming_section_empty_art" icon="spark" /><Text style={T.small}>{$t("app.screens.GamesHub.no_games_are_on_right_now", "No games are on right now.")}</Text></> : null}
    {list.map(g => <Card key={g.id} style={{ marginBottom: S.sm }}><View testID={`games-hub-${g.id}`}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}>
        <View style={{ flex: 1 }}><Text style={T.h3}>{g.name}</Text>
          <Text style={T.small}>{[...regModes(g).map(m => (MODE_NAMES as Record<string, string>)[m]).filter(Boolean), ''].join(' · ')}{g.min === g.max ? `${g.min}` : `${g.min}–${g.max}`} {$t("app.screens.GamesHub.player", "player")}{g.max === 1 ? '' : 's'} · about {g.minutes} {$t("app.screens.GamesHub.min", "min")}</Text></View>
        <Toggle label={`Show ${g.name}`} value={g.mine !== false} onChange={v => toggle(g, v)} />
      </View>
      <View style={{ flexDirection: 'row', gap: S.sm, marginTop: S.sm, flexWrap: 'wrap' }}>
        <Btn small kind="ghost" title={rules === g.id ? 'Hide rules' : 'Rules'} onPress={() => setRules(rules === g.id ? null : g.id)} />
        {g.built && g.open && LOCAL_ROUTE[g.id] ? <Btn small title={$t("app.screens.GamesHub.play_here", "Play here")} onPress={() => navigation.navigate(LOCAL_ROUTE[g.id])} /> : null}
        {g.built && g.open && g.max > 1 && inChat(g.id) ? <Btn small kind="ghost" title={$t("app.screens.GamesHub.play_in_a_chat", "Play in a chat")} onPress={() => navigation.navigate(tabAlias('Chats'))} /> : null}
      </View>
      {rules === g.id ? <View style={{ marginTop: S.sm }}>{regRules(g).map((r, i) => <Text key={i} style={T.small}>{i + 1}. {r}</Text>)}{g.note ? <Text style={[T.small, { marginTop: 4 }]}>{g.note}</Text> : null}</View> : null}
    </View></Card>)}
  </View></Screen></OrderOnTop>;
}
/** The registry falls back to the app's own list (same JSON) only to show names and rules; never to open a game. */
export const OFFLINE_NAMES = GAMES30.map(g => g.name);
