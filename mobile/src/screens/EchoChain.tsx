// R167-09 VibeEcho (tab vibeloop7): an Echo with the Echoes it answers and the replies under it (GET /echoes/{id}/chain). Replying is POST /echoes/{id}/replies
// with an uploaded voice clip, the same as any Echo. features.vibeEcho (strict OFF) and my own off, asked by the server.
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { Mo } from '../lib/motionKit';
import { Header, LoadState, Row, Screen } from '../components/UI';
import { S, T } from '../theme/tokens';
import { vibeEchoOn } from '../lib/vibeModules';

type Echo = { id: string; postId: string; user: { name: string } | null; durationSec: number; at: number };
type Chain = { echo: Echo; answers: Echo[]; replies: Echo[] };

export function EchoChain({ route, navigation }: any) {
  const on = useConfig(s => vibeEchoOn(s.cfg.features)); const id: string | undefined = route?.params?.id;
  const [d, setD] = useState<Chain | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { if (!online() || !id) return; setErr(null); call<Chain>('GET', `/echoes/${encodeURIComponent(id)}/chain`).then(setD).catch(e => setErr(e?.message ?? 'Could not load')); };
  useEffect(() => { if (on) load(); }, [on, id]);
  const row = (e: Echo) => <Row key={e.id} icon="mic" title={e.user?.name ?? $t("app.screens.EchoChain.someone", "Someone")} sub={`${e.durationSec}s`} onPress={() => navigation.push('EchoChain', { id: e.id })} />;
  return <Screen onRefresh={on && online() ? async () => load() : undefined}>
    <Header title={$t("app.screens.EchoChain.title", "Echo chain")} sub={$t("app.screens.EchoChain.sub", "Voice reactions that answer each other")} />
    {!on ? <Text style={T.small}>{$t("app.screens.EchoChain.off", "Echo chains aren't available right now.")}</Text> : <LoadState offline={!online()} loading={!d && !err} err={d ? null : err} onRetry={load} />}
    {on && d ? <Mo motionKey="glow.interest_chips" trigger={d.replies.length}>
      {d.answers.map(row)}
      <Text style={[T.tiny, { marginTop: S.sm }]}>{$t("app.screens.EchoChain.this", "This Echo")}</Text>{row(d.echo)}
      <Text style={[T.tiny, { marginTop: S.sm }]}>{$t("app.screens.EchoChain.replies", "Replies")}</Text>{d.replies.length ? d.replies.map(row) : <Text style={[T.small, { marginTop: S.xs }]}>{$t("app.screens.EchoChain.no_replies", "No replies yet. Answer this Echo with your own.")}</Text>}
    </Mo> : null}
  </Screen>;
}
