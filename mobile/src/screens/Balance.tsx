// CAT10K M086 (vibeloop4): focus streak, this week vs last week, mindful pause switch. Reads /me/wellbeing/status.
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
  if (err || !s) return <Screen><Header title="Balance" /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  const b = s.balance;
  return <Screen>
    <Header title="Balance" sub="Your own goals, nobody else's" />
    {s.focusStreak ? <Card style={{ marginBottom: 10 }}><Text style={T.h3}>Focus streak</Text>
      {s.focusStreak.needsLimit ? <Text style={T.small} onPress={() => navigation.navigate('Wellbeing')}>Set a daily limit in Wellbeing to start a streak.</Text>
        : <Text style={T.body}>{count(s.focusStreak.days, $t("app.screens.Balance.day_one", "day"), $t("app.screens.Balance.day_other", "days"))} in a row within your {s.dailyLimitMin}-minute limit</Text>}</Card> : null}
    {b ? <Card style={{ marginBottom: 10 }}><Text style={T.h3}>This week</Text>
      <Text style={T.body}>{b.thisWeekMin} min this week · {b.lastWeekMin} min last week{b.changePct != null ? ` (${b.changePct > 0 ? '+' : ''}${b.changePct}%)` : ''}</Text></Card> : null}
    {pauseOn ? <Card><Text style={T.h3}>Mindful pause</Text><Text style={T.small}>Start with a 5-second breathing moment when you open the app.</Text>
      <Toggle label="Mindful pause" value={s.mindfulPause} onChange={v => call('PUT', '/me/wellbeing', { mindfulPause: v }).then(() => { setS({ ...s, mindfulPause: v }); show('Saved'); }).catch(e => show(e.message, 'err'))} /></Card> : null}
    {toast}
  </Screen>;
}
