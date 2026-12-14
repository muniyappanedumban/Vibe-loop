// Two small tools under the notification settings, both OFF: back to the first settings (notifReset) and a reminder to download your data (backupReminder).
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { Btn, Chip } from './UI';
import { confirm } from '../lib/dialog';
import { call, online } from '../lib/api';
import { t as $t, useConfig } from '../lib/config';
import { C, S, T } from '../theme/tokens';

type Every = 'off' | 'monthly' | 'quarterly';
export function NotifTools({ onReset }: { onReset: (p: any) => void }) {
  const resetOn = useConfig(x => (x.cfg.features as any).notifReset === true), remindOn = useConfig(x => (x.cfg.features as any).backupReminder === true);
  const [every, setEvery] = useState<Every | null>(null); const [said, setSaid] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { let live = true; if (remindOn && online()) call<{ every: Every }>('GET', '/me/backup-reminder').then(r => { if (live) setEvery(r.every); }).catch(() => {}); return () => { live = false; }; }, [remindOn]);
  const run = (p: Promise<any>, then: (r: any) => void) => { if (busy) return; setBusy(true); setSaid(null); p.then(then).catch(e => setSaid(e.message)).finally(() => setBusy(false)); };
  const reset = async () => { if (await confirm({ title: $t('app.components.NotifTools.ask', 'Set notifications back?'), message: $t('app.components.NotifTools.why', 'Every category is on again, and quiet hours and pauses end. Muted chats stay muted.'), ok: $t('app.components.NotifTools.ok', 'Set back') })) run(call('POST', '/me/notifications/reset'), r => { onReset(r); setSaid($t('app.components.NotifTools.done', 'Notifications are back to the first settings')); }); };
  if (!resetOn && !every) return null;
  return <View style={{ gap: S.sm, marginTop: S.sm }}>
    {every ? <><Text style={[T.small, { color: C.ink }]}>{$t('app.components.NotifTools.remind', 'Remind me to download my data')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>{([['off', $t('app.components.NotifTools.never', 'Never')], ['monthly', $t('app.components.NotifTools.monthly', 'Every month')], ['quarterly', $t('app.components.NotifTools.quarterly', 'Every 3 months')]] as const).map(([k, l]) => <Chip key={k} label={l} active={every === k} onPress={() => run(call('PUT', '/me/backup-reminder', { every: k }), r => setEvery(r.every))} />)}</View></> : null}
    {resetOn ? <Btn small kind="ghost" title={$t('app.components.NotifTools.title', 'Set notifications back to the start')} disabled={busy} onPress={reset} /> : null}
    {said ? <Text accessibilityLiveRegion="polite" style={T.small}>{said}</Text> : null}
  </View>;
}
