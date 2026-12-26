// After a game in a chat (play-kind-rematch, OFF): lost several times in a row, it offers a game that is played together. Who won stays on this phone.
import React, { useEffect } from 'react';
import { t as $t } from '../../lib/config';
import type { ChatGame } from '../../lib/chatGames';
import { lostInRow } from '../lib/core';
import { gameEnded, useHandy, useHandyStore } from '../store';
import { Strip } from './Strip';

const K = 'app.handy.live.';
export function KindRematch({ g, me, start, navigation }: { g: ChatGame; me: string | null; start: (game: ChatGame['game']) => unknown; navigation: any }) {
  const on = useHandy('play-kind-rematch'), all = useHandyStore(s => s.games[g.convId]), done = g.game === 'line3' && g.status === 'done' && !!me && g.players.includes(me) && !!g.state?.winner, won = done && g.state.winner === me;
  useEffect(() => { if (on && done) gameEnded(g.convId, g.id, won); }, [on, done, g.id]); if (!on || !done || !all) return null;
  const q = all.map(x => x.won), mine = lostInRow(q), theirs = lostInRow(q.map(x => !x)), k = Math.max(mine, theirs), again = { label: $t(K + 'again', 'Play again'), on: () => start('line3') };
  if (k < 2) return <Strip key="again" id="play-kind-rematch" side="hush" icon="undo" navigation={navigation} big={$t(K + 'rematch', 'Another round?')} acts={[{ ...again, main: true }]} />;
  return <Strip key="kind" id="play-kind-rematch" side="hush" icon="heart" navigation={navigation} big={k > 2 ? $t(K + 'together', 'Play one together?') : $t(K + 'lighter', 'Something lighter now?')} sub={(mine ? $t(K + 'lost_me', 'You lost {n} times in a row. In these two nobody plays against the other.') : $t(K + 'lost_them', 'They lost {n} times in a row. In these two nobody plays against the other.')).replace('{n}', String(k))}
    acts={[{ label: $t(K + 'game_chain', 'Word Chain'), main: true, on: () => start('chain') }, { label: $t(K + 'game_guess', 'Number Hunch'), on: () => start('guess') }, again]} />;
}
