// Curated P11: block, report or leave from the chat's own panel, beside mute and lock. Strict OFF: features.chatSafety === true.
import { t as $t, useConfig } from '../lib/config';
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { call, useSession } from '../lib/api';
import { block } from '../lib/blocked';
import { blockAndReport } from '../lib/blockReport';
import { sendReport, type ReportState } from '../lib/report';
import { same, scope } from '../lib/accountScope';
import { CBtn, CChip, CRow, ct } from './ui';
import type { Conv } from './useChat';
export const REASONS = ['Spam', 'Harassment', 'Scam', 'Impersonation'] as const;
export const useChatSafety = () => useConfig(s => (s.cfg.features as any).chatSafety === true);
type Ask = 'block' | 'both' | 'report' | 'leave' | null;
export function ChatSafety({ c, show }: { c: Conv; show: (m: string, e?: boolean) => void }) {
  const nav = useNavigation<any>(); const [ask, setAsk] = useState<Ask>(null); const [busy, setBusy] = useState(false); const [sent, setSent] = useState<ReportState>('idle');
  const peer = c.group ? undefined : c.members[0]?.id;
  /** Nothing is said, and no page changes, for an account that was switched to meanwhile. */
  const run = async (f: () => Promise<{ ok: boolean; words: string }>) => { if (busy) return; const mine = scope(); setBusy(true);
    try { const r = await f(); if (same(mine)) { show(r.words, !r.ok); if (r.ok) nav.navigate('ChatMain'); } } catch (e: any) { if (same(mine)) show(e.message, true); } finally { setBusy(false); setAsk(null); } };
  const go = (reason?: string) => ask === 'leave' ? run(async () => { await call('POST', `/conv/${encodeURIComponent(c.id)}/leave`); return { ok: true, words: 'You left the group' }; })
    : ask === 'block' ? run(async () => { await block(peer!, true); return { ok: true, words: 'Blocked' }; })
    : ask === 'both' ? run(() => blockAndReport({ account: () => useSession.getState().activeId, block: () => block(peer!, true), report: () => call('POST', '/reports', { target: peer, reason }) }))
    : sendReport(call, peer!, reason ?? '', s => { setSent(s); if (s === 'sent') { setAsk(null); show('Reported. A person on our team looks at it.'); } }, w => show(w, true));
  const reasons = ask === 'report' || ask === 'both';
  return <View>
    {c.group ? <><CRow icon="friends" title={$t("app.chat.ChatSafety.group", "Group info")} sub={$t("app.chat.ChatSafety.group_sub", "Members, rules and admins")} onPress={() => nav.navigate('GroupInfo', { id: c.id })} />
      <CRow icon="close" title={$t("app.chat.ChatSafety.leave", "Leave group")} onPress={() => setAsk('leave')} /></>
      : peer ? <><CRow icon="close" title={$t("app.chat.ChatSafety.block", "Block")} sub={$t("app.chat.ChatSafety.block_sub", "They can’t message or call you. They aren’t told.")} onPress={() => setAsk('block')} />
        <CRow icon="shield" title={sent === 'sent' ? $t("app.chat.ChatSafety.reported", "Reported") : $t("app.chat.ChatSafety.report", "Report")} onPress={sent === 'idle' ? () => setAsk('report') : undefined} />
        <CRow icon="shield" title={$t("app.chat.ChatSafety.both", "Block and report")} onPress={() => setAsk('both')} /></> : null}
    {ask ? <View accessibilityLiveRegion="polite" style={{ marginVertical: 8 }}>
      <Text style={ct.small}>{ask === 'leave' ? $t("app.chat.ChatSafety.leave_ask", "Leave this group? To come back you have to be added or invited again.") : reasons ? $t("app.chat.ChatSafety.why", "What is it about?") : $t("app.chat.ChatSafety.block_ask", "Block this person? You can undo it in Settings.")}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6 }}>
        {reasons ? REASONS.map(r => <CChip key={r} icon="shield" label={r} onPress={busy || sent === 'sending' ? undefined : () => go(r)} />)
          : <CBtn small kind="coral" disabled={busy} title={ask === 'leave' ? $t("app.chat.ChatSafety.leave", "Leave group") : $t("app.chat.ChatSafety.block", "Block")} onPress={() => go()} />}
        <CBtn small kind="ghost" disabled={busy} title={$t("app.chat.ChatSafety.cancel", "Cancel")} onPress={() => setAsk(null)} /></View></View> : null}
  </View>;
}
