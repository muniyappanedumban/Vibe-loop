// R44 #8: games played together in a chat, each person on their own phone (vibeloop2 60d776e4). OFF: features.chatGames.
// Original games only. The server holds the state and refuses stale moves (409) — the app never decides who won.
import { withParams } from '../../components/RouteGuard';
import { memberTotal } from '../groupMembers';
import { t as $t } from '../../lib/config';
import { usePulled } from '../../lib/usePulled';
import { withVault } from '../../components/VaultGate';
import React, { useEffect, useState } from 'react';
import { View, Text, Pressable, useWindowDimensions } from 'react-native';
import { CScreen, CHeader, CCard, CBtn, CInput, useCToast, ct } from '../ui';
import { OffNote } from '../../components/OffNote';
import { CC } from '../theme';
import { call, useSession } from '../../lib/api';
import { onEvent } from '../../lib/realtime';
import { useConfig } from '../../lib/config';
import { gamesOn } from '../../lib/games';
import { useChat } from '../useChat';
import { KindRematch } from '../../handy/live/Play';
import { useHandy } from '../../handy/store';
import { PHONE_SCREEN, boardOf, boardStep, enoughFor, phonesFor, switchOf } from '../../lib/phoneGames';
import { Disc, FourBoard } from '../../components/engines/FourRow';
import { GAME_NAMES, MAX_OPEN, STALE, mayStart, offered, hasSeat, placesUsed, validMove, waitsAlready, myTurn, waitingForPlayers, minPlayers, type ChatGame } from '../../lib/chatGames';
import { count } from '../../lib/plural';
import { LightRoom } from '../../components/engines/live27/play';
import { isLight } from '../../lib/live27/play';

