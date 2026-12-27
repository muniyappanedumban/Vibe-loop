// Catch me up (features.rajiCatchUp OFF; the admin's limits are in /app-config catchMeUp): a button in a group with many unread messages, and the short version.
// It reads only this chat, only after the tap, on this phone (chat/catchUpRules.ts). What is kept, when the person wants that, is which chat and when: never words.
import React, { useMemo, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t, useConfig } from '../../lib/config';
import { call } from '../../lib/api';
import { useSocial } from '../../store/useSocial';
import { S } from '../../theme/tokens';
import { CatchCfg, catchOffered, shortVersion, usesLeft, type Line } from '../catchUpRules';
import { useCatch, useCatchUp } from '../catchUpStore';
import { knownName } from '../groupMembers';
import { CC } from '../theme';
import { CBtn, CCard, CChip, CHeader, CRow, CScreen, CToggle, ct } from '../ui';
import { uname, useChat } from '../useChat';
import { useShown } from '../vault';
import { dateTime } from '../../lib/locale';

const today = () => new Date().toLocaleDateString('en-CA');
const useCfg = () => useConfig(s => (s.cfg as any).catchMeUp as CatchCfg);

/** In the room. The unread number is the one from when the chat was opened: opening it marks it read. */
export function CatchMeUpBar({ convId, navigation }: { convId: string; navigation: any }) {
  const cfg = useCfg(), mine = useCatch(), shown = useShown(); const c = useChat(s => s.convs.find(x => x.id === convId)); const first = useRef(0); first.current = Math.max(first.current, c?.unread ?? 0, c?.openedUnread ?? 0); const unread = first.current;      // the most seen: the list can still be loading when the room opens
  const [gone, setGone] = useState(false);
  if (gone || !catchOffered(c as any, unread, shown(convId), mine, cfg, today())) return null;
  return <CCard style={{ marginHorizontal: 18, marginVertical: 8 }}><Text style={ct.small}>{$t('app.chat.screens.CatchMeUp.unread', '{n} unread messages').replace('{n}', String(unread))}</Text>
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}><CBtn small title={$t('app.chat.screens.CatchMeUp.title', 'Catch me up')} onPress={() => { setGone(true); useCatchUp.getState().used(today()); useCatchUp.getState().keepOne(convId, unread); navigation.navigate('HushCatchUp', { id: convId, unread: unread }); }} />
      <CBtn small kind="ghost" title={$t('app.chat.screens.CatchMeUp.not_now', 'Not now')} onPress={() => setGone(true)} /></View>
    <Text style={[ct.small, { marginTop: S.sm }]}>{$t('app.chat.screens.CatchMeUp.only', 'RAJI reads only this chat, and only now. It stays on this phone.')}</Text></CCard>;
}

