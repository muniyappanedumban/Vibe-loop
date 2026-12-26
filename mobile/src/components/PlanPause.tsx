// Pause a paid plan and go on later with the days that were left (planPause, OFF). The server decides who can; nothing is charged or paid back.
import { sayWith } from '../lib/sayWith';
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { t as $t } from '../lib/config';
import { call, online } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { date } from '../lib/locale';
import { isPause, type Pause } from '../lib/planPause';
import { Btn, Card } from './UI';

export function PlanPause({ changed }: { changed: () => unknown }) {
  const [d, setD] = useState<Pause | null>(null); const [sure, setSure] = useState(false); const [busy, setBusy] = useState(false); const [no, setNo] = useState('');
  useEffect(() => { let live = true; if (online()) call<any>('GET', '/me/subscription/pause').then(r => { if (live && isPause(r)) setD(r); }).catch(() => {}); return () => { live = false; }; }, []);
  const go = async (what: 'pause' | 'unpause') => { if (busy) return; const mine = scope(); setBusy(true); setNo('');
    try { const r = await (what === 'pause' ? call<any>('POST', '/me/subscription/pause') : call<any>('POST', '/me/subscription/unpause')); if (same(mine)) { if (isPause(r)) setD(r); setSure(false); await changed(); } }
    catch (e: any) { if (same(mine)) setNo(e?.message ?? ''); } finally { setBusy(false); } };
  if (!d || (!d.paused && !(d.on && d.canPause))) return null;
  return <Card style={{ marginTop: S.md }}>
    {d.paused ? <><Text style={T.h3}>{d.paused.planName}: {$t('app.components.PlanPause.paused', 'paused')}</Text>
      <Text style={[T.body, { marginVertical: 8 }]}>{$t('app.components.PlanPause.days_left', 'Days kept for you:')} {d.paused.daysLeft}.{d.paused.until ? ` ${sayWith($t('app.components.PlanPause.starts_by_itself', 'It starts again by itself on {x}'), date(d.paused.until))}.` : ''}</Text>
      <Btn title={$t('app.components.PlanPause.start_again', 'Start my plan again')} disabled={busy} onPress={() => void go('unpause')} /></>
      : sure ? <><Text style={T.h3}>{$t('app.components.PlanPause.sure', 'Pause your plan?')}</Text>
        <Text style={[T.body, { marginVertical: 8 }]}>{$t('app.components.PlanPause.what_happens', 'What the plan gives you stops now. The days you have left are kept. You can pause once in a paid time, for at most this many days:')} {d.maxDays}.</Text>
        <Btn title={$t('app.components.PlanPause.yes', 'Pause')} disabled={busy} onPress={() => void go('pause')} /><Btn kind="ghost" title={$t('app.components.PlanPause.no', 'Not now')} style={{ marginTop: S.sm }} onPress={() => setSure(false)} /></>
        : <Btn kind="ghost" title={$t('app.components.PlanPause.pause', 'Pause my plan')} onPress={() => setSure(true)} />}
    {no ? <Text accessibilityLiveRegion="polite" style={[T.small, { color: C.danger, marginTop: 8 }]}>{no}</Text> : null}</Card>;
}
