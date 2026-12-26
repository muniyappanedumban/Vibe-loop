/** vibeloop6 19 Dec (gap 7, liftNoShow, OFF): the wait timer at the pick up, for the person and the driver.
 *  Free minutes and the waiting price are admin numbers; the price is shown only, nothing is charged by the app. */
import { rupees } from '../lib/locale';
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { Card } from '../components/UI';
import { t as $t, useSwitch } from '../lib/config';
import { S, T, C } from '../theme/tokens';

export type Wait = { since: number; freeUntil: number; leaveAt: number; perMin: number; owed: number };
export const mmss = (ms: number) => { const s = Math.max(0, Math.ceil(ms / 1000)); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; };

export function WaitCard({ w }: { w?: Wait }) {
  const on = useSwitch('liftNoShow'); const [now, setNow] = useState(Date.now());
  useEffect(() => { if (!w) return; const t = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(t); }, [w]);
  if (!on || !w) return null;
  const free = w.freeUntil - now, leave = w.leaveAt - now, paid = Math.max(0, Math.floor((now - w.freeUntil) / 60_000));
  return <Card style={{ marginBottom: S.md }}><Text style={[T.h3, { marginBottom: 6 }]}>{$t('app.lift.wait', 'Waiting at the pick up')}</Text>
    <Text style={T.body}>{free > 0 ? $t('app.lift.wait_free', 'Free waiting: {a} left').replace('{a}', mmss(free)) : w.perMin ? $t('app.lift.wait_paid', 'Waiting price: {a} so far').replace('{a}', rupees(paid * w.perMin)) : $t('app.lift.wait_over', 'The free waiting time is over')}</Text>
    <Text style={[T.small, { marginTop: 6, color: C.inkSoft }]}>{leave > 0 ? $t('app.lift.wait_leave', 'The driver may leave in {a}').replace('{a}', mmss(leave)) : $t('app.lift.wait_may', 'The driver may now say nobody came')}</Text></Card>;
}
