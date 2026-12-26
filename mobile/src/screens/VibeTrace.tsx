// R167-07 VibeTrace (tab vibeloop7): my own moments in one private timeline (GET /me/vibe-trace). features.vibeTrace (strict OFF) and my own off, asked by the server.
import { niceDay } from '../lib/niceDay';
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { Mo } from '../lib/motionKit';
import { Header, LoadState, Row, Screen } from '../components/UI';
import { MoreButton, useLater } from '../components/ShowMore';
import { onlyNew } from '../lib/nextPart';
import { S, T } from '../theme/tokens';
import { byDay, vibeTraceOn } from '../lib/vibeModules';

type Item = { kind: 'drop' | 'echo' | 'capsule'; id: string; at: number; text?: string; postId?: string; archived?: boolean; sealed?: boolean };

export function VibeTrace({ navigation }: any) {
  const on = useConfig(s => vibeTraceOn(s.cfg.features));
  const [first, setFirst] = useState<{ items: Item[] } | null>(null); const later = useLater('/me/vibe-trace', first); const d = first ? [...first.items, ...onlyNew(first.items, later.answers.flatMap(r => r.items as Item[]), x => x.kind + x.id)] : null; const [err, setErr] = useState<string | null>(null);
  const load = () => { if (!online()) return; setErr(null); call<{ items: Item[] }>('GET', '/me/vibe-trace').then(setFirst).catch(e => setErr(e?.message ?? 'Could not load')); };
  useEffect(() => { if (on) load(); }, [on]);
  const label = (x: Item) => x.kind === 'drop' ? (x.archived ? $t("app.screens.VibeTrace.archived_drop", "Archived Drop") : $t("app.screens.VibeTrace.drop", "Drop")) : x.kind === 'echo' ? $t("app.screens.VibeTrace.echo", "Echo") : $t("app.screens.VibeTrace.capsule", "Time Capsule");
  return <Screen onRefresh={on && online() ? async () => load() : undefined}>
    <Header title={$t("app.screens.VibeTrace.title", "Trace")} sub={$t("app.screens.VibeTrace.sub", "Your moments, only for you")} />
    {!on ? <Text style={T.small}>{$t("app.screens.VibeTrace.off", "Trace isn't available right now.")}</Text>
      : <LoadState offline={!online()} loading={!d && !err} err={d ? null : err} onRetry={load} empty={d && !d.length ? $t("app.screens.VibeTrace.empty", "Nothing here yet.") : null} />}
    {on && d ? byDay(d).map(g => <Mo key={g.day} motionKey="glow.interest_chips" trigger={g.items.length}>
      <Text style={[T.tiny, { marginTop: S.md }]}>{niceDay(g.day)}</Text>
      {g.items.map(x => <Row key={x.kind + x.id} icon={x.kind === 'echo' ? 'bell' : 'library'} title={label(x)} sub={x.text ?? ''} onPress={x.kind === 'drop' ? () => navigation.navigate('PostDetail', { id: x.id }) : x.postId ? () => navigation.navigate('PostDetail', { id: x.postId }) : undefined} />)}
    </Mo>) : null}
    {on && d ? <MoreButton of={later} /> : null}
  </Screen>;
}
