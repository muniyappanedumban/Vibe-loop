// R164 Spotlight (tab vibeloop6): the most-watched short videos of the last days (GET /spotlight), never paid for. features.spotlight (strict OFF).
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { Header, LoadState, Screen } from '../components/UI';
import { T } from '../theme/tokens';
import { PostCard } from './Social';
import type { Post } from '../store/useSocial';

export const spotlightOn = (features: unknown) => (features as Record<string, unknown>)?.spotlight === true;

export function Spotlight({ navigation }: any) {
  const on = useConfig(s => spotlightOn(s.cfg.features));
  const [d, setD] = useState<{ items: Post[]; days: number } | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = () => { if (!online()) return; setBusy(true); setErr(null); call<any>('GET', '/spotlight').then(setD).catch(e => setErr(e?.message ?? 'Could not load')).finally(() => setBusy(false)); };
  useEffect(() => { if (on) load(); }, [on]);
  return <Screen onRefresh={on && online() ? async () => load() : undefined}>
    <Header title={$t("app.screens.Spotlight.title", "Spotlight")} sub={d ? `${$t("app.screens.Spotlight.sub", "Most-watched short videos")} · ${d.days} ${$t("app.screens.Spotlight.days", "days")}` : $t("app.screens.Spotlight.sub", "Most-watched short videos")} />
    {!on ? <Text style={T.small}>{$t("app.screens.Spotlight.off", "Spotlight isn't available right now.")}</Text>
      : <LoadState offline={!online()} loading={busy && !d} err={d ? null : err} onRetry={load} empty={d && !d.items.length ? $t("app.screens.Spotlight.empty", "No short videos to show yet.") : null} />}
    {on && d ? d.items.map(p => <PostCard key={p.id} p={p} navigation={navigation} />) : null}
  </Screen>;
}
