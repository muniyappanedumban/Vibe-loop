// Curated P11: block, report or leave from the chat's own panel, beside mute and lock. Strict OFF: features.chatSafety === true.
import { t as $t, useConfig } from '../lib/config';
import React, { useState } from 'react';
import { Text, View } from 'react-native';
import { useNavigation } from '@react-navigation/native';
import { call, useSession } from '../lib/api';
import { block } from '../lib/blocked';
import { blockAndReport } from '../lib/blockReport';
import { Ev } from '../lib/motionEvent';
import { sendReport, type ReportState } from '../lib/report';
import { same, scope } from '../lib/accountScope';
import { CBtn, CChip, CRow, ct } from './ui';
import type { Conv } from './useChat';
/** What staff get stays in English; the person reads their own language. */
export const REASONS = ['Spam', 'Harassment', 'Scam', 'Impersonation'] as const;
const reasonWords = (r: typeof REASONS[number]) => ({ Spam: $t("app.chat.ChatSafety.spam", "Spam"), Harassment: $t("app.chat.ChatSafety.harassment", "Harassment"), Scam: $t("app.chat.ChatSafety.scam", "Scam"), Impersonation: $t("app.chat.ChatSafety.impersonation", "Impersonation") })[r];
/** Nothing to offer in a chat with nobody else in it: the section isn't shown. */
export const hasSafety = (c: Pick<Conv, 'group' | 'members'>) => c.group || !!c.members[0]?.id;
export const useChatSafety = () => useConfig(s => (s.cfg.features as any).chatSafety === true);
type Ask = 'block' | 'both' | 'report' | 'leave' | null;
export function ChatSafety({ c, show }: { c: Conv; show: (m: string, e?: boolean) => void }) {
  const nav = useNavigation<any>(); const [ask, setAsk] = useState<Ask>(null); const [busy, setBusy] = useState(false); const [sent, setSent] = useState<ReportState>('idle'); const [rid, setRid] = useState<string | null>(null); const proofOn = useConfig(s => (s.cfg.features as any).proofKeeper === true);
  const addShots = async () => { const { pickMedia } = await import('../lib/media'); const { uploadMedia } = await import('../lib/uploads'); const p = await pickMedia('gallery', 'images'); if (!p || !rid) return;
    try { const up = await uploadMedia(p.uri, p.mime ?? 'image/jpeg', p.name ?? 'proof.jpg'); await call('POST', `/reports/${rid}/shots`, { media: [up.url] }); show($t('app.chat.ChatSafety.shot_added', 'Screenshot added to your report')); } catch (e: any) { show(e?.message ?? 'Not added', true); } };
  const peer = c.group ? undefined : c.members[0]?.id;
  /** Nothing is said, and no page changes, for an account that was switched to meanwhile. */
  const run = async (f: () => Promise<{ ok: boolean; words: string }>) => { if (busy) return; const mine = scope(); setBusy(true);
    try { const r = await f(); if (same(mine)) { show(r.words, !r.ok); if (r.ok) nav.navigate('ChatMain'); } } catch (e: any) { if (same(mine)) show(e.message, true); } finally { setBusy(false); setAsk(null); } };
  const report = (reason: string) => { const mine = scope(); return sendReport(call, peer!, reason, s => { if (!same(mine)) return; setSent(s); if (s === 'sent') { setAsk(null); show($t("app.chat.ChatSafety.report_sent", "Reported. A person on our team looks at it.")); } }, w => { if (same(mine)) show(w, true); }, undefined, id => { if (same(mine)) setRid(id); }); };
  const go = (reason?: string) => ask === 'leave' ? run(async () => { await call('POST', `/conv/${encodeURIComponent(c.id)}/leave`); return { ok: true, words: $t("app.chat.ChatSafety.left", "You left the group") }; })
    : ask === 'block' ? run(async () => { await block(peer!, true); return { ok: true, words: $t("app.chat.ChatSafety.blocked", "Blocked") }; })
    : ask === 'both' ? run(() => blockAndReport({ account: () => useSession.getState().activeId, block: () => block(peer!, true), report: () => call('POST', '/reports', { target: peer, reason }) }))
    : report(reason ?? '');
  const reasons = ask === 'report' || ask === 'both';
  return <View>
    {c.group ? <><CRow icon="friends" title={$t("app.chat.ChatSafety.group", "Group info")} sub={$t("app.chat.ChatSafety.group_sub", "Members, rules and admins")} onPress={() => nav.navigate('GroupInfo', { id: c.id })} />
      <CRow icon="close" title={$t("app.chat.ChatSafety.leave", "Leave group")} onPress={() => setAsk('leave')} /></>
      : peer ? <><CRow icon="close" title={$t("app.chat.ChatSafety.block", "Block")} sub={$t("app.chat.ChatSafety.block_sub", "They can’t message or call you. They aren’t told.")} onPress={() => setAsk('block')} />
        <Ev motionKey="both.r132_safety_report_sent" kind="pop" when={sent === 'sent'} trigger={sent}><CRow icon="shield" title={sent === 'sent' ? $t("app.chat.ChatSafety.reported", "Reported") : $t("app.chat.ChatSafety.report", "Report")} onPress={sent === 'idle' ? () => setAsk('report') : undefined} /></Ev>
        <CRow icon="shield" title={$t("app.chat.ChatSafety.both", "Block and report")} onPress={() => setAsk('both')} /></> : null}
    {proofOn && rid && sent === 'sent' ? <CRow icon="shield" title={$t('app.chat.ChatSafety.add_shots', 'Add screenshots as proof')} sub={$t('app.chat.ChatSafety.add_shots_sub', 'Up to 5 of your own pictures, only for the safety team')} onPress={addShots} /> : null}
    {ask ? <View accessibilityLiveRegion="polite" style={{ marginVertical: 8 }}>
      <Text style={ct.small}>{ask === 'leave' ? $t("app.chat.ChatSafety.leave_ask", "Leave this group? To come back you have to be added or invited again.") : reasons ? $t("app.chat.ChatSafety.why", "What is it about?") : $t("app.chat.ChatSafety.block_ask", "Block this person? You can undo it in Settings.")}</Text>
      <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: 6, marginTop: 6 }}>
        {reasons ? REASONS.map(r => <CChip key={r} icon="shield" label={reasonWords(r)} onPress={busy || sent === 'sending' ? undefined : () => go(r)} />)
          : <CBtn small kind="coral" disabled={busy} title={ask === 'leave' ? $t("app.chat.ChatSafety.leave", "Leave group") : $t("app.chat.ChatSafety.block", "Block")} onPress={() => go()} />}
        <CBtn small kind="ghost" disabled={busy} title={$t("app.chat.ChatSafety.cancel", "Cancel")} onPress={() => setAsk(null)} /></View></View> : null}
  </View>;
}
