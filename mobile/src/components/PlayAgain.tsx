// After a two-phone game: play the same person again. Both have to ask (POST /games/{id}/again).
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn } from './UI';
import { call } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { t as $t } from '../lib/config';

type Done = { id: string; status: string; players: string[]; convId?: string | null; again?: string | null };
export function PlayAgain({ g, other, navigation, route }: { g: Done | null; other: string; navigation: any; route: any }) {
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  if (!g || g.status === 'open' || g.players.length < 2 || /^(comp|solo):/.test(g.convId ?? '')) return null;
  const ask = async () => { setBusy(true); setMsg(null); const who = scope();
    try { const n = await call<{ id: string }>('POST', `/games/${encodeURIComponent(g.id)}/again`); if (same(who)) navigation.replace(route.name, { ...route.params, gameId: n.id }); }
    catch (e: any) { if (same(who)) setMsg(e?.message ?? 'Could not start'); } finally { setBusy(false); } };
  return <View style={{ marginVertical: S.sm }}>{g.again ? <Text style={T.small} accessibilityLiveRegion="polite">{`${other} wants to play again.`}</Text> : null}
    <Btn small title={$t("app.components.PlayAgain.again", "Play again")} disabled={busy} onPress={ask} />
    {msg ? <Text accessibilityRole="alert" style={T.small}>{msg}</Text> : null}</View>;
}