/** The short version of one chat. Tap a line to see the message. */
export function ShortVersion({ id, unread, navigation }: { id: string; unread: number; navigation: any }) {
  const cfg = useCfg(), shown = useShown(), mine = useCatch(); const c = useChat(s => s.convs.find(x => x.id === id)); const msgs = useChat(s => s.msgs[id]); const friends = useChat(s => s.friends); const handle = useChat(s => s.profile?.handle) ?? ''; const blocked = useSocial(s => s.blocked);
  const may = !!c && cfg?.on === true && c.group && shown(id) && !c.locked && !c.request; const [said, setSaid] = useState<string | null>(null);
  const sv = useMemo(() => (may ? shortVersion((msgs ?? []) as any, unread, handle, blocked, Date.now()) : null), [may, msgs, unread, handle, blocked]);
  const see = (l: Line) => navigation.navigate('ChatRoom', { id, at: l.id, tap: Date.now() }); const who = (f: string) => (c && knownName(c as any, f)) ?? uname(f, friends);
  const remind = () => call('POST', '/rji/tasks', { action: 'remind', when: 'tomorrow at 9 am', text: $t('app.chat.screens.CatchMeUp.remind_text', 'Look at your group chat again') }).then(() => setSaid($t('app.chat.screens.CatchMeUp.reminded', 'I will remind you tomorrow at 9 am.'))).catch(e => setSaid(e?.message ?? $t('app.chat.screens.CatchMeUp.not_set', 'The reminder was not set.')));
  const tasks = useConfig(s => (s.cfg.features as any).rji === true && (s.cfg.features as any).rjiScheduling === true);
  const part = (title: string, l: Line[]) => l.length ? <CCard style={{ marginTop: S.sm }}><Text style={ct.h3}>{title}</Text>{l.map(x => <CRow key={x.id} title={x.text} sub={who(x.from)} onPress={() => see(x)} />)}</CCard> : null;
  return <CScreen><CHeader title={$t('app.chat.screens.CatchMeUp.title', 'Catch me up')} sub={c?.title ?? ''} />
    {!sv ? <Text style={ct.small}>{$t('app.chat.screens.CatchMeUp.closed', 'This chat can’t be summed up.')}</Text> : <>
      {part($t('app.chat.screens.CatchMeUp.decided', 'Sounds decided'), sv.decided)}{part($t('app.chat.screens.CatchMeUp.asked', 'Someone asked you'), sv.asked)}{part($t('app.chat.screens.CatchMeUp.open', 'Still open'), sv.open)}
      {sv.decided.length + sv.asked.length + sv.open.length === 0 ? <Text style={[ct.small, { marginTop: S.md }]}>{$t('app.chat.screens.CatchMeUp.nothing', 'Nothing stands out. Open the chat to read it all.')}</Text> : null}
      {sv.missing > 0 ? <Text style={[ct.small, { marginTop: S.sm }]}>{$t('app.chat.screens.CatchMeUp.missing', '{n} older messages are not on this phone yet.').replace('{n}', String(sv.missing))}</Text> : null}
      <Text style={[ct.small, { marginTop: S.sm, color: CC.inkSoft }]}>{$t('app.chat.screens.CatchMeUp.mistakes', 'RAJI can make mistakes. Tap a line to see the message.')}</Text>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}><CBtn title={$t('app.chat.screens.CatchMeUp.open_chat', 'Open the chat')} onPress={() => navigation.navigate('ChatRoom', { id })} />
        {tasks ? <CBtn kind="ghost" title={$t('app.chat.screens.CatchMeUp.remind', 'Remind me tomorrow')} onPress={remind} /> : null}
        <CBtn kind="ghost" title={mine.never.includes(id) ? $t('app.chat.screens.CatchMeUp.allow', 'Allow in this chat') : $t('app.chat.screens.CatchMeUp.never', 'Never in this chat')} onPress={() => useCatchUp.getState().never(id)} /></View>
      {said ? <Text accessibilityLiveRegion="polite" style={[ct.small, { marginTop: S.sm }]}>{said}</Text> : null}</>}
  </CScreen>;
}

/** The person's own control, on the Catch up page. */
export function CatchChoices({ navigation }: any) {
  const cfg = useCfg(), mine = useCatch(), set = useCatchUp(s => s.setCatch), shown = useShown(); const convs = useChat(s => s.convs);
  if (cfg?.on !== true) return null; const listed = mine.never.filter(i => shown(i)).map(i => convs.find(c => c.id === i)).filter(Boolean) as { id: string; title: string }[];
  return <View style={{ marginTop: S.sm }}>
    <CRow icon="chats" title={$t('app.chat.screens.CatchMeUp.offer', 'Offer “Catch me up” in groups')} sub={$t('app.chat.screens.CatchMeUp.left', '{n} left today').replace('{n}', String(usesLeft(mine, cfg, today())))} right={<CToggle value={mine.offer} onChange={v => set({ offer: v })} label={$t('app.chat.screens.CatchMeUp.offer', 'Offer “Catch me up” in groups')} />} />
    <CRow icon="chats" title={$t('app.chat.screens.CatchMeUp.keep', 'Keep a list of my summaries')} sub={$t('app.chat.screens.CatchMeUp.keep_sub', 'Only which chat and when. No words are kept.')} right={<CToggle value={mine.keep} onChange={v => set({ keep: v, ...(v ? {} : { kept: [] }) })} label={$t('app.chat.screens.CatchMeUp.keep', 'Keep a list of my summaries')} />} />
    {listed.length ? <><Text style={ct.small}>{$t('app.chat.screens.CatchMeUp.never_list', 'Never in these chats')}</Text><View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>{listed.map(c => <CChip key={c.id} label={c.title} active onPress={() => useCatchUp.getState().never(c.id)} />)}</View></> : null}
    {mine.keep ? mine.kept.filter(k => shown(k.id) && convs.some(c => c.id === k.id)).slice().reverse().map(k => <CRow key={k.id + k.at} title={convs.find(c => c.id === k.id)!.title} sub={dateTime(new Date(k.at), { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' })} onPress={() => navigation.push('HushCatchUp', { id: k.id, unread: k.unread })} />) : null}</View>;
}
