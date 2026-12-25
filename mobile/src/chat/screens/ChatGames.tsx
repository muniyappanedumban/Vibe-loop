// R44 #8: games played together in a chat, each person on their own phone (vibeloop2 60d776e4). OFF: features.chatGames.
// Original games only. The server holds the state and refuses stale moves (409) — the app never decides who won.
import { memberTotal } from '../groupMembers';
import { t as $t } from '../../lib/config';
import { usePulled } from '../../lib/usePulled';
import { withVault } from '../../components/VaultGate';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable } from 'react-native';
import { CScreen, CHeader, CCard, CBtn, CInput, useCToast, ct } from '../ui';
import { CC } from '../theme';
import { call, useSession } from '../../lib/api';
import { onEvent } from '../../lib/realtime';
import { useConfig } from '../../lib/config';
import { gamesOn } from '../../lib/games';
import { useChat } from '../useChat';
import { PHONE_SCREEN, boardOf, boardStep, phonesFor, switchOf } from '../../lib/phoneGames';
import { GAME_NAMES, MAX_OPEN, STALE, validMove, myTurn, waitingForPlayers, minPlayers, type ChatGame } from '../../lib/chatGames';
import { count } from '../../lib/plural';

function ChatGamesListScreen({ navigation, route }: any) {
  const on = useConfig(x => gamesOn(x.cfg.features)); const cid: string = route?.params?.convId ?? ''; const { toast, show } = useCToast();
  const [games, setGames] = useState<ChatGame[] | null>(null); const [busy, setBusy] = useState(false); const me = useSession(s => s.activeId); const conv = useChat(s => s.convs.find(c => c.id === cid)); const [mayPlay, setMayPlay] = useState<string[]>([]);   // on for the admin and for this person
  useEffect(() => { if (on) call<any[]>('GET', '/games/registry').then(r => setMayPlay((Array.isArray(r) ? r : []).filter(x => x.open).map(x => x.id))).catch(() => {}); }, [on]);
  const load = () => call<ChatGame[]>('GET', `/conv/${cid}/games`).then(r => setGames(Array.isArray(r) ? r : (r as any)?.items ?? [])).catch(e => show(e?.message ?? $t('app.chat.screens.ChatGames.could_not_load', 'Could not load'), true));
  usePulled(() => { if (on && cid) load(); });
  useEffect(() => { if (on && cid) { load(); const off = onEvent('game.updated', ev => { if (ev?.convId === cid) load(); }); return () => { off(); }; } }, [on, cid]);
  if (!on) return <CScreen><CHeader title={$t("app.chat.screens.ChatGames.play_in_this_chat", "Play in this chat")} /><Text style={ct.small}>{$t("app.chat.screens.ChatGames.games_are_turned_off_by_vibeloop", "Games are turned off by LoopVib.")}</Text></CScreen>;
  const open = (games ?? []).filter(g => g.status === 'open'); const boards = Object.keys(PHONE_SCREEN).filter(k => mayPlay.includes(switchOf(k)) && (conv ? memberTotal(conv) - 1 : 2) >= phonesFor(k));
  const nameOf = (id?: string) => conv?.members.find(m => m.id === id)?.name; const act = (go: Promise<ChatGame>, then?: (g: ChatGame) => void) => { setBusy(true); go.then(g => { then?.(g); return load(); }).catch(e => show(e?.message ?? $t('app.chat.screens.ChatGames.could_not_start', 'Could not start'), true)).finally(() => setBusy(false)); };
  const who = (g: ChatGame) => { const m = conv?.members.find(x => x.id === g.players.find(p => p !== me)); return { other: m?.name, hue: m?.hue, pic: m?.avatar, ...(phonesFor(g.game) === 4 ? { people: Object.fromEntries((conv?.members ?? []).filter(x => x.id !== me).map(x => [x.id, { name: x.name, hue: x.hue, pic: x.avatar }])) } : {}) }; };
  const play = (g: ChatGame) => navigation.navigate(boardOf(g.game)!.route, { gameId: g.id, ...who(g) });
  const start = (game: ChatGame['game']) => call<ChatGame>('POST', `/conv/${cid}/games`, { game }).then(g => navigation.navigate('ChatGameRoom', { id: g.id })).catch(e => show(e?.message ?? $t('app.chat.screens.ChatGames.could_not_start', 'Could not start'), true));
  return <View style={{ flex: 1 }}><CScreen><View testID="chat-games">
    <CHeader title={$t("app.chat.screens.ChatGames.play_in_this_chat", "Play in this chat")} sub={$t("app.chat.screens.ChatGames.everyone_plays_on_their_own_phone_games_", "Everyone plays on their own phone. Games end after 24 hours.")} />
    {open.filter(g => boardOf(g.game)).map(g => { const step = boardStep(g, me), by = nameOf(g.players[0]); return <CCard key={g.id} style={{ marginBottom: 8 }}>
      <Text style={ct.h3}>{boardOf(g.game)!.name}</Text>
      {phonesFor(g.game) === 4 && step !== 'play' ? <Text style={ct.small}>{g.players.length} {$t("app.chat.screens.ChatGames.of_4", "of 4 have joined. The first two play together.")}</Text> : null}
      <Text style={ct.small}>{step === 'play' && phonesFor(g.game) === 4 ? $t("app.chat.screens.ChatGames.all_here", "Everybody has joined") : step === 'play' ? (g.turn === me ? 'Your turn' : `${nameOf(g.turn ?? undefined) ?? $t('app.chat.screens.ChatGames.the_other_player', 'The other player')} plays now`) : step === 'wait' ? 'Waiting for somebody in this chat to join' : step === 'join' ? `${by ?? $t('app.chat.screens.ChatGames.somebody', 'Somebody')} wants to play` : 'Every seat is taken'}</Text>
      {step === 'play' ? <CBtn small title={$t("app.chat.screens.ChatGames.open_board", "Open the board")} onPress={() => play(g)} style={{ marginTop: 6 }} />
        : step === 'join' ? <CBtn small title={$t("app.chat.screens.ChatGames.join_board", "Join")} disabled={busy} onPress={() => act(call<ChatGame>('POST', `/games/${g.id}/join`), play)} style={{ marginTop: 6 }} />
        : step === 'wait' ? <CBtn small kind="ghost" title={$t("app.chat.screens.ChatGames.cancel_board", "Cancel")} disabled={busy} onPress={() => act(call<ChatGame>('POST', `/games/${g.id}/leave`))} style={{ marginTop: 6 }} /> : null}</CCard>; })}
    {open.filter(g => GAME_NAMES[g.game]).map(g => <CCard key={g.id} onPress={() => navigation.navigate('ChatGameRoom', { id: g.id })} style={{ marginBottom: 8 }}>
      <Text style={ct.h3}>{GAME_NAMES[g.game]}</Text><Text style={ct.small}>{g.players.length} {$t("app.chat.screens.ChatGames.playing", "playing")}{g.mine ? '' : ' · tap to join'}</Text></CCard>)}
    {open.length < MAX_OPEN ? boards.map(k => <CBtn key={k} small kind="ghost" title={`Start ${boardOf(k)!.name}`} disabled={busy} onPress={() => act(call<ChatGame>('POST', `/conv/${cid}/games`, { game: k }))} style={{ marginTop: 6 }} />) : null}
    {open.length < MAX_OPEN ? (Object.keys(GAME_NAMES) as ChatGame['game'][]).map(k => <CBtn key={k} small kind="ghost" title={`Start ${GAME_NAMES[k]}`} onPress={() => start(k)} style={{ marginTop: 6 }} />)
      : <Text style={ct.small}>{$t("app.chat.screens.ChatGames.this_chat_has", "This chat has")} {MAX_OPEN} {$t("app.chat.screens.ChatGames.games_going_finish_one_to_start_another", "games going. Finish one to start another.")}</Text>}
    <CBtn small kind="ghost" title={$t("app.chat.screens.ChatGames.games_on_this_phone_only", "Games on this phone only")} onPress={() => navigation.navigate('GameConsole')} style={{ marginTop: 12 }} />
  </View></CScreen>{toast}</View>;
}

