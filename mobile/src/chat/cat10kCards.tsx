// CAT10K cards dropped into the existing Hush Control Room screens (no parallel settings screens):
// StorageToolsCard → HushStorage (M023), NotifRulesCard → HushNotifications (M024), PrivacyExceptionsCard → HushPrivacy (M026).
// Each card hides itself when its catalogue switch is off; the server enforces regardless.
import React, { useCallback, useState } from 'react';
import { Text, View } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { CCard, CRow, CToggle, CChip, CInput, ct } from './ui';
import { call, online } from '../lib/api';
import { itemId, useCatalogOn } from '../lib/catalog10k';
import { flash } from '../lib/flash';
import { t as $t } from '../lib/config';

const oops = (e: any) => flash(e?.message || $t("app.ux6.not_saved", "Not saved. Try again."), 'err');   // a change that did not save is said, not dropped
const mb = (b: number) => b >= 1 << 30 ? `${(b / (1 << 30)).toFixed(1)} GB` : `${Math.max(1, Math.round(b / (1 << 20)))} MB`;
function useGet<X>(path: string, enabled: boolean): [X | null, () => void] {
  const [d, setD] = useState<X | null>(null);
  const load = useCallback(() => { if (enabled && online()) call<X>('GET', path).then(setD).catch(() => setD(null)); }, [path, enabled]);
  useFocusEffect(load); return [d, load];
}

export function StorageToolsCard() {
  const sumOn = useCatalogOn(itemId(23, 4, 1), 'hush'), bigOn = useCatalogOn(itemId(23, 5, 1), 'hush'), dupOn = useCatalogOn(itemId(23, 6, 1), 'hush'), warnOn = useCatalogOn(itemId(23, 10, 2), 'hush');
  const [s, reload] = useGet<any>('/me/storage/status', sumOn); const [big] = useGet<any>('/me/storage/large?minMb=10', bigOn); const [dup] = useGet<any>('/me/storage/duplicates', dupOn);
  if (!sumOn && !bigOn && !dupOn) return null;
  const setWarn = (gb: number | null) => call('PUT', '/me/storage/prefs', { warnBytes: gb ? gb * 1073741824 : null }).then(reload).catch(oops);
  return (
    <CCard style={{ marginTop: 12 }}>
      <Text style={ct.h3}>{$t("app.chat.cat10kCards.storage_tools", "Storage tools")}</Text>
      {s ? <Text style={[ct.small, { marginTop: 4 }]}>{Object.entries(s.byKind || {}).map(([k, v]: any) => `${k}: ${v.count} · ${mb(v.bytes)}`).join('  ·  ') || 'No uploads yet'}</Text> : null}
      {s?.warning ? <Text style={[ct.small, { marginTop: 6, fontWeight: '700' }]}>{$t("app.chat.cat10kCards.over_warning", "You're over your storage warning ({size}).").replace('{size}', () => mb(s!.warnBytes))}</Text> : null}
      {big ? <CRow icon="clip" title={$t("app.chat.cat10kCards.large_files", "Large files")} sub={big.items.length ? `${big.items.length} files over 10 MB · biggest ${mb(big.items[0].size)}` : 'Nothing over 10 MB'} /> : null}
      {dup ? <CRow icon="clip" title={$t("app.chat.cat10kCards.duplicates", "Duplicates")} sub={dup.groups.length ? `${dup.groups.length} sets · ${mb(dup.wastedBytes)} repeated` : 'No duplicate uploads'} /> : null}
      {warnOn && s ? <>
        <Text style={[ct.small, { marginTop: 8 }]}>{$t("app.chat.cat10kCards.warn_me_above", "Warn me above")}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 6 }}>{[null, 1, 5, 20].map(g => <CChip key={String(g)} label={g ? `${g} GB` : 'Off'} active={(s.warnBytes ?? null) === (g ? g * 1073741824 : null)} onPress={() => setWarn(g)} />)}</View>
      </> : null}
    </CCard>
  );
}