function ChatGamesListScreen({ navigation, route }: any) {
  const features = useConfig(x => x.cfg.features), on = gamesOn(features); const cid: string = route?.params?.convId ?? ''; const { toast, show } = useCToast();
  const [games, setGames] = useState<ChatGame[] | null>(null); const [busy, setBusy] = useState(false); const me = useSession(s => s.activeId); const conv = useChat(s => s.convs.find(c => c.id === cid)); const [mayPlay, setMayPlay] = useState<string[]>([]);   // on for the admin and for this person
  useEffect(() => { if (on) call<any[]>('GET', '/games/registry').then(r => setMayPlay((Array.isArray(r) ? r : []).filter(x => x.open).map(x => x.id))).catch(() => {}); }, [on]);
  const load = () => call<ChatGame[]>('GET', `/conv/${cid}/games`).then(r => setGames(Array.isArray(r) ? r : (r as any)?.items ?? [])).catch(e => show(e?.message ?? $t('app.chat.screens.ChatGames.could_not_load', 'Could not load'), true));
  usePulled(() => { if (on && cid) load(); });
  useEffect(() => { if (on && cid) { load(); const off = onEvent('game.updated', ev => { if (ev?.convId === cid) load(); }); return () => { off(); }; } }, [on, cid]);
  if (!on) return <CScreen><CHeader title={$t("app.chat.screens.ChatGames.play_in_this_chat", "Play in this chat")} /><OffNote text={$t("app.chat.screens.ChatGames.games_are_turned_off_by_vibeloop", "Games are turned off by LoopVib.")} of={['chatGames']} /></CScreen>;
  const offer = offered(features), open = (games ?? []).filter(g => g.status === 'open' && (g.game in GAME_NAMES ? offer.includes(g.game) : true)); const boards = Object.keys(PHONE_SCREEN).filter(k => mayPlay.includes(switchOf(k)) && enoughFor(k, conv ? memberTotal(conv) : undefined));
  const nameOf = (id?: string) => conv?.members.find(m => m.id === id)?.name; const act = (go: Promise<ChatGame>, then?: (g: ChatGame) => void) => { setBusy(true); go.then(g => { then?.(g); return load(); }).catch(e => show(e?.message ?? $t('app.chat.screens.ChatGames.could_not_start', 'Could not start'), true)).finally(() => setBusy(false)); };
  const who = (g: ChatGame) => { const m = conv?.members.find(x => x.id === g.players.find(p => p !== me)); return { other: m?.name, hue: m?.hue, pic: m?.avatar, ...(phonesFor(g.game) === 4 ? { people: Object.fromEntries((conv?.members ?? []).filter(x => x.id !== me).map(x => [x.id, { name: x.name, hue: x.hue, pic: x.avatar }])) } : {}) }; };
  const play = (g: ChatGame) => navigation.navigate(boardOf(g.game)!.route, { gameId: g.id, convId: cid, ...who(g) });
  const start = (game: ChatGame['game']) => call<ChatGame>('POST', `/conv/${cid}/games`, { game }).then(g => navigation.navigate('ChatGameRoom', { id: g.id, convId: cid })).catch(e => show(e?.message ?? $t('app.chat.screens.ChatGames.could_not_start', 'Could not start'), true));
  return <View style={{ flex: 1 }}><CScreen><View testID="chat-games">
    <CHeader title={$t("app.chat.screens.ChatGames.play_in_this_chat", "Play in this chat")} sub={$t("app.chat.screens.ChatGames.everyone_plays_on_their_own_phone_games_", "Everyone plays on their own phone. Games end after 24 hours.")} />
    {open.filter(g => boardOf(g.game)).map(g => { const step = boardStep(g, me), by = nameOf(g.players[0]); return <CCard key={g.id} style={{ marginBottom: 8 }}>
      <Text style={ct.h3}>{boardOf(g.game)!.name}</Text>
      {phonesFor(g.game) === 4 && step !== 'play' ? <Text style={ct.small}>{g.players.length} {$t("app.chat.screens.ChatGames.of_4", "of 4 have joined. The first two play together.")}</Text> : null}
      <Text style={ct.small}>{step === 'play' && phonesFor(g.game) === 4 ? $t("app.chat.screens.ChatGames.all_here", "Everybody has joined") : step === 'play' ? (g.turn === me ? 'Your turn' : `${nameOf(g.turn ?? undefined) ?? $t('app.chat.screens.ChatGames.the_other_player', 'The other player')} plays now`) : step === 'wait' ? 'Waiting for somebody in this chat to join' : step === 'join' ? `${by ?? $t('app.chat.screens.ChatGames.somebody', 'Somebody')} wants to play` : 'Every seat is taken'}</Text>
      {step === 'play' ? <CBtn small title={$t("app.chat.screens.ChatGames.open_board", "Open the board")} onPress={() => play(g)} style={{ marginTop: 6 }} />
        : step === 'join' ? <CBtn small title={$t("app.chat.screens.ChatGames.join_board", "Join")} disabled={busy} onPress={() => act(call<ChatGame>('POST', `/games/${g.id}/join`), play)} style={{ marginTop: 6 }} />
        : step === 'wait' ? <CBtn small kind="ghost" title={$t("app.chat.screens.ChatGames.cancel_board", "Cancel")} disabled={busy} onPress={() => act(call<ChatGame>('POST', `/games/${g.id}/leave`))} style={{ marginTop: 6 }} /> : null}</CCard>; })}
    {open.filter(g => GAME_NAMES[g.game]).map(g => <CCard key={g.id} label={`${GAME_NAMES[g.game]}, ${g.players.length} ${$t('app.chat.screens.ChatGames.playing', 'playing')}${g.mine ? '' : hasSeat(g) ? ' · tap to join' : ' · tap to watch'}`} onPress={() => navigation.navigate('ChatGameRoom', { id: g.id, convId: cid })} style={{ marginBottom: 8 }}>
      <Text style={ct.h3}>{GAME_NAMES[g.game]}</Text><Text style={ct.small}>{g.players.length} {$t("app.chat.screens.ChatGames.playing", "playing")}{g.mine ? '' : hasSeat(g) ? ' · tap to join' : ' · tap to watch'}</Text></CCard>)}
    {placesUsed(open) < MAX_OPEN ? boards.filter(k => !waitsAlready(open, k)).map(k => <CBtn key={k} small kind="ghost" title={`Start ${boardOf(k)!.name}`} disabled={busy} onPress={() => act(call<ChatGame>('POST', `/conv/${cid}/games`, { game: k }))} style={{ marginTop: 6 }} />) : null}
    {offer.filter(k => mayStart(open, k)).map(k => <CBtn key={k} small kind="ghost" title={`Start ${GAME_NAMES[k]}`} onPress={() => start(k)} style={{ marginTop: 6 }} />)}
    {placesUsed(open) < MAX_OPEN ? null : <Text style={ct.small}>{$t('app.chat.screens.ChatGames.no_room', 'There is no room for another game now. Finish one to start another.')}</Text>}
    {offer.includes('four') ? <CBtn small kind="ghost" title={$t("app.chat.screens.ChatGames.four_against_the_phone", "Four in a Row against the phone")} onPress={() => navigation.navigate('Engines', { kind: 'fourInRow' })} style={{ marginTop: 12 }} /> : null}
    <CBtn small kind="ghost" title={$t("app.chat.screens.ChatGames.games_on_this_phone_only", "Games on this phone only")} onPress={() => navigation.navigate('GameConsole')} style={{ marginTop: 12 }} />
  </View></CScreen>{toast}</View>;
}

