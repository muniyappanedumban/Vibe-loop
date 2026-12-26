// R167-15 VibeFlow (tab vibeloop7): a guided journey, one step per Glow interest (GET /vibe-flow, POST /vibe-flow/{step}/done, DELETE /vibe-flow).
// features.vibeFlow (strict OFF) and my own off, asked by the server. The Drops pass the feed's own visibility rules.
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { nextStep as goNext } from '../lib/nextStep';
import { Mo } from '../lib/motionKit';
import { Btn, Header, LoadState, Screen } from '../components/UI';
import { S, T } from '../theme/tokens';
import { PostCard } from './Social';
import type { Post } from '../store/useSocial';
import { nextStep, vibeFlowOn } from '../lib/vibeModules';

type Step = { id: string; title: string; done: boolean; items: Post[] };

export function VibeFlow({ navigation }: any) {
  const on = useConfig(s => vibeFlowOn(s.cfg.features));
  const [d, setD] = useState<Step[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { if (!online()) return; setErr(null); call<{ steps: Step[] }>('GET', '/vibe-flow').then(r => setD(r.steps)).catch(e => setErr(e?.message ?? 'Could not load')); };
  useEffect(() => { if (on) load(); }, [on]);
  const step = d ? nextStep(d) : null;
  const done = () => step && call('POST', `/vibe-flow/${encodeURIComponent(step.id)}/done`).then(load).catch(e => setErr(e?.message ?? 'Could not save'));
  const again = () => call('DELETE', '/vibe-flow').then(load).catch(e => setErr(e?.message ?? 'Could not restart'));
  return <Screen onRefresh={on && online() ? async () => load() : undefined}>
    <Header title={$t("app.screens.VibeFlow.title", "Flow")} sub={$t("app.screens.VibeFlow.sub", "A journey through your interests")} />
    {!on ? <Text style={T.small}>{$t("app.screens.VibeFlow.off", "Flow isn't available right now.")}</Text>
      : <LoadState offline={!online()} loading={!d && !err} err={d ? null : err} onRetry={load} empty={d && !d.length ? $t("app.screens.VibeFlow.empty", "Pick some interests to start.") : null} {...goNext({ route: 'FeedPrefs', title: $t('app.next.interests', 'Choose interests') })} />}
    {on && d && d.length && !step ? <><Text style={[T.small, { marginTop: S.md }]}>{$t("app.screens.VibeFlow.all_done", "You've seen every step.")}</Text><Btn title={$t("app.screens.VibeFlow.again", "Start again")} onPress={again} style={{ marginTop: S.sm }} /></> : null}
    {on && step ? <Mo motionKey="glow.interest_chips" trigger={step.id}>
      <Text style={[T.h3, { marginTop: S.md }]}>{step.title}</Text>
      {step.items.map(p => <PostCard key={p.id} p={p} navigation={navigation} />)}
      <Btn title={$t("app.screens.VibeFlow.next", "Next step")} onPress={done} style={{ marginTop: S.sm }} />
    </Mo> : null}
  </Screen>;
}
