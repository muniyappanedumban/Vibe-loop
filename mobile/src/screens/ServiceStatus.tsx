import { sayWith } from '../lib/sayWith';
import { t as $t } from '../lib/config';
import { noGreen } from '../theme/skylineTheme';
import { usePulled } from '../lib/usePulled';
import { dateTime } from '../lib/locale';
// EM-17-128: is LoopVib working right now? Reads GET /status/public (no sign-in needed; works during maintenance).
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { C, T } from '../theme/tokens';
import { Screen, Header, Card, Row, LoadState } from '../components/UI';
import { call } from '../lib/api';

const LABEL: Record<string, string> = { api: 'App & website', database: 'Accounts & data', realtime: 'Live updates', media: 'Photos & videos', payments: 'Payments', notifications: 'Notifications', calls: 'Calls' };
const TONE: Record<string, string> = { get operational() { return noGreen('#12A27C'); }, get info() { return noGreen('#12A27C'); }, degraded: '#E8A317', outage: '#E5484D', maintenance: '#E8A317' };
const WORD: Record<string, string> = { operational: 'Working', degraded: 'Slow or partly down', outage: 'Down', maintenance: 'Maintenance' };

export function ServiceStatus() {
  const [d, setD] = useState<any>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { setErr(null); call<any>('GET', '/status/public').then(setD).catch(e => setErr(e.message)); };
  usePulled(load);
  useEffect(() => { load(); const t = setInterval(load, 60_000); return () => clearInterval(t); }, []);
  return (
    <Screen>
      <Header title={$t("app.screens.ServiceStatus.service_status", "Service status")} sub={d ? `Checked ${dateTime(d.checkedAt, { hour: '2-digit', minute: '2-digit' })}` : 'Is LoopVib working right now?'} />
      {!d ? <LoadState loading={!err} err={err ? `${err} — if you can't reach us at all, the problem may be your connection or ours.` : null} onRetry={load} /> : <>
        <Card style={{ marginBottom: 12, borderLeftWidth: 4, borderLeftColor: TONE[d.overall] }}>
          <Text style={T.h2}>{d.overall === 'operational' ? $t('app.screens.ServiceStatus.no_problems', 'No problems reported') : WORD[d.overall]}</Text>
        </Card>
        {d.notices.map((n: any, i: number) => <Card key={i} style={{ marginBottom: 8 }}><Text style={T.h3}>{n.title}</Text>{n.body ? <Text style={T.body}>{n.body}</Text> : null}
          {n.until ? <Text style={T.small}>{sayWith($t('app.screens.ServiceStatus.expected_until', "Expected until {x}"), dateTime(n.until))}</Text> : null}</Card>)}
        <Card>{Object.entries(d.parts).map(([k, v]: any) => { const seen = v !== 'operational' || !!d.checked?.includes(k); return <Row key={k} title={LABEL[k] ?? k} right={<View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}><View style={{ width: 10, height: 10, borderRadius: 5, backgroundColor: seen ? TONE[v] : C.inkSoft }} /><Text style={T.small}>{seen ? WORD[v] ?? v : $t('app.screens.ServiceStatus.no_problem', 'No problem reported')}</Text></View>} />; })}</Card>
      </>}
    </Screen>
  );
}
