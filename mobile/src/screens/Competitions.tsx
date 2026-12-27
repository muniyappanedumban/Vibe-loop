// R78 competitions (features.competitions, OFF) and the Gaming Passport (features.gamingPassport, OFF). Server: competitions.py.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, Chip, Field, Header, LoadState, Row, Screen, Section, useToast } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { withParams } from '../components/RouteGuard';
import { t as $t, useConfig } from '../lib/config';
import { call, online } from '../lib/api';
import { onEvent } from '../lib/realtime';
import { useGet } from '../lib/useGet';
import { badgeName, byRound, COMP_STATUS, GAME, GAME_SCREEN, matchWords, myMatch, roundName, type Comp, type CompFull } from '../lib/competitions';
import { dateTime } from '../lib/locale';

const useOn = (k: 'competitions' | 'gamingPassport' | 'gameRewards' | 'internships') => useConfig(s => (s.cfg.features as Record<string, unknown>)[k] === true) && online();
const when = (t: number) => dateTime(new Date(t), { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
const Off = ({ title, of }: { title: string; of?: string[] }) => <Screen><Header title={title} /><OffNote text={$t("app.screens.Competitions.off", "This isn't switched on right now.")} of={of} /></Screen>;

export function Competitions({ navigation }: any) {
  const on = useOn('competitions'), pass = useOn('gamingPassport'), prizes = useOn('gameRewards'), jobs = useOn('internships'); const { d, err, load } = useGet<{ items: Comp[] }>(on ? '/competitions' : null); const title = $t("app.screens.Competitions.title", "Competitions");
  if (!on && !pass && !prizes && !jobs) return <Off title={title} of={['competitions']} />;
  return <Screen onRefresh={load}><Header title={title} />
    {pass || prizes || jobs ? <Card style={{ marginBottom: S.md }}>
      {pass ? <Row icon="star" title={$t("app.screens.Competitions.passport", "Gaming Passport")} onPress={() => navigation.navigate('GamePassport')} /> : null}
      {prizes ? <Row icon="gift" title={$t("app.screens.Competitions.prizes", "My prizes")} onPress={() => navigation.navigate('GamePrizes')} /> : null}
      {jobs ? <Row icon="book" title={$t("app.screens.Competitions.internships", "Internships")} onPress={() => navigation.navigate('Internships')} /> : null}</Card> : null}
    {d?.items.map(c => <Card key={c.id} style={{ marginBottom: S.sm }} onPress={() => navigation.navigate('CompetitionView', { id: c.id })}>
      <Text style={T.h3}>{c.title}</Text><Text style={T.small}>{[GAME[c.game] ?? c.game, COMP_STATUS[c.status], `${c.entries} of ${c.entryMax} entered`, c.status === 'open' && c.startsAt ? when(c.startsAt) : ''].filter(Boolean).join(' · ')}</Text></Card>)}
    {on && !d?.items.length ? <LoadState loading={!d && !err} err={err} onRetry={load} empty={d ? $t("app.screens.Competitions.none", "No competitions right now.") : null} /> : null}</Screen>;
}

export const CompetitionView = withParams(CompetitionScreen, ['id'], 'Competition');
function CompetitionScreen({ navigation, route }: any) {
  const on = useOn('competitions'); const base = `/competitions/${encodeURIComponent(route.params.id)}`; const { d: c, err, load } = useGet<CompFull>(on ? base : null); const { toast, show } = useToast(); const [busy, setBusy] = useState(false); const [team, setTeam] = useState('');
  useEffect(() => { const off = onEvent('game.updated', () => { load(); }); const back = navigation.addListener('focus', load); return () => { off(); back(); }; }, [load, navigation]);   // a finished match moves the table on
  const run = async (method: string, path: string, body?: object) => { if (busy) return; setBusy(true); try { await call(method, base + path, body); await load(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const title = $t("app.screens.Competitions.one", "Competition"); if (!on) return <Off title={title} of={['competitions']} />; if (!c) return <Screen><Header title={title} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  const mine = myMatch(c), rounds = byRound(c.matches), full = c.entries >= c.entryMax;
  return <View style={{ flex: 1 }}><Screen onRefresh={load}><Header title={c.title} sub={[GAME[c.game] ?? c.game, COMP_STATUS[c.status]].join(' · ')} />
    <Card><Text style={T.body}>{`${c.entries} of ${c.entryMax} entered`}</Text>{c.startsAt ? <Text style={T.small}>{when(c.startsAt)}</Text> : null}
      {c.kind === 'team' ? <Text style={T.small}>{`Teams of ${c.teamMin} to ${c.teamMax}. The captain plays.`}</Text> : null}
      <Text style={[T.small, { marginTop: 4 }]}>{$t("app.screens.Competitions.rules", "One loss and you're out. A draw is played again. You have 7 days for each match. Entering is free.")}</Text>
      {c.in ? <Text style={[T.body, { marginTop: S.sm }]}>{`You're in as ${c.myName}`}</Text> : null}
      {c.status === 'open' ? c.in ? <Btn small kind="ghost" title={$t("app.screens.Competitions.leave", "Leave")} disabled={busy} onPress={() => run('DELETE', '/entries/mine')} />
        : full ? <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.Competitions.full", "All places are taken.")}</Text>
        : <View style={{ marginTop: S.sm }}>{c.kind === 'team' ? <Field label={$t("app.screens.Competitions.team", "New team's name")} value={team} onChangeText={setTeam} maxLength={60} /> : null}
          <Btn title={c.kind === 'team' ? 'Start a team' : 'Enter'} disabled={busy || (c.kind === 'team' && team.trim().length < 2)} onPress={() => run('POST', '/entries', c.kind === 'team' ? { name: team.trim() } : {})} /></View> : null}
      {mine && GAME_SCREEN[c.game] ? <Btn title={`Play ${mine.other}`} style={{ marginTop: S.sm }} onPress={() => navigation.navigate(GAME_SCREEN[c.game], { gameId: mine.id, other: mine.other })} /> : null}</Card>
    {c.teams.length ? <Section title={$t("app.screens.Competitions.teams", "Teams")}><Card>{c.teams.map(x => <Row key={x.id} icon="users" title={x.name} sub={`${x.members} of ${c.teamMax}`}
      right={!c.in && x.members < c.teamMax ? <Chip label={$t("app.screens.Competitions.join", "Join")} onPress={() => run('POST', `/entries/${encodeURIComponent(x.id)}/join`)} /> : undefined} />)}</Card></Section> : null}
    {rounds.map(([r, ms]) => <Section key={r} title={roundName(r, rounds.length)}><Card>{ms.map(m => <Row key={m.id} title={m.a || m.b ? [m.a, m.b].filter(Boolean).join(' and ') : 'Not decided yet'} sub={matchWords(m)} />)}</Card></Section>)}
  </Screen>{toast}</View>;
}

type Pass = { badges: { code: string; ref: string; at: number }[]; competitions: { finished: number; won: number }; visibility?: 'public' | 'friends' | 'private' };
const WHO = [['public', 'Everyone'], ['friends', 'Friends'], ['private', 'Only me']] as const;
/** Mine, or somebody's who shows it to me (route.params.id). */
export function GamePassport({ route }: any) {
  const on = useOn('gamingPassport'); const id: string | undefined = route?.params?.id; const { d, setD, err, load } = useGet<Pass>(on ? (id ? `/users/${encodeURIComponent(id)}/passport` : '/me/passport') : null); const { toast, show } = useToast(); const title = $t("app.screens.Competitions.passport", "Gaming Passport");
  if (!on) return <Off title={title} of={['gamingPassport']} />;
  const see = (visibility: Pass['visibility']) => call('PUT', '/me/passport', { visibility }).then(() => setD(x => (x ? { ...x, visibility } : x))).catch(e => show(e.message, 'err'));
  return <View style={{ flex: 1 }}><Screen onRefresh={load}><Header title={title} />{!d ? <LoadState loading={!err} err={err} onRetry={load} /> : <>
    <Card><Text style={T.h3}>{`${d.competitions.won} won, ${d.competitions.finished} played`}</Text>
      {d.badges.map(b => <Row key={b.code + b.ref + b.at} icon="star" title={badgeName(b.code)} sub={when(b.at)} />)}{!d.badges.length ? <Text style={T.small}>{$t("app.screens.Competitions.no_badges", "Badges from competitions show here.")}</Text> : null}</Card>
    {!id ? <Section title={$t("app.screens.Competitions.who", "Who can see it")}><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{WHO.map(([k, l]) => <Chip key={k} label={l} active={d.visibility === k} onPress={() => see(k)} />)}</View></Section> : null}</>}</Screen>{toast}</View>;
}
/** On a profile: a row only when that person shows their passport to me. */
export function PassportRow({ id, navigation }: { id: string; navigation: any }) {
  const on = useOn('gamingPassport'); const { d } = useGet<Pass>(on ? `/users/${encodeURIComponent(id)}/passport` : null);
  return d?.badges.length ? <Row icon="star" title={$t("app.screens.Competitions.passport", "Gaming Passport")} sub={`${d.competitions.won} won, ${d.competitions.finished} played`} onPress={() => navigation.navigate('GamePassport', { id })} /> : null;
}
