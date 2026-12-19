// A plan's free days, where the admin gave it some. Nothing is paid and nothing renews by itself. Server: plan_extras.py.
import { vfs } from '../theme/tokens';
import React, { useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { call } from '../lib/api';
import { Btn } from './UI';

export function PlanTrial({ planId, days, onDone, onError }: { planId: string; days: number; onDone: () => void; onError: (m: string) => void }) {
  const [ask, setAsk] = useState(false); const [busy, setBusy] = useState(false); const going = useRef(false);
  if (!(days > 0)) return null;
  const go = () => { if (!ask) return setAsk(true); if (going.current) return; going.current = true; setBusy(true);
    call('POST', '/me/subscription/trial', { planId }).then(onDone).catch(e => onError(e?.message ?? $t("app.components.PlanTrial.failed", "Not started. Try again."))).finally(() => { going.current = false; setBusy(false); setAsk(false); }); };
  return <View style={{ marginTop: 8 }}>
    <Btn kind="ghost" disabled={busy} title={ask ? $t("app.components.PlanTrial.sure", "Start now") : `${$t("app.components.PlanTrial.free", "Try it free. Days:")} ${days}`} onPress={go} />
    {ask ? <Text style={{ color: '#fff', fontSize: vfs(13), marginTop: 6 }}>{$t("app.components.PlanTrial.means", "You pay nothing and it ends by itself. One free trial for each plan.")}</Text> : null}
  </View>;
}
