// R72 slice 4: numbers about the person, for the person only (features.trustScore, features.vibeMeter; both OFF).
// Built with the recommended answers to the owner's questions: nobody else sees them, they rank nothing.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t, useConfig } from '../lib/config';
import { call, online } from '../lib/api';
import { Mo } from '../lib/motionKit';
import { Bar, Card } from './UI';
import { C, T } from '../theme/tokens';

function useMine<X>(on: boolean, path: string): [X | null, boolean] {
  const [d, setD] = useState<X | null>(null); const [waits, setWaits] = useState(on && online());
  useEffect(() => { let here = true; const ask = on && online(); setD(null); setWaits(ask); if (ask) call<X>('GET', path).then(r => { if (here) setD(r); }).catch(() => {}).finally(() => { if (here) setWaits(false); }); return () => { here = false; }; }, [on, path]);
  return on ? [d, waits] : [null, false];
}

type Trust = { score: number; parts: { age: number; verified: number; standing: number }; max: { age: number; verified: number; standing: number } };
export function TrustScoreCard() {
  const on = useConfig(c => (c.cfg.features as any).trustScore === true); const [d] = useMine<Trust>(on, '/me/trust-score');
  if (!d) return null;
  return <Card style={{ marginTop: 12 }}>
    <Text style={T.h3}>{$t("app.components.OwnScores.trust_title", "Your trust score")} · {d.score}/100</Text>
    <Mo motionKey="both.r72_shared_trust_score_arc" style={{ marginVertical: 8 }}><Bar pct={d.score} /></Mo>
    <Text style={T.small}>{$t("app.components.OwnScores.trust_parts", "Account age")} {d.parts.age}/{d.max.age} · {$t("app.components.OwnScores.trust_verified", "Verified")} {d.parts.verified}/{d.max.verified} · {$t("app.components.OwnScores.trust_standing", "Standing")} {d.parts.standing}/{d.max.standing}</Text>
    <Text style={[T.tiny, { marginTop: 4 }]}>{$t("app.components.OwnScores.trust_only_you", "Only you see this. It changes nothing about who sees your posts.")}</Text>
  </Card>;
}

type Vibe = { day: string; score: number; counts: { drops: number; moods: number; comments: number } };
/** Its place is kept while the number is on its way: it pushed the whole Moods page down when it came. */
export function VibeMeterCard() {
  const on = useConfig(c => (c.cfg.features as any).vibeMeter === true); const [d, waits] = useMine<Vibe>(on, '/me/vibe-score');
  if (!d && !waits) return null;
  return <View style={{ marginBottom: 14 }}>
    <Text style={{ fontWeight: '700', color: C.ink }}>{$t("app.components.OwnScores.vibe_title", "Today's vibe")}{d ? ` · ${d.score}` : ''}</Text>
    <Mo motionKey="glow.r72_squad_moods_hoods_vibe_meter_needle" style={{ marginVertical: 6 }}><Bar pct={d?.score ?? 0} /></Mo>
    <Text style={T.tiny}>{!d ? ' ' : <>{d.counts.drops} {$t("app.components.OwnScores.vibe_drops", "Drops")} · {d.counts.moods} {$t("app.components.OwnScores.vibe_moods", "Moods")} · {d.counts.comments} {$t("app.components.OwnScores.vibe_comments", "comments")} · {$t("app.components.OwnScores.vibe_only_you", "only you see this")}</>}</Text>
  </View>;
}
