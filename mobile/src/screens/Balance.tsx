// CAT10K M086 (vibeloop4): focus streak, this week vs last week, mindful pause switch. Reads /me/wellbeing/status.
import { sayWith } from '../lib/sayWith';
import React, { useEffect, useState } from 'react';
import { usePulled } from '../lib/usePulled';
import { Text } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Toggle, LoadState, useToast } from '../components/UI';
import { call } from '../lib/api';
import { useCatalogOn, itemId } from '../lib/catalog10k';
import { count } from '../lib/plural';
import { t as $t } from '../lib/config';

export function Balance({ navigation }: any) {
  const { toast, show } = useToast(); const [s, setS] = useState<any>(null); const [err, setErr] = useState<string | null>(null);
  const pauseOn = useCatalogOn(itemId(86, 7, 2), 'glow');
  const load = () => { setErr(null); call<any>('GET', '/me/wellbeing/status').then(setS).catch(e => setErr(e.message)); };
  usePulled(load);
  useEffect(load, []);
  if (err || !s) return <Screen><Header title={$t("app.screens.Balance.balance", "Balance")} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  const b = s.balance;
  return <Screen>
    <Header title={$t("app.screens.Balance.balance", "Balance")} sub={$t("app.screens.Balance.your_own_goals_nobody_else_s", "Your own goals, nobody else's")} />
    {s.focusStreak ? <Card style={{ marginBottom: 10 }}><Text style={T.h3}>{$t("app.screens.Balance.focus_streak", "Focus streak")}</Text>
      {s.focusStreak.needsLimit ? <Text style={T.small} onPress={() => navigation.navigate('Wellbeing')}>{$t("app.screens.Balance.set_a_daily_limit_in_wellbeing_to_start_", "Set a daily limit in Wellbeing to start a streak.")}</Text>
        : <Text style={T.body}>{count(s.focusStreak.days, $t("app.screens.Balance.day_one", "day"), $t("app.screens.Balance.day_other", "days"))} {sayWith($t('app.screens.Balance.in_a_row_within_your_x', "in a row within your {x}-minute limit"), s.dailyLimitMin)}</Text>}</Card> : null}
    {b ? <Card style={{ marginBottom: 10 }}><Text style={T.h3}>{$t("app.screens.Balance.this_week", "This week")}</Text>
      <Text style={T.body}>{b.thisWeekMin} {$t("app.screens.Balance.min_this_week", "min this week ·")} {b.lastWeekMin} {$t("app.screens.Balance.min_last_week", "min last week")}{b.changePct != null ? ` (${b.changePct > 0 ? '+' : ''}${b.changePct}%)` : ''}</Text></Card> : null}
    {pauseOn ? <Card><Text style={T.h3}>{$t("app.screens.Balance.mindful_pause", "Mindful pause")}</Text><Text style={T.small}>{$t("app.screens.Balance.start_with_a_5_second_breathing_moment_w", "Start with a 5-second breathing moment when you open the app.")}</Text>
      <Toggle label={$t("app.screens.Balance.mindful_pause", "Mindful pause")} value={s.mindfulPause} onChange={v => call('PUT', '/me/wellbeing', { mindfulPause: v }).then(() => { setS({ ...s, mindfulPause: v }); show('Saved'); }).catch(e => show(e.message, 'err'))} /></Card> : null}
    {toast}
  </Screen>;
}
