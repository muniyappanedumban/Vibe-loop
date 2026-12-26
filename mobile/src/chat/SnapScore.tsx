// R164 snap score (tab vibeloop6), features.snapScore (strict OFF): Zaps sent and received. Adults only; hidden unless the person picks who sees it.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { CChip, ct } from './ui';
import { S } from '../theme/tokens';
import { num } from '../lib/locale';

const useOn = () => useConfig(s => (s.cfg.features as any).snapScore === true);
type Who = 'nobody' | 'friends' | 'everyone';
/** Someone's score in their chat's info: shown only when the server says I may see it (404 = nothing shown). */
export function TheirSnapScore({ uid }: { uid?: string }) {
  const on = useOn(); const [n, setN] = useState<number | null>(null);
  useEffect(() => { setN(null); if (on && uid && online()) call<{ score: number }>('GET', `/users/${encodeURIComponent(uid)}/snap-score`).then(r => setN(r.score)).catch(() => {}); }, [on, uid]);
  if (!on || n === null) return null;
  return <Text style={[ct.small, { marginBottom: S.sm }]}>{$t("app.chat.SnapScore.their", "Zap count")}: {num(n, 3)}</Text>;
}
/** My own score and who may see it, in Hush privacy. */
export function MySnapScore({ uid }: { uid?: string | null }) {
  const on = useOn(); const [d, setD] = useState<{ score: number; who: Who } | null>(null); const [err, setErr] = useState<string | null>(null);
  useEffect(() => { if (on && uid && online()) call<{ score: number; who: Who }>('GET', `/users/${encodeURIComponent(uid)}/snap-score`).then(setD).catch(e => setErr(e?.status === 404 ? null : e.message)); }, [on, uid]);
  if (!on || !d) return err ? <Text style={ct.small}>{err}</Text> : null;
  const pick = (who: Who) => call<{ who: Who }>('PUT', '/me/snap-score', { who }).then(r => setD(x => (x ? { ...x, who: r.who } : x))).catch(e => setErr(e.message));
  const names: Record<Who, string> = { nobody: $t("app.chat.SnapScore.nobody", "Only me"), friends: $t("app.chat.SnapScore.friends", "Squad"), everyone: $t("app.chat.SnapScore.everyone", "Everyone") };
  return <View style={{ marginVertical: S.sm }}>
    <Text style={ct.h3}>{$t("app.chat.SnapScore.mine", "Your Zap count")}: {num(d.score, 3)}</Text>
    <Text style={ct.small}>{$t("app.chat.SnapScore.how", "Zaps you sent and got. Who can see it:")}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6 }}>{(['nobody', 'friends', 'everyone'] as Who[]).map(w => <CChip key={w} label={names[w]} active={d.who === w} onPress={() => pick(w)} />)}</View>
    {err ? <Text style={ct.small}>{err}</Text> : null}
  </View>;
}
