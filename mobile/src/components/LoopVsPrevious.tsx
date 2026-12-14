// Glow gap L1617 (features.loopCompare, OFF; server backend/app/loop_learning.py GET /loops/{lid}/vs-previous): this Loop next to the
// creator's previous one, the same numbers for both. The server answers only the Loop's creator; counts only, never who reacted.
// Shows nothing while off, offline, or when the server says no.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t, useConfig } from '../lib/config';
import { call, online } from '../lib/api';
import { Card } from './UI';
import { S, T } from '../theme/tokens';

type Side = { id: string; title: string; score: number | null; minScore: number; counted: number; kinds: Record<'share' | 'forme' | 'work' | 'skip', number> };
type Got = { loop: Side; previous: Side | null; scoreChange?: number | null; note?: string };

const score = (s: Side) => (s.score === null ? $t("app.components.LoopVsPrevious.no_score", "no score yet") : String(s.score));

export function LoopVsPrevious({ lid }: { lid?: string }) {
  const ok = useConfig(c => (c.cfg.features as any)?.loopCompare === true); const [d, setD] = useState<Got | null>(null);
  useEffect(() => { setD(null); if (ok && lid && online()) call<Got>('GET', `/loops/${lid}/vs-previous`).then(setD).catch(() => {}); }, [ok, lid]);
  if (!ok || !d) return null;
  const p = d.previous;
  const row = (label: string, a: string | number, b: string | number) => <View key={label} style={{ flexDirection: 'row', paddingVertical: S.xs }}>
    <Text style={[T.small, { flex: 2 }]}>{label}</Text><Text style={[T.body, { flex: 1, fontWeight: '700' }]}>{a}</Text><Text style={[T.body, { flex: 1 }]}>{b}</Text></View>;
  return <Card style={{ marginTop: S.md }}>
    <Text style={T.h3}>{$t("app.components.LoopVsPrevious.title", "Compared with your last Loop")}</Text>
    {!p ? <Text style={[T.small, { marginTop: S.xs }]}>{$t("app.components.LoopVsPrevious.first", "This is your first Loop: there is nothing to compare it with yet.")}</Text> : <>
      <Text style={[T.small, { marginTop: S.xs }]} numberOfLines={1}>{$t("app.components.LoopVsPrevious.last", "Last Loop: {title}").replace('{title}', p.title)}</Text>
      {row('', $t("app.components.LoopVsPrevious.this", "This one"), $t("app.components.LoopVsPrevious.before", "Last one"))}
      {row($t("app.components.LoopVsPrevious.score", "Loop Score"), score(d.loop), score(p))}
      {row($t("app.components.LoopVsPrevious.counted", "Reactions counted"), d.loop.counted, p.counted)}
      {row($t("app.components.LoopVsPrevious.share", "Would share"), d.loop.kinds.share, p.kinds.share)}
      {row($t("app.components.LoopVsPrevious.forme", "For me"), d.loop.kinds.forme, p.kinds.forme)}
      {row($t("app.components.LoopVsPrevious.work", "Needs work"), d.loop.kinds.work, p.kinds.work)}
      {row($t("app.components.LoopVsPrevious.skip", "Skip"), d.loop.kinds.skip, p.kinds.skip)}
    </>}
  </Card>;
}
