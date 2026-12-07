// R78 knowledge and logic rounds inside games (features.gameRounds, OFF; server backend/app/game_rounds.py): after a game, one short
// question (general knowledge, maths, reasoning) for a bonus. The answer is never on the phone: the server checks it, once, within 20 s.
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Btn, Card } from './UI';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';

type Q = { roundId: string; kind: string; question: string; options: string[]; seconds: number };
type A = { correct: boolean; late: boolean; bonus: number };

export function GameRound({ game, level = 5 }: { game: string; level?: number }) {
  const on = useConfig(c => (c.cfg.features as any)?.chatGames === true && (c.cfg.features as any)?.gameRounds === true);
  const [q, setQ] = useState<Q | null>(null); const [a, setA] = useState<A | null>(null); const [picked, setPicked] = useState<number | null>(null); const [left, setLeft] = useState(0); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { if (!q || a || left <= 0) return; const t = setTimeout(() => setLeft(l => l - 1), 1000); return () => clearTimeout(t); }, [q, a, left]);
  if (!on) return null;
  const draw = () => { setMsg(null); setA(null); setPicked(null); if (!online()) return setMsg($t("app.components.GameRound.offline", "You're offline"));
    call<Q>('POST', '/games/rounds/draw', { game, level }).then(r => { setQ(r); setLeft(r.seconds); }).catch((e: any) => setMsg(e?.message ?? 'No question right now')); };
  const pick = (i: number) => { if (!q) return; setPicked(i); call<A>('POST', `/games/rounds/${encodeURIComponent(q.roundId)}/answer`, { pick: i }).then(setA).catch((e: any) => setMsg(e?.message ?? 'Could not send')); };
  if (!q) return <View style={{ marginVertical: S.sm }}><Btn small kind="ghost" title={$t("app.components.GameRound.bonus", "Bonus question")} onPress={draw} />
    {msg ? <Text style={T.small} accessibilityRole="alert">{msg}</Text> : null}</View>;
  return <Card style={{ marginVertical: S.sm }}>
    <Text style={T.small}>{a ? '' : `${left} s`}</Text>
    <Text style={T.h3} accessibilityRole="header">{q.question}</Text>
    {q.options.map((o, i) => <Btn key={i} small kind={a && a.correct && i === picked ? 'lime' : 'ghost'} title={o} disabled={!!a} onPress={() => pick(i)} style={{ marginTop: 6 }} />)}
    {a ? <Text style={[T.body, { marginTop: 6 }]} accessibilityLiveRegion="polite">
      {a.correct ? $t("app.components.GameRound.right", "Right! +1 bonus") : a.late ? $t("app.components.GameRound.late", "Time ran out") : $t("app.components.GameRound.wrong", "Not this time")}</Text> : null}
    {a ? <Btn small kind="ghost" title={$t("app.components.GameRound.another", "Another question")} onPress={() => { setQ(null); draw(); }} style={{ marginTop: 6 }} /> : null}
    {msg ? <Text style={T.small} accessibilityRole="alert">{msg}</Text> : null}
  </Card>;
}
