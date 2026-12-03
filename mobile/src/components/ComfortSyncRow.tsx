// Curated P19: keep the accessibility choices on the account, so a new phone can offer them. Shown only while the admin has it on.
import { t as $t, useConfig } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Text } from 'react-native';
import { useSession } from '../lib/api';
import { copyKept, setComfortSync, useComfortSync } from '../lib/comfortSync';
import { Btn, Row, Toggle } from './UI';
import { C, T } from '../theme/tokens';

export function ComfortSyncRow() {
  const offered = useConfig(s => (s.cfg.features as any).comfortSync === true); const me = useSession(s => s.activeId); const st = useComfortSync();
  const [busy, setBusy] = useState(false); const [err, setErr] = useState('');
  const on = st.of === me && st.on; const [kept, setKept] = useState(false);
  useEffect(() => { let live = true; setKept(false); copyKept().then(k => { if (live) setKept(k); }); return () => { live = false; }; }, [me, offered, on]);
  if (!me || (!offered && !kept)) return null;
  const label = $t("app.components.ComfortSyncRow.keep_on_my_account", "Keep these settings on my account");
  const change = (next: boolean) => { if (busy) return; setBusy(true); setErr(''); setComfortSync(next).then(() => { if (!next) setKept(false); }).catch(e => setErr(e?.message ?? $t("app.components.ComfortSyncRow.not_changed", "Not changed. Please try again."))).finally(() => setBusy(false)); };
  return <>
    {offered ? <Row icon="eye" title={label} sub={$t("app.components.ComfortSyncRow.why", "A new phone can then offer your text size, contrast and motion. Never used for ads. Turning this off deletes the saved copy.")}
      right={<Toggle label={label} value={on} onChange={change} />} /> : null}
    {kept && !(offered && on) ? <Btn small kind="ghost" disabled={busy} title={$t("app.components.ComfortSyncRow.delete_copy", "Delete the copy saved on my account")} onPress={() => change(false)} /> : null}
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{err}</Text> : null}
  </>;
}
