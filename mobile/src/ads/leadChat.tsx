// Owner 12 Dec, leads part B: open a Hush chat with a lead who agreed to be contacted (features.leadChat, OFF).
// The server checks consent and ownership; a stranger gets it as a message request, and blocks win.
import React, { useState } from 'react';
import { Text } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { T } from '../theme/tokens';
import { Btn } from '../components/UI';
import { call, ApiError } from '../lib/api';
import { useConfig } from '../lib/config';
import { switchModule } from '../components/ModuleSwitch';

export const leadChatPath = (lid: string) => `/business/leads/${encodeURIComponent(lid)}/chat`;

export function LeadChatBtn({ lid }: { lid: string }) {
  const on = useConfig(s => (s.cfg.features as any)?.leadChat === true);
  const nav = useNavigation<any>(); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  if (!on) return null;
  const open = async () => {
    setBusy(true); setErr(null);
    try { const r = await call<{ convId: string }>('POST', leadChatPath(lid), { module: 'hush' }); switchModule(nav, 'chat', { screen: 'ChatRoom', params: { id: r.convId } }); }
    catch (e: unknown) { setErr(e instanceof ApiError && e.message?.trim() ? e.message : 'The chat could not be opened. Try again.'); }
    finally { setBusy(false); }
  };
  return <>
    <Btn small kind="ghost" title="Chat in Hush" disabled={busy} onPress={open} />
    {err ? <Text style={T.small} accessibilityLiveRegion="polite">{err}</Text> : null}
  </>;
}