export function NotifRulesCard() {
  const digestOn = useCatalogOn(itemId(24, 10, 1), 'glow'), prioOn = useCatalogOn(itemId(24, 3, 1), 'hush');
  const [r, reload] = useGet<any>('/me/notif-rules', digestOn || prioOn);
  if (!r) return null;
  const put = (b: any) => call('PUT', '/me/notif-rules', b).then(reload).catch(oops);
  return (
    <CCard style={{ marginTop: 12 }}>
      <Text style={ct.h3}>{$t("app.chat.cat10kCards.smart_notifications", "Smart notifications")}</Text>
      {prioOn ? <CRow icon="friends" title={$t("app.chat.cat10kCards.priority_people", "Priority people")} sub={r.priority.length ? `${r.priority.length} can reach you in quiet hours and focus modes` : 'Add people from a chat\'s settings (⋯)'} right={r.priority.length ? <CChip label={$t("app.chat.cat10kCards.clear", "Clear")} onPress={() => put({ priority: [] })} /> : undefined} /> : null}
      {r.mentionOnly.length ? <CRow icon="chats" title={$t("app.chat.cat10kCards.mention_only_groups", "Mention-only groups")} sub={`${r.mentionOnly.length} groups ping you only for @mentions`} right={<CChip label={$t("app.chat.cat10kCards.clear", "Clear")} onPress={() => put({ mentionOnly: [] })} />} /> : null}
      {digestOn ? <>
        <CRow icon="bell" title={$t("app.chat.cat10kCards.glow_digest", "Glow digest")} sub={$t("app.chat.cat10kCards.bundle_likes_comments_and_follows_into_o", "Bundle likes, comments and follows into one summary")} right={<CToggle value={!!r.digest.on} onChange={v => put({ digest: { on: v } })} label={$t("app.chat.cat10kCards.glow_digest", "Glow digest")} />} />
        {r.digest.on ? [30, 60, 180, 1440].map(m => <CChip key={m} label={m < 60 ? `${m} min` : m === 1440 ? 'Daily' : `${m / 60} h`} active={r.digest.everyMin === m} onPress={() => put({ digest: { on: true, everyMin: m } })} />) : null}
      </> : null}
    </CCard>
  );
}

export function PrivacyExceptionsCard() {
  const on = useCatalogOn(itemId(26, 1, 4), 'hush');
  const [r, reload] = useGet<any>('/me/privacy/exceptions', on);
  if (!r) return null;
  const rows: [string, string][] = [['hideOnlineFrom', 'Online hidden from'], ['hideLastSeenFrom', 'Last seen hidden from'], ['typingOffChats', 'Typing hidden in'], ['receiptsOffChats', 'Read receipts off in']];
  const any = rows.some(([k]) => r[k]?.length);
  return (
    <CCard style={{ marginTop: 12, marginBottom: 12 }}>
      <Text style={ct.h3}>{$t("app.chat.cat10kCards.exceptions", "Exceptions")}</Text>
      <Text style={[ct.small, { marginTop: 4 }]}>{any ? 'Change them from a chat\'s settings (⋯).' : 'None yet — set them from a chat\'s settings (⋯).'}</Text>
      {rows.filter(([k]) => r[k]?.length).map(([k, l]) => <CRow key={k} icon="eye" title={l} sub={`${r[k].length} ${k.endsWith('Chats') ? 'chats' : 'people'}`} right={<CChip label={$t("app.chat.cat10kCards.clear", "Clear")} onPress={() => call('PUT', '/me/privacy/exceptions', { [k]: [] }).then(reload).catch(oops)} />} />)}
    </CCard>
  );
}

