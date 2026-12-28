// R167-12 VibePulse (features.vibePulse, OFF; server backend/app/vibe_pulse.py GET /me/vibepulse): one page of the person's own week,
// for their eyes only. Real counts from the server, this week next to last week; no other person is named. A part the server leaves
// out (time while Wellbeing is off, Focus with nothing held back) is simply not shown.
import React, { useCallback, useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t, useConfig } from '../lib/config';
import { call, online } from '../lib/api';
import { Card, Header, LoadState, Screen } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { C, R, S, T } from '../theme/tokens';

type Making = { drops: number; blinks: number; reactions: number; comments: number };
type Pulse = { making: Making; makingBefore: Making; talking: { messagesSent: number }; talkingBefore: { messagesSent: number };
  time: { days: { day: string; minutes: number }[]; minutes: number; minutesBefore: number } | null; focus: { heldBack: Record<string, number> } | null };

function useLoad<X>(path: string | null) {
  const [data, setData] = useState<X | null>(null); const [err, setErr] = useState<string | null>(null);
  const reload = useCallback(() => {
    if (!path) return; setErr(null);
    if (!online()) { setErr($t("app.screens.VibePulse.offline", "You're offline. Connect to see your week.")); return; }
    call<X>('GET', path).then(setData).catch((e: any) => setErr(e?.message || $t("app.screens.VibePulse.failed", "Couldn't load your week.")));
  }, [path]);
  useEffect(reload, [reload]);
  return { data, err, reload };
}

/** "+3 on last week", "2 fewer than last week", "same as last week" */
export function change(now: number, before: number): string {
  if (now === before) return $t("app.screens.VibePulse.same", "same as last week");
  return now > before ? $t("app.screens.VibePulse.more", "{n} more than last week").replace('{n}', String(now - before))
    : $t("app.screens.VibePulse.fewer", "{n} fewer than last week").replace('{n}', String(before - now));
}

function Line({ label, now, before }: { label: string; now: number; before: number }) {
  return <View style={{ flexDirection: 'row', justifyContent: 'space-between', paddingVertical: S.xs }} accessible accessibilityLabel={`${label}: ${now}, ${change(now, before)}`}>
    <Text style={T.body}>{label}</Text>
    <Text style={T.small}><Text style={[T.body, { fontWeight: '700' }]}>{now}</Text>  {change(now, before)}</Text>
  </View>;
}

export function VibePulse() {
  const on = useConfig(c => (c.cfg.features as any)?.vibePulse === true);
  const p = useLoad<Pulse>(on ? '/me/vibepulse' : null);
  const title = $t("app.screens.VibePulse.title", "VibePulse");
  if (!on) return <Screen><Header title={title} /><OffNote text={$t("app.screens.VibePulse.off", "VibePulse isn't available right now.")} of={['vibePulse']} /></Screen>;
  if (p.err || !p.data) return <Screen><Header title={title} /><LoadState loading={!p.err} err={p.err} onRetry={p.reload} /></Screen>;
  const d = p.data; const m = d.making, b = d.makingBefore;
  const max = Math.max(1, ...(d.time?.days ?? []).map(x => x.minutes));
  return <Screen>
    <Header title={title} sub={$t("app.screens.VibePulse.sub", "Your last 7 days. Only you can see this.")} />
    <Card style={{ marginBottom: S.md }}>
      <Text style={T.h3}>{$t("app.screens.VibePulse.making", "What you made")}</Text>
      <Line label={$t("app.screens.VibePulse.drops", "Drops")} now={m.drops} before={b.drops} />
      <Line label={$t("app.screens.VibePulse.blinks", "Blinks")} now={m.blinks} before={b.blinks} />
      <Line label={$t("app.screens.VibePulse.reactions", "Reactions on your Drops")} now={m.reactions} before={b.reactions} />
      <Line label={$t("app.screens.VibePulse.comments", "Comments on your Drops")} now={m.comments} before={b.comments} />
    </Card>
    <Card style={{ marginBottom: S.md }}>
      <Text style={T.h3}>{$t("app.screens.VibePulse.talking", "Talking")}</Text>
      <Line label={$t("app.screens.VibePulse.messages", "Messages you sent")} now={d.talking.messagesSent} before={d.talkingBefore.messagesSent} />
    </Card>
    {d.time ? <Card style={{ marginBottom: S.md }}>
      <Text style={T.h3}>{$t("app.screens.VibePulse.time", "Time in LoopVib")}</Text>
      <Line label={$t("app.screens.VibePulse.minutes", "Minutes")} now={d.time.minutes} before={d.time.minutesBefore} />
      <View style={{ flexDirection: 'row', alignItems: 'flex-end', height: 64, gap: S.xs, marginTop: S.sm }} accessible={false} importantForAccessibility="no-hide-descendants">
        {d.time.days.map(x => <View key={x.day} style={{ flex: 1, height: Math.max(2, Math.round(60 * x.minutes / max)), borderRadius: R.sm, backgroundColor: C.violet }} />)}
      </View>
    </Card> : null}
    {d.focus ? <Card style={{ marginBottom: S.md }}>
      <Text style={T.h3}>{$t("app.screens.VibePulse.focus", "Focus")}</Text>
      {Object.entries(d.focus.heldBack).map(([mode, n]) => <Text key={mode} style={T.body}>{$t("app.screens.VibePulse.held", "{mode}: {n} notifications held back").replace('{mode}', mode).replace('{n}', String(n))}</Text>)}
    </Card> : null}
  </Screen>;
}
