// Curated #082 + #090: what's new in unread chats, and messages that ask you for something. Rules and limits: chat/catchUpRules.ts.
import { knownName } from '../groupMembers';
import { t as $t } from '../../lib/config';
import React, { useEffect, useMemo, useState } from 'react';
import { Text, View } from 'react-native';
import { CBtn, CCard, CChip, CHeader, CRow, CScreen, CToggle, ct } from '../ui';
import { CC } from '../theme';
import { S } from '../../theme/tokens';
import { useConfig } from '../../lib/config';
import { useChat, uname } from '../useChat';
import { PartEnd } from '../PartEnd';
import { useShown } from '../vault';
import { useSocial } from '../../store/useSocial';
import { actions, actionsOffered, brief, briefOffered, DIGEST_HOURS, digestOffered } from '../catchUpRules';
import { mayRemind } from '../importantDigest';
import { useCatchUp, useMine } from '../catchUpStore';
import { CatchChoices, ShortVersion } from './CatchMeUp';

/** One row for the chat list; nothing unless an admin switch is on. */
export function CatchUpRow({ navigation }: any) {
  const on = useConfig(s => briefOffered(s.cfg.features) || actionsOffered(s.cfg.features) || digestOffered(s.cfg.features) || (s.cfg as any).catchMeUp?.on === true);
  return on ? <CRow icon="chats" title={$t("app.chat.screens.HushCatchUp.catch_up", "Catch up")} sub={$t("app.chat.screens.HushCatchUp.unread_chats_and_things_people_asked_you", "Unread chats and things people asked you")} onPress={() => navigation.navigate('HushCatchUp')} /> : null;
}
/** With a chat id: the short version of that chat (Catch me up). Without: the page as it was. */
export function HushCatchUp(p: any) { const r = p.route?.params; return typeof r?.id === 'string' ? <ShortVersion id={r.id} unread={Number(r.unread) || 1} navigation={p.navigation} /> : <AllCatchUp {...p} />; }
function AllCatchUp({ navigation }: any) {
  const f = useConfig(s => s.cfg.features); const mine = useMine(); const set = useCatchUp(s => s.set); const shown = useShown();
  const convs = useChat(s => s.convs); const msgs = useChat(s => s.msgs); const friends = useChat(s => s.friends); const handle = useChat(s => s.profile?.handle) ?? '';
  const showBrief = briefOffered(f) && mine.brief; const showActs = actionsOffered(f) && mine.actions;
  const blocked = useSocial(s => s.blocked);
  const [tick, setTick] = useState(0); useEffect(() => { const i = setInterval(() => setTick(n => n + 1), 30_000); return () => clearInterval(i); }, []);   // disappearing messages leave this screen too
  const b = useMemo(() => (showBrief ? brief(convs, msgs, shown, handle, blocked, Date.now()) : []), [showBrief, convs, msgs, shown, handle, blocked, tick]);
  const a = useMemo(() => (showActs ? actions(convs, msgs, shown, handle, mine.done, blocked, Date.now()) : []), [showActs, convs, msgs, shown, handle, mine.done, blocked, tick]);
  const who = (convId: string, from: string) => { const c = convs.find(x => x.id === convId); return (c && knownName(c, from)) ?? uname(from, friends); };
  const [no, setNo] = useState(false); const remind = async (h: number | undefined) => { const ok = h === undefined || await mayRemind(); setNo(!ok); if (ok) set({ digest: h }); };
  const open = (id: string) => navigation.navigate('ChatRoom', { id });
  return (
    <CScreen><CHeader title={$t("app.chat.screens.HushCatchUp.catch_up", "Catch up")} sub={$t("app.chat.screens.HushCatchUp.made_on_this_phone_nothing_is_sent", "Made on this phone. Nothing is sent.")} />
      {briefOffered(f) ? <CRow icon="chats" title={$t("app.chat.screens.HushCatchUp.unread_catch_up", "Unread catch-up")} sub={$t("app.chat.screens.HushCatchUp.up_to_three_messages_from_each_unread_ch", "Up to three messages from each unread chat")} right={<CToggle label={$t("app.chat.screens.HushCatchUp.unread_catch_up", "Unread catch-up")} value={mine.brief} onChange={v => set({ brief: v })} />} /> : null}
      {actionsOffered(f) ? <CRow icon="poll" title={$t("app.chat.screens.HushCatchUp.asked_of_you", "Asked of you")} sub={$t("app.chat.screens.HushCatchUp.finds_words_like_please_and_can_you_it_ca", "Finds words like “please” and “can you”. It can miss some.")} right={<CToggle label={$t("app.chat.screens.HushCatchUp.asked_of_you", "Asked of you")} value={mine.actions} onChange={v => set({ actions: v })} />} /> : null}
      {digestOffered(f) ? <View style={{ marginTop: S.sm }}><Text style={ct.h3}>{$t("app.chat.screens.HushCatchUp.daily_reminder", "Daily reminder")}</Text>
        <Text style={ct.small}>{$t("app.chat.screens.HushCatchUp.daily_reminder_why", "When unread messages may need an answer. It shows no names or words, and it only knows messages that were on this phone when you last left the app.")}</Text>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}><CChip label={$t("app.chat.screens.HushCatchUp.off", "Off")} active={mine.digest === undefined} onPress={() => remind(undefined)} />{DIGEST_HOURS.map(h => <CChip key={h} label={`${h % 12 || 12} ${h < 12 ? 'am' : 'pm'}`} active={mine.digest === h} onPress={() => remind(h)} />)}</View>
        {no ? <Text accessibilityRole="alert" style={ct.small}>{$t("app.chat.screens.HushCatchUp.reminders_blocked", "This phone doesn’t let LoopVib show notifications. Turn them on in the phone’s settings first.")}</Text> : null}</View> : null}
      <CatchChoices navigation={navigation} />
      {showActs ? <View style={{ marginTop: S.lg }}><Text style={ct.h3}>{$t("app.chat.screens.HushCatchUp.asked_of_you", "Asked of you")}</Text>
        {a.length ? a.map(x => <CCard holds key={x.id} style={{ marginTop: S.sm }} onPress={() => open(x.convId)}>
          <Text style={ct.small}>{who(x.convId, x.from)} · {x.title}</Text><Text style={[ct.small, { color: CC.ink }]} numberOfLines={3}>{x.text}</Text>
          <CBtn small kind="ghost" title={$t("app.chat.screens.HushCatchUp.done", "Done")} onPress={() => set({ done: [...mine.done, x.id] })} style={{ alignSelf: 'flex-start' }} />
        </CCard>) : <PartEnd part="convs" none={<Text style={ct.small}>{$t("app.chat.screens.HushCatchUp.nothing_found_in_the_last_14_days", "Nothing found in the last 14 days.")}</Text>} />}</View> : null}
      {showBrief ? <View style={{ marginTop: S.lg }}><Text style={ct.h3}>{$t("app.chat.screens.HushCatchUp.unread_chats", "Unread chats")}</Text>
        {b.length ? b.map(c => <CCard key={c.id} style={{ marginTop: S.sm }} onPress={() => open(c.id)}>
          <Text style={ct.h3}>{c.title} · {c.unread}</Text>
          {c.lines.map(l => <Text key={l.id} style={[ct.small, { color: CC.ink }]} numberOfLines={2}>{who(c.id, l.from)}: {l.text}</Text>)}
          {c.more ? <Text style={ct.small}>{$t("app.chat.screens.HushCatchUp.open_the_chat_to_read_the_rest", "Open the chat to read the rest")}</Text> : null}
        </CCard>) : <PartEnd part="convs" none={<Text style={ct.small}>{$t("app.chat.screens.HushCatchUp.you_have_read_everything", "You have read everything.")}</Text>} />}</View> : null}
    </CScreen>
  );
}