/** `convId` tells the vault's cover which chat this is. A door that knows only the game asks for its chat first and shows nothing of it until then. */
function ChatGameRoomScreen({ route, navigation }: any) {
  const on = useConfig(x => gamesOn(x.cfg.features)); const id: string = route?.params?.id ?? '', cid: string = route?.params?.convId ?? ''; const me = useSession(s => s.activeId); const { toast, show } = useCToast(); const win = useWindowDimensions();
  const [g, setG] = useState<ChatGame | null>(null); const [word, setWord] = useState(''); const [guess, setGuess] = useState(''); const conv = useChat(x => x.convs.find(c => c.id === g?.convId));
  const [no, setNo] = useState<string | null>(null); const kindOn = useHandy('play-kind-rematch'); const switchOn = useConfig(x => !!g && (x.cfg.features as Record<string, unknown>)[g.game] === true);
  const load = () => { setNo(null); return call<ChatGame>('GET', `/games/${id}`).then(x => { if (cid !== x.convId) navigation.setParams({ convId: x.convId }); setG(x); }).catch(e => { if (e?.status === 404 || e?.status === 403) setG(null); setNo(e?.message ?? $t('app.chat.screens.ChatGames.could_not_load', 'Could not load')); show(e?.message ?? $t('app.chat.screens.ChatGames.could_not_load', 'Could not load'), true); }); };
  usePulled(() => { if (on && id) load(); });
  useEffect(() => { if (on && id) { load(); const off = onEvent('game.updated', ev => { if (ev?.gameId === id) load(); }), out = onEvent('conv.removed', ev => { if (cid && ev?.convId === cid) load(); }); return () => { off(); out(); }; } }, [on, id, cid]);      // out of the group: the server says no, and nothing of the game stays on the page
  if (!on) return <CScreen><CHeader title={$t("app.chat.screens.ChatGames.game", "Game")} /><OffNote text={$t("app.chat.screens.ChatGames.games_are_turned_off_by_vibeloop", "Games are turned off by LoopVib.")} of={['chatGames']} /></CScreen>;
  if (!g || g.convId !== cid) return <CScreen><CHeader title={$t("app.chat.screens.ChatGames.game", "Game")} />{no ? <><Text style={ct.small} accessibilityRole="alert">{no}</Text><CBtn small kind="ghost" title={$t("app.components.UI.try_again", "Try again")} onPress={load} /></> : <Text style={ct.small}>{$t("app.chat.screens.ChatGames.loading", "Loading…")}</Text>}</CScreen>;
  const move = (m: unknown) => { if (!validMove(g, m)) return; call<ChatGame>('POST', `/games/${g.id}/move`, { version: g.version, move: m }).then(setG)
    .catch(e => { if (e?.status === 409) { show(e?.message || STALE); load(); }   /* the server's own words: stale, not your turn, square taken, game over */ else show(e?.message ?? $t('app.chat.screens.ChatGames.not_played', 'Not played'), true); }); };
  const join = () => call<ChatGame>('POST', `/games/${g.id}/join`).then(setG).catch(e => show(e?.message ?? $t('app.chat.screens.ChatGames.could_not_join', 'Could not join'), true));
  const turn = myTurn(g, me); const s = g.state ?? {}; const nameOf = (p?: string) => (!p ? '…' : p === me ? $t('app.chat.screens.ChatGames.you', 'You') : conv?.members.find(m => m.id === p)?.name ?? $t('app.chat.screens.ChatGames.the_other_player', 'The other player'));
  const outcome = s.winner ? (s.winner === me ? $t('app.chat.screens.ChatGames.you_win', 'You win') : $t('app.chat.screens.ChatGames.x_wins', '{a} wins').replace('{a}', nameOf(s.winner))) : (s.cells ?? []).length && (s.cells ?? []).every((v: any) => v != null) ? $t('app.chat.screens.ChatGames.a_draw', 'A draw') : $t('app.chat.screens.ChatGames.ended', 'The game ended');
  const open = (game: ChatGame['game']) => call<ChatGame>('POST', `/conv/${g.convId}/games`, { game }).then(x => navigation.replace('ChatGameRoom', { id: x.id, convId: g.convId })).catch(e => show(e?.message ?? $t('app.chat.screens.ChatGames.could_not_start', 'Could not start'), true));
  /** The other one may have asked first: then their new game opens instead of a second one. */
  const again = () => call<any>('GET', `/conv/${g.convId}/games`).then(r => { const theirs = ((Array.isArray(r) ? r : r?.items ?? []) as ChatGame[]).find(x => x.game === g.game && x.status === 'open' && x.id !== g.id); if (theirs) navigation.replace('ChatGameRoom', { id: theirs.id, convId: g.convId }); else return open(g.game); }).catch(e => show(e?.message ?? $t('app.chat.screens.ChatGames.could_not_start', 'Could not start'), true));
  return <View style={{ flex: 1 }}><CScreen><View testID={`chat-game-${g.game}`}>
    <CHeader title={GAME_NAMES[g.game]} sub={g.status === 'done' ? 'Finished' : g.status === 'expired' ? (g.game === 'laserLine' ? $t('app.chat.screens.ChatGames.day_over', 'The day of this puzzle is over') : 'Ended after 24 hours') : waitingForPlayers(g) ? `Waiting for ${count(minPlayers(g) - g.players.length, $t("app.chat.screens.ChatGames.more_player_one", "more player"), $t("app.chat.screens.ChatGames.more_player_other", "more players"))} · they join from this chat's Games` : isLight(g.game) ? undefined : turn ? 'Your turn' : 'Waiting for the others'} />
    {!g.mine && g.status === 'open' && hasSeat(g) ? <CBtn title={$t("app.chat.screens.ChatGames.join_this_game", "Join this game")} onPress={join} /> : null}
    {isLight(g.game) && switchOn ? <LightRoom key={g.id} g={g} me={me} nameOf={nameOf} move={move} navigation={navigation} /> : null}
    {isLight(g.game) && g.mine && g.status === 'open' ? <CBtn small kind="ghost" title={$t("app.chat.screens.ChatGames.leave_game", "Leave this game")} onPress={() => call('POST', `/games/${g.id}/leave`).then(() => navigation.goBack()).catch(e => show(e?.message ?? $t('app.chat.screens.ChatGames.could_not_load', 'Could not load'), true))} style={{ marginTop: 12 }} /> : null}
    {g.game === 'line3' ? <View testID="chat-game-board" style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, width: 268, alignSelf: 'center', marginVertical: 16 }}>
      {(s.cells ?? Array(9).fill(null)).map((v: number | null, i: number) => <Pressable key={i} accessibilityRole="button" accessibilityLabel={`Square ${i + 1}${v == null ? '' : v === 0 ? ', X' : ', O'}`} disabled={!turn || v != null} onPress={() => move(i)}
        style={{ width: 84, height: 84, borderRadius: 14, backgroundColor: CC.surface, borderWidth: 1, borderColor: CC.line, alignItems: 'center', justifyContent: 'center' }}><Text style={{ fontSize: 36, fontWeight: '800', color: CC.ink }}>{v == null ? '' : v === 0 ? 'X' : 'O'}</Text></Pressable>)}
      {g.status === 'done' && (s.winner || (s.cells ?? []).every((v: any) => v != null)) ? <Text style={[ct.h3, { width: '100%', textAlign: 'center' }]}>{outcome}</Text> : null}
    </View> : null}
    {g.game === 'four' ? <View style={{ marginVertical: 14, gap: 12 }}>
      <FourBoard key={g.id} cells={s.cells ?? []} turn={turn} onDrop={move} width={Math.min(win.width - 32, 420)} names={g.players.map(nameOf)} />
      <View style={{ flexDirection: 'row', justifyContent: 'space-between' }}>{[0, 1].map(i => <View key={i} style={{ flexDirection: i ? 'row-reverse' : 'row', alignItems: 'center', gap: 8, opacity: g.status === 'open' && g.turn !== g.players[i] ? 0.55 : 1 }}><Disc who={i} size={28} /><Text style={ct.small}>{nameOf(g.players[i])}</Text></View>)}</View>
      {g.status === 'done' ? <Text style={[ct.h3, { textAlign: 'center' }]}>{outcome}</Text> : null}
    </View> : null}
    <KindRematch g={g} me={me} navigation={navigation} start={open} />
    {g.game === 'guess' ? <View testID="chat-game-board" style={{ marginVertical: 12 }}>
      {s.hint ? <Text style={[ct.h3, { textAlign: 'center', marginBottom: 6 }]} accessibilityLiveRegion="polite">{s.hint === 'right' ? $t('app.chat.screens.ChatGames.found_it', 'Found: {n}').replace('{n}', String(s.answer ?? '')) : s.hint === 'higher' ? $t('app.chat.screens.ChatGames.go_higher', 'Go higher') : $t('app.chat.screens.ChatGames.go_lower', 'Go lower')}</Text> : null}
      <Text style={[ct.small, { textAlign: 'center' }]}>{(s.tries ?? []).length} {$t("app.chat.screens.ChatGames.tries", "tries")}{s.tries?.length ? `: ${s.tries.join(', ')}` : ''}</Text>
      {g.status === 'open' && g.mine ? <><CInput label={$t("app.chat.screens.ChatGames.your_guess_1_100", "Your guess (1–100)")} value={guess} onChangeText={t => setGuess(t.replace(/\D/g, '').slice(0, 3))} keyboardType="number-pad" /><CBtn title={$t("app.chat.screens.ChatGames.guess", "Guess")} disabled={!turn} onPress={() => { move(Number(guess)); setGuess(''); }} /></> : null}
    </View> : null}
    {g.game === 'chain' ? <View testID="chat-game-board" style={{ marginVertical: 12 }}>
      <Text style={[(s.words ?? []).length ? ct.h3 : ct.small, { marginBottom: 10 }]}>{(s.words ?? []).map((w: any) => w.w).join(', ') || $t('app.chat.screens.ChatGames.no_words', 'No words yet')}</Text>
      {g.status === 'open' ? <><CInput label={$t("app.chat.screens.ChatGames.next_word", "Next word")} value={word} onChangeText={setWord} maxLength={30} /><CBtn title={$t("app.chat.screens.ChatGames.add_word", "Add word")} disabled={!turn} onPress={() => { move(word.trim()); setWord(''); }} /></> : null}
    </View> : null}
    {g.status !== 'open' && g.mine && !isLight(g.game) && !(kindOn && g.game === 'line3' && s.winner) ? <CBtn title={$t('app.chat.screens.ChatGames.again', 'Play again')} onPress={again} style={{ marginTop: 12 }} /> : null}
  </View></CScreen>{toast}</View>;
}
export const ChatGamesList = withVault('ChatGamesList', ChatGamesListScreen);
/** Opened without its item (an old link): a plain sentence instead of an empty page. */
export const ChatGameRoom = withVault('ChatGameRoom', withParams(ChatGameRoomScreen, ['id'], 'Game'));
