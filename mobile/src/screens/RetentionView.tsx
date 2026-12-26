// CAT10K M044.A08: how long LoopVib keeps things — read from the live policy staff set (GET /retention/policy).
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Row, LoadState } from '../components/UI';
import { call } from '../lib/api';

export function RetentionView() {
  const [d, setD] = useState<any>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { setErr(null); call<any>('GET', '/retention/policy').then(setD).catch(e => setErr(e.message)); };
  useEffect(load, []);
  return (
    <Screen>
      <Header title={$t("app.screens.RetentionView.how_long_we_keep_things", "How long we keep things")} sub={$t("app.screens.RetentionView.read_straight_from_the_current_policy", "Read straight from the current policy")} />
      {!d ? <LoadState loading={!err} err={err} onRetry={load} /> : <>
        <Card>{d.items.map((i: any) => <Row key={i.what} icon="clock" title={i.what} sub={i.text} />)}</Card>
        <Card style={{ marginTop: 12 }}>{d.always.map((t: string) => <Text key={t} style={[T.body, { marginBottom: 6 }]}>• {t}</Text>)}
          <Text style={T.small}>{$t("app.screens.RetentionView.asked_for_a_copy_or_deletion_of_your_dat", "Asked for a copy or deletion of your data? We answer within")} {d.dataRequestDays} {$t("app.screens.RetentionView.days", "days.")}</Text></Card>
      </>}
    </Screen>
  );
}