/** Per-chat rows inside the chat's settings sheet: priority person, mention-only (groups), and privacy exceptions. */
export function ChatExceptions({ convId, group, peerId, show }: { convId: string; group: boolean; peerId?: string; show: (m: string, e?: boolean) => void }) {
  const prioOn = useCatalogOn(itemId(24, 3, 4), 'hush'), mentionOn = useCatalogOn(itemId(24, 5, 5), 'hush');
  const onlineOn = useCatalogOn(itemId(26, 1, 4), 'hush'), seenOn = useCatalogOn(itemId(26, 2, 4), 'hush'), typingOn = useCatalogOn(itemId(26, 4, 3), 'hush'), rrOn = useCatalogOn(itemId(26, 3, 3), 'hush');
  const [n, reloadN] = useGet<any>('/me/notif-rules', prioOn || mentionOn); const [p, reloadP] = useGet<any>('/me/privacy/exceptions', onlineOn || seenOn || typingOn || rrOn);
  const flip = (path: string, cur: any, key: string, id: string, v: boolean, done: () => void, ok: string) =>
    call('PUT', path, { [key]: v ? [...(cur[key] || []), id] : (cur[key] || []).filter((x: string) => x !== id) }).then(() => { done(); show(ok); }).catch(e => show(e.message, true));
  const row = (on: boolean, data: any, path: string, key: string, id: string | undefined, title: string, done: () => void) =>
    on && data && id ? <CRow key={key} icon="eye" title={title} right={<CToggle value={(data[key] || []).includes(id)} onChange={v => flip(path, data, key, id, v, done, 'Saved')} label={title} />} /> : null;
  return <>
    {!group ? row(prioOn, n, '/me/notif-rules', 'priority', peerId, 'Priority person (reaches me in quiet hours)', reloadN) : null}
    {group ? row(mentionOn, n, '/me/notif-rules', 'mentionOnly', convId, 'Notify me only for @mentions', reloadN) : null}
    {!group ? row(onlineOn, p, '/me/privacy/exceptions', 'hideOnlineFrom', peerId, 'Hide my online status from them', reloadP) : null}
    {!group ? row(seenOn, p, '/me/privacy/exceptions', 'hideLastSeenFrom', peerId, 'Hide my last seen from them', reloadP) : null}
    {row(typingOn, p, '/me/privacy/exceptions', 'typingOffChats', convId, "Don't show when I'm typing here", reloadP)}
    {row(rrOn, p, '/me/privacy/exceptions', 'receiptsOffChats', convId, 'No read receipts in this chat', reloadP)}
  </>;
}

/** Group extras inside GroupInfo (admins): blocked words, plus per-member label / mute / restriction. Invites stay in GroupQrPanel. */
export function GroupExtrasCard({ cid, members, admin, show }: { cid: string; members: { id: string; name: string }[]; admin: boolean; show: (m: string, e?: boolean) => void }) {
  const kwOn = useCatalogOn(itemId(30, 2, 1), 'hush'), muteOn = useCatalogOn(itemId(30, 4, 1), 'hush'), labelOn = useCatalogOn(itemId(29, 4, 1), 'hush');
  const [x, reload] = useGet<any>(`/conv/${cid}/group/extras`, admin && (kwOn || muteOn || labelOn)); const [kw, setKw] = useState<string | null>(null);
  if (!admin || !x) return null;
  const run = (p: Promise<any>, ok: string) => p.then(() => { reload(); show(ok); }).catch(e => show(e.message, true));
  const now = Date.now();
  return (
    <CCard style={{ marginBottom: 10 }}>
      <Text style={[ct.h3, { marginBottom: 6 }]}>{$t("app.chat.cat10kCards.moderation", "Moderation")}</Text>
      {kwOn ? <>
        <Text style={ct.small}>{$t("app.chat.cat10kCards.blocked_words_comma_separated_messages_w", "Blocked words (comma separated) — messages with them are refused. Doesn't apply to encrypted chats.")}</Text>
        <CInput label={$t("app.chat.cat10kCards.blocked_words", "Blocked words")} value={kw ?? (x.keywords || []).join(', ')} onChangeText={setKw} />
        <CChip label={$t("app.chat.cat10kCards.save_words", "Save words")} onPress={() => run(call('PUT', `/conv/${cid}/group/keywords`, { keywords: (kw ?? '').split(',').map(s => s.trim()).filter(Boolean) }), 'Saved')} />
      </> : null}
      {members.map(m => {
        const muted = (x.muted?.[m.id] ?? 0) > now;
        return <CRow key={m.id} title={m.name} sub={[x.labels?.[m.id], muted ? 'muted' : null].filter(Boolean).join(' · ') || undefined} right={<>
          {muteOn ? <CChip label={muted ? 'Unmute' : 'Mute 1h'} onPress={() => run(call('PUT', `/conv/${cid}/group/members/${m.id}`, { muteMin: muted ? 0 : 60 }), muted ? 'Unmuted' : 'Muted for 1 hour')} /> : null}
        </>} />;
      })}
    </CCard>
  );
}
