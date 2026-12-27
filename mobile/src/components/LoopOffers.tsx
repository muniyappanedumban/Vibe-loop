// Offers of temporary access to a Loop. The person isn't in the Loop yet, so they answer here (features.loopExtras, OFF).
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card, useToast } from './UI';
import { t as $t, useConfig } from '../lib/config';
import { call, online } from '../lib/api';
import { useGet } from '../lib/useGet';

type Offer = { id: string; title: string; hours: number; from: { handle: string; name: string } };
export const useLoopExtras = () => useConfig(s => s.cfg.features.loopExtras === true) && online();
export function LoopOffers({ only, onJoin }: { only?: string; onJoin: (id: string) => void }) {
  const on = useLoopExtras(); const { d, err, load } = useGet<{ items: Offer[] }>(on ? '/me/loop-offers' : null); const { toast, show } = useToast(); const [busy, setBusy] = useState(false);
  const answer = async (o: Offer, yes: boolean) => {
    setBusy(true);
    try { await call('POST', `/loops/${encodeURIComponent(o.id)}/gift/${yes ? 'accept' : 'decline'}`); await load(); if (yes) onJoin(o.id); } catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  const items = (d?.items ?? []).filter(o => !only || o.id === only); if (!items.length && !err) return null;
  return <View>{err ? <Card style={{ marginTop: S.md }}><Text style={T.small}>{err}</Text><Btn small kind="ghost" title={$t("app.components.LoopOffers.retry", "Try again")} onPress={load} /></Card> : null}
    {items.map(o => <Card key={o.id} style={{ marginTop: S.md }}>
      <Text style={T.h3}>{o.title}</Text>
      <Text style={[T.small, { marginVertical: S.sm }]}>{`${o.from.name} (${o.from.handle}) offers you access for ${o.hours} hours, counted from when you accept.`}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}><Btn small title={$t("app.components.LoopOffers.accept", "Accept")} disabled={busy} onPress={() => answer(o, true)} />
        <Btn small kind="ghost" title={$t("app.components.LoopOffers.no", "No thanks")} disabled={busy} onPress={() => answer(o, false)} /></View></Card>)}{toast}</View>;
}
