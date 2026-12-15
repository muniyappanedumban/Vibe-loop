// Start a dearer plan today and pay only the difference for the days left (planChangeNow, OFF). The server works out the amount and
// changes the plan only once the payment is confirmed. Nothing shows when this plan can't start today.
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { S, T } from '../theme/tokens';
import { t as $t, useConfig } from '../lib/config';
import { call } from '../lib/api';
import { isNow, nowWords, type Now } from '../lib/changeNow';
import { Btn } from './UI';

export function ChangeNow({ planId, busy, pay }: { planId: string; busy: boolean; pay: (path: string, body: { planId: string; amount: number }) => Promise<unknown> | void }) {
  const on = useConfig(x => (x.cfg.features as any).planChangeNow === true); const [q, setQ] = useState<Now | null>(null); const [going, setGoing] = useState(false);
  useEffect(() => { let live = true; setQ(null); if (on) call<any>('GET', '/me/subscription/change-now').then(r => { const x = (Array.isArray(r?.items) ? r.items : []).find((i: any) => i?.planId === planId); if (live && isNow(x)) setQ(x); }).catch(() => {}); return () => { live = false; }; }, [on, planId]);
  if (!on || !q) return null;
  return <><Text style={[T.small, { marginBottom: S.sm }]}>{nowWords(q)}</Text>
    <Btn small title={`${$t("app.components.ChangeNow.change_now", "Change now for")} ${q.display}`} disabled={busy || going} style={{ marginBottom: S.sm, alignSelf: 'flex-start' }}
      onPress={async () => { if (going) return; setGoing(true); try { await pay('/me/subscription/change-now', { planId, amount: q.amount }); } finally { setGoing(false); } }} /></>;
}