export function ChatGameRoom({ route }: any) {
  const on = useConfig(x => gamesOn(x.cfg.features)); const id: string = route?.params?.id ?? ''; const me = useSession(s => s.activeId); const { toast, show } = useCToast();
  const [g, setG] = useState<ChatGame | null>(null); const [word, setWord] = useState(''); const [guess, setGuess] = useState('');
  const [no, setNo] = useState<string | null>(null);
  const load = () => { setNo(null); return call<ChatGame>('GET', `/games/${id}`).then(setG).catch(e => { setNo(e?.message ?? $t('app.chat.screens.ChatGames.could_not_load', 'Could not load')); show(e?.message ?? $t('app.chat.screens.ChatGames.could_not_load', 'Could not load'), true); }); };
  usePulled(() => { if (on && id) load(); });
  useEffect(() => { if (on && id) { load(); const off = onEvent('game.updated', ev => { if (ev?.gameId === id) load(); }); return () => { off(); }; } }, [on, id]);
  if (!on) return <CScreen><CHeader title={$t("app.chat.screens.ChatGames.game", "Game")} /><Text style={ct.small}>{$t("app.chat.screens.ChatGames.games_are_turned_off_by_vibeloop", "Games are turned off by LoopVib.")}</Text></CScreen>;
  if (!g) return <CScreen><CHeader title={$t("app.chat.screens.ChatGames.game", "Game")} />{no ? <><Text style={ct.small} accessibilityRole="alert">{no}</Text><CBtn small kind="ghost" title={$t("app.components.UI.try_again", "Try again")} onPress={load} /></> : <Text style={ct.small}>{$t("app.chat.screens.ChatGames.loading", "Loading…")}</Text>}</CScreen>;
  const move = (m: unknown) => { if (!validMove(g, m)) return; call<ChatGame>('POST', `/games/${g.id}/move`, { version: g.version, move: m }).then(setG)
    .catch(e => { if (e?.status === 409) { show(e?.message || STALE); load(); }   /* the server's own words: stale, not your turn, square taken, game over */ else show(e?.message ?? $t('app.chat.screens.ChatGames.not_played', 'Not played'), true); }); };
  const join = () => call<ChatGame>('POST', `/games/${g.id}/join`).then(setG).catch(e => show(e?.message ?? $t('app.chat.screens.ChatGames.could_not_join', 'Could not join'), true));
  const turn = myTurn(g, me); const s = g.state ?? {};
  return <View style={{ flex: 1 }}><CScreen><View testID={`chat-game-${g.game}`}>
    <CHeader title={GAME_NAMES[g.game]} sub={g.status === 'done' ? 'Finished' : g.status === 'expired' ? 'Ended after 24 hours' : waitingForPlayers(g) ? `Waiting for ${count(minPlayers(g) - g.players.length, $t("app.chat.screens.ChatGames.more_player_one", "more player"), $t("app.chat.screens.ChatGames.more_player_other", "more players"))} · they join from this chat's Games` : turn ? 'Your turn' : 'Waiting for the others'} />
    {!g.mine && g.status === 'open' ? <CBtn title={$t("app.chat.screens.ChatGames.join_this_game", "Join this game")} onPress={join} /> : null}
    {g.game === 'line3' ? <View testID="chat-game-board" style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, width: 268, alignSelf: 'center', marginVertical: 16 }}>
      {(s.cells ?? Array(9).fill(null)).map((v: number | null, i: number) => <Pressable key={i} accessibilityRole="button" accessibilityLabel={`Square ${i + 1}${v == null ? '' : v === 0 ? ', X' : ', O'}`} disabled={!turn || v != null} onPress={() => move(i)}
        style={{ width: 84, height: 84, borderRadius: 14, backgroundColor: CC.surface, borderWidth: 1, borderColor: CC.line, alignItems: 'center', justifyContent: 'center' }}><Text style={{ fontSize: 36, fontWeight: '800', color: CC.ink }}>{v == null ? '' : v === 0 ? 'X' : 'O'}</Text></Pressable>)}
      {g.status === 'done' && (s.winner || (s.cells ?? []).every((v: any) => v != null)) ? <Text style={ct.h3}>{s.winner ? `${s.winner === g.players[0] ? 'X' : 'O'} wins` : 'A draw'}</Text> : null}
    </View> : null}
    {g.game === 'guess' ? <View testID="chat-game-board" style={{ marginVertical: 12 }}>
      <Text style={ct.small}>{(s.tries ?? []).length} {$t("app.chat.screens.ChatGames.tries", "tries")}{s.hint ? ` · last guess: ${s.hint === 'right' ? 'right!' : `go ${s.hint}`}` : ''}{s.answer != null ? ` · it was ${s.answer}` : ''}</Text>
      {g.status === 'open' ? <><CInput label={$t("app.chat.screens.ChatGames.your_guess_1_100", "Your guess (1–100)")} value={guess} onChangeText={t => setGuess(t.replace(/\D/g, '').slice(0, 3))} keyboardType="number-pad" /><CBtn title={$t("app.chat.screens.ChatGames.guess", "Guess")} disabled={!turn} onPress={() => { move(Number(guess)); setGuess(''); }} /></> : null}
    </View> : null}
    {g.game === 'chain' ? <View testID="chat-game-board" style={{ marginVertical: 12 }}>
      <Text style={ct.small}>{(s.words ?? []).map((w: any) => w.w).join(' → ') || 'No words yet'}</Text>
      {g.status === 'open' ? <><CInput label={$t("app.chat.screens.ChatGames.next_word", "Next word")} value={word} onChangeText={setWord} maxLength={30} /><CBtn title={$t("app.chat.screens.ChatGames.add_word", "Add word")} disabled={!turn} onPress={() => { move(word.trim()); setWord(''); }} /></> : null}
    </View> : null}
  </View></CScreen>{toast}</View>;
}
export const ChatGamesList = withVault('ChatGamesList', ChatGamesListScreen);
