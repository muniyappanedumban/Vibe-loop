// Loop Battles (owner doc A/L3): two creators put one released Loop each side by side; people vote for 24 hours. Server: loop_battles.py.
// Totals only; no money. Switch: features.loopBattles (off).
import { t as $t } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import React, { useCallback, useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Chip, Header, LoadState, Screen, useToast } from '../components/UI';
import { call } from '../lib/api';
import { count } from '../lib/plural';

type Side = { postId: string; userId: string; handle: string; title: string; votes: number };
type Battle = { id: string; status: 'asked' | 'live' | 'ended'; endsAt: number | null; a: Side; b: Side; myVote: 'a' | 'b' | null; canVote: boolean; asked?: boolean };
type Data = { mine: Battle[]; live: Battle[]; myDrops: { postId: string; title: string }[] };
const left = (t: number) => { const m = Math.max(0, Math.ceil((t - Date.now()) / 60_000)); return m >= 60 ? `${Math.floor(m / 60)} h left` : `${m} min left`; };

export function LoopBattles({ navigation, route }: any) {
  const theirs: string | undefined = route?.params?.theirPostId; const [d, setD] = useState<Data | null>(null); const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const [bad, setBad] = useState<string | null>(null); const load = useCallback(() => { setBad(null); return call<Data>('GET', '/loop-battles').then(setD).catch(e => setBad(e.message)); }, []);
  usePulled(() => load());
  useEffect(() => { load(); }, [load]);
  const run = async (f: () => Promise<unknown>, said: string) => { if (busy) return; setBusy(true); try { await f(); show(said); await load(); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); } };
  const card = (b: Battle, own: boolean) => {
    const all = b.a.votes + b.b.votes;
    return <Card key={b.id} style={{ marginBottom: S.md }}>
      {(['a', 'b'] as const).map(k => <View key={k} style={{ flexDirection: 'row', alignItems: 'center', gap: 10, marginBottom: 8 }}>
        <View style={{ flex: 1 }}><Text style={{ fontWeight: '700', color: C.ink }} onPress={() => navigation.navigate('PostDetail', { id: b[k].postId })}>{b[k].title || b[k].handle}</Text><Text style={T.small}>{b[k].handle}{b.status === 'asked' ? '' : ` · ${count(b[k].votes, $t("app.screens.LoopBattles.vote_one", "vote"), $t("app.screens.LoopBattles.vote_other", "votes"))}${all ? ` (${Math.round((100 * b[k].votes) / all)}%)` : ''}`}</Text></View>
        {b.canVote ? <Btn small title={$t("app.screens.LoopBattles.vote", "Vote")} disabled={busy} onPress={() => run(() => call('POST', `/loop-battles/${b.id}/vote`, { choice: k }), 'Vote counted')} /> : b.myVote === k ? <Text style={T.small}>{$t("app.screens.LoopBattles.your_vote", "Your vote")}</Text> : null}
      </View>)}
      <Text style={T.small}>{b.status === 'ended' ? $t("app.screens.LoopBattles.ended", "Ended") : b.status === 'asked' ? (b.asked ? $t("app.screens.LoopBattles.they_ask", "They're asking you. It starts only if you say yes.") : $t("app.screens.LoopBattles.waiting", "Waiting for their answer")) : left(b.endsAt!)}</Text>
      {own ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 8 }}>
        {b.asked ? <Btn small title={$t("app.screens.LoopBattles.start", "Yes, start")} disabled={busy} onPress={() => run(() => call('POST', `/loop-battles/${b.id}/answer`, { accept: true }), 'The battle is on')} /> : null}
        <Btn small kind="ghost" title={b.asked ? $t("app.screens.LoopBattles.no_thanks", "No thanks") : $t("app.screens.LoopBattles.remove", "Remove battle")} disabled={busy} onPress={() => run(() => call('DELETE', `/loop-battles/${b.id}`), 'Removed')} /></View> : null}
    </Card>;
  };
  return <View style={{ flex: 1 }}><Screen onRefresh={load}>
    <Header title={$t("app.screens.LoopBattles.loop_battles", "Loop Battles")} sub={$t("app.screens.LoopBattles.sub", "Two creators, one vote each from everyone")} />
    {theirs && d ? <Card style={{ marginBottom: S.md }}><Text style={[T.h3, { marginBottom: 8 }]}>{$t("app.screens.LoopBattles.choose_yours", "Choose your Loop to put up")}</Text>
      {d.myDrops.length ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{d.myDrops.map(x => <Chip key={x.postId} label={x.title.slice(0, 40) || 'Post'} onPress={() => run(async () => { await call('POST', '/loop-battles', { postId: x.postId, theirPostId: theirs }); navigation.setParams({ theirPostId: undefined }); }, 'Asked. It starts if they say yes.')} />)}</View>
        : <Text style={T.small}>{$t("app.screens.LoopBattles.none_yet", "Link one of your public Drops to a released Loop first.")}</Text>}</Card> : null}
    {d?.mine.length ? <><Text style={[T.h3, { marginBottom: 8 }]}>{$t("app.screens.LoopBattles.yours", "Yours")}</Text>{d.mine.map(b => card(b, true))}</> : null}
    <Text style={[T.h3, { marginBottom: 8 }]}>{$t("app.screens.LoopBattles.live_now", "Live now")}</Text>
    {bad || !d ? <LoadState loading={!bad} err={bad} onRetry={load} /> : null}
    {d?.live.length ? d.live.map(b => card(b, false)) : d && !bad ? <Text style={T.small}>{$t("app.screens.LoopBattles.nothing", "No battles right now.")}</Text> : null}
  </Screen>{toast}</View>;
}
