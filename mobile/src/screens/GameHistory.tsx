// R78: my own match history (features.gameHistory, OFF). Server: game_history.py. Nobody else sees it, and it doesn't say who the others were.
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Header, LoadState, Row, Screen, Section, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { t as $t, useConfig } from '../lib/config';
import { nextStep } from '../lib/nextStep';
import { call, online } from '../lib/api';
import { useGet } from '../lib/useGet';
import { matchLine, type History } from '../lib/gameHistory';
import { dateTime } from '../lib/locale';

const when = (t: number) => dateTime(new Date(t), { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
export function GameHistory() {
  const on = useConfig(s => (s.cfg.features as Record<string, unknown>).gameHistory === true) && online(); const { d, setD, err, load } = useGet<History>(on ? '/me/games/history' : null);
  const { toast, show } = useToast(); const [sure, setSure] = useState(false); const [busy, setBusy] = useState(false); const title = $t("app.screens.GameHistory.title", "My games");
  if (!on) return <Screen><Header title={title} /><OffNote text={$t("app.screens.GameHistory.off", "This isn't switched on right now.")} of={['gameHistory']} /></Screen>;
  const forget = () => { setBusy(true); call('DELETE', '/me/games/history').then(() => { setD({ games: [], last: [] }); setSure(false); }).catch(e => show(e.message, 'err')).finally(() => setBusy(false)); };
  return <View style={{ flex: 1 }}><Screen onRefresh={load}><Header title={title} sub={$t("app.screens.GameHistory.only_you", "Only you can see this.")} />
    {!d || !d.last.length ? <LoadState loading={!d && !err} err={err} onRetry={load} empty={d ? $t("app.screens.GameHistory.none", "Games you play with others show here.") : null} {...nextStep({ route: 'GamesHub', title: $t('app.next.games', 'Play a game') })} /> : <>
      <Card>{d.games.map(g => <Row key={g.game} icon="star" title={g.name} sub={`${g.won} won of ${g.played}${g.drawn ? `, ${g.drawn} drawn` : ''}`} />)}</Card>
      <Section title={$t("app.screens.GameHistory.last", "Last games")}><Card>{d.last.map((m, i) => <Row key={`${m.at}${i}`} title={matchLine(m)} sub={when(m.at)} />)}</Card></Section>
      <View style={{ marginTop: S.md }}>{sure ? <><Text style={T.small}>{$t("app.screens.GameHistory.sure", "This can't be undone.")}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: S.sm }}><Btn small kind="danger" disabled={busy} title={$t("app.screens.GameHistory.delete", "Delete my history")} onPress={forget} /><Btn small kind="ghost" title={$t("app.screens.GameHistory.keep", "Keep it")} onPress={() => setSure(false)} /></View></>
        : <Btn small kind="ghost" title={$t("app.screens.GameHistory.delete", "Delete my history")} onPress={() => setSure(true)} />}</View></>}
  </Screen>{toast}</View>;
}
