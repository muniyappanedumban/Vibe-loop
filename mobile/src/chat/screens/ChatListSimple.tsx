// Simple version, part 3 (owner, 13 Dec): the chat list of one inbox. Hush = the Chats tab; Glow = its own Messages (features.glowMessages).
// One engine: the same chats, vault, archive, lists and ChatRoom as the classic list; only which rows and how many choices are shown differs.
// On top: search (people and words inside messages), All / Unread / Groups, requests as one line. The rest (Pinned, Muted, own lists,
// starred, archived) is behind one "More" button. Every swipe action is also in the hold menu.
import React, { useEffect, useRef, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { call, online, useSession } from '../../lib/api';
import { t as $t, useConfig, useFeature } from '../../lib/config';
import { block as blockPerson } from '../../lib/blocked';
import { blockAndReport } from '../../lib/blockReport';
import { confirm } from '../../lib/dialog';
import { inkOn } from '../../lib/contrast';
import { useSkyline } from '../../theme/skylineHooks';
import { S } from '../../theme/tokens';
import { TourSpot } from '../../components/Tour';
import { BackupNudge } from './ChatBackup'; import { OldChatRows } from './OldChats';
import { HushSponsoredRow } from '../../components/Sponsored';
import { justSwiped, SwipeRow } from '../../components/SwipeRow';
import { ListSkeleton } from '../../lib/motion';
import { Tip } from '../../components/Tip';
import { CC } from '../theme';
import { ChatIcon, ChatIconName } from '../ChatIcon';
import { DSwitch } from '../../components/ModuleSwitch';
import { CBtn, CCard, CChip, CHeader, CIconBtn, CInput, CRow, CScreen, CTop, ct, useCToast, when } from '../ui';
import { OffNote } from '../../components/OffNote';
import { type Filter, inInbox, rowsOf, type Side } from '../inbox';
import { useOwn, useOwnLook, useOwnWord } from '../../lib/own';
import { hushUnreadChats } from '../../lib/counts';
import { facesOf } from '../../lib/ownLook';
import { TalkFaces } from '../TalkFaces';
import { useChatLists } from '../chatLists';
import { useChatPrefs } from '../smart';
import { shortWords } from '../shortWords';
import { behindLock } from '../starRules';
import { chat, Conv, Msg, useChat, useChatParts } from '../useChat';
import { useShown, useVault } from '../vault';
import { ConvRow, SignInNeeded } from './Chats';
import { NightTop, useNight } from '../night/NightKit'; import { loopWorn } from '../../theme/skyline'; import { bigFaces } from '../loopRoom'; import { Segmented } from '../../components/UI';
import { HushRaji } from '../night/HushRaji';
import { ElderOffer } from '../ElderMode';
import { SeasonCard } from '../NextParts'; import { FestivalDay } from '../../components/FestivalDay';

const K = 'app.chat.screens.ChatListSimple.';
const PAGE = 30;

export default function ChatListSimple({ navigation, side = 'hush', pushed }: { navigation: any; side?: Side; /** opened as its own page (Elder Mode): a back button, not the side switch */ pushed?: boolean }) {
  const night = useNight(), loop = loopWorn();
  const st = useChatParts('convs', 'error', 'ready'); const shown = useShown(); const marked = useChatPrefs(s => s.unread); const lists = useChatLists(s => s.lists);
  const glowOn = useConfig(s => (s.cfg.features as any)?.glowMessages === true); const vaultOn = useFeature('hiddenVault'); const lockOn = useFeature('chatLock');
  const sky = useSkyline('hush'); const { toast, show } = useCToast();
  const [q, setQ] = useState(''); const [f, setF] = useState<Filter>('all'); const [view, setView] = useState<'chats' | 'requests' | 'archived'>('chats');
  const [more, setMore] = useState(false); const [menu, setMenu] = useState<Conv | null>(null); const [drawn, setDrawn] = useState(PAGE);
  const [found, setFound] = useState<Msg[] | null>(null); const ask = useRef(0);
  const own = useOwn(), word = useOwnWord(), faceOff = useOwnLook().facesOff === true;   // LoopVib names and places (OFF)
  useEffect(() => { useChatLists.getState().load(); }, []);
  // words inside messages: the same server search as "Find Anything"; an older answer never replaces a newer one
  useEffect(() => {
    const n = ++ask.current; const s = q.trim(); if (s.length < 2 || !online()) { setFound(null); return; }
    const t = setTimeout(() => { chat.search(s).then(r => { if (n === ask.current) setFound(r); }).catch(() => { if (n === ask.current) setFound(null); }); }, 300);
    return () => clearTimeout(t);
  }, [q]);
  if (!online()) return <SignInNeeded navigation={navigation} />;

  const pick = { side, glowOn, shown, marked, filter: f, q };
  const all = rowsOf(st.convs, { ...pick, view }); const top = own && !faceOff && view === 'chats' && f === 'all' && !q.trim() ? facesOf(all) : null; const rows = top ? top.rest : all; const big = loop && !top && view === 'chats' && !q.trim() ? facesOf(all, bigFaces(all.length)).faces : []; const wrote = own ? hushUnreadChats(all, []) : 0; const asks = rowsOf(st.convs, { ...pick, q: '', filter: 'all', view: 'requests' }); const kept = rowsOf(st.convs, { ...pick, q: '', filter: 'all', view: 'archived' });
  const mine = new Set(st.convs.filter(c => shown(c.id) && inInbox(c, side, glowOn) && !c.request).map(c => c.id));      // message hits only from this inbox
  const hits = view === 'chats' ? (found ?? []).filter(m => mine.has(m.convId) && shown(m.convId) && !behindLock(st.convs, lockOn, m.convId)).slice(0, 20) : [];
  const fail = (e: any) => show(e?.message ?? $t(K + 'failed', 'That did not work. Try again.'), true);
  const open = (c: Conv) => justSwiped() ? undefined : navigation.navigate('ChatRoom', { id: c.id });
  const write = () => navigation.navigate('NewChat', side === 'glow' ? { module: 'glow' } : undefined);

  const archive = (c: Conv) => { const was = !!c.archived; chat.archive(c.id, !was).then(() => show(was ? $t(K + 'moved_back', 'Back in your chats') : $t(K + 'archived_done', 'Archived'), false, () => { chat.archive(c.id, was).catch(fail); })).catch(fail); };
  const pin = (c: Conv) => { chat.patchConv(c.id, { pinned: !c.pinned }).catch(fail); };
  const mute = (c: Conv) => { const was = c.muted; chat.patchConv(c.id, { muted: !was }).then(() => show(was ? $t(K + 'unmuted_done', 'Sound is on again') : $t(K + 'muted_done', 'Muted'), false, () => { chat.patchConv(c.id, { muted: was }).catch(fail); })).catch(fail); };
  const isUnread = (c: Conv) => c.unread > 0 || marked.includes(c.id);
  const readMark = (c: Conv) => { const un = isUnread(c); useChatPrefs.getState().toggleUnread(c.id, !un); if (un && c.unread) chat.markRead(c.id).catch(fail); };
  const block = async (c: Conv) => {
    const peer = c.members[0]?.id; if (!peer) return;
    if (!(await confirm({ title: `${$t(K + 'block_ask', 'Block and report')} ${c.title}?`, message: $t(K + 'block_why', 'They can’t message you any more. They are not told.'), ok: $t(K + 'block', 'Block'), destructive: true }))) return;
    const r = await blockAndReport({ account: () => useSession.getState().activeId, block: () => blockPerson(peer, true), report: () => call('POST', '/reports', { target: peer, reason: 'Spam message request' }) });
    show(r.words, !r.ok); chat.refreshConvs().catch(() => {});
  };

  const icon = (name: ChatIconName, color: string) => <ChatIcon name={name} size={20} color={color} />;
  const act = (key: string, label: string, name: ChatIconName, color: string, go: () => void) => ({ key, label, icon: icon(name, inkOn(color)), color, ink: inkOn(color), onPress: go });
  const back = view !== 'chats' ? () => { setView('chats'); setQ(''); } : undefined;
  const asksName = own ? word('hellos', $t(K + 'requests', 'Message requests')) : $t(K + 'requests', 'Message requests');
  const title = view === 'requests' ? asksName : view === 'archived' ? $t(K + 'archived', 'Archived') : side === 'glow' ? $t(K + 'messages', 'Messages') : own ? word('talks', 'Chats') : $t(K + 'chats', 'Chats');
  const tools = <View style={{ flexDirection: 'row', alignItems: 'center', gap: S.sm }}>
    <CIconBtn size={44} name="more" label={$t(K + 'more', 'More')} onPress={() => setMore(!more)} />
    <TourSpot id="hush.new"><CIconBtn size={44} name="plus" label={$t(K + 'new_chat', 'New chat')} onPress={write} /></TourSpot></View>;
  const card = sky && !loop ? { backgroundColor: sky.glass ? sky.glass.fill : sky.c.surface, borderRadius: sky.radius.card, borderWidth: sky.glass ? 1 : 0, borderColor: sky.glass ? sky.glass.line : sky.c.line, paddingHorizontal: sky.space.l, paddingVertical: sky.space.xs, overflow: 'hidden' as const } : undefined;
  const line = { borderTopWidth: StyleSheet.hairlineWidth, borderTopColor: sky?.c.line ?? CC.line };
  const none = q.trim() ? $t(K + 'none_found', 'Nothing found') : view === 'requests' ? $t(K + 'no_requests', 'No message requests') : view === 'archived' ? $t(K + 'no_archived', 'Nothing archived') : f !== 'all' ? $t(K + 'none_here', 'No chats here') : $t(K + 'no_chats', 'No chats yet');

  const cards = side === 'hush' && !back ? <><HushRaji navigation={navigation} /><ElderOffer navigation={navigation} /><FestivalDay side="hush" /><SeasonCard /><BackupNudge navigation={navigation} /></> : null;      // LoopVib look: search, faces and tabs first, these below them
  const tabs = [['all', $t(K + 'all', 'All')], ['unread', $t(K + 'unread', 'Unread')], ['groups', $t(K + 'groups', 'Groups')]] as const;
  return (
    <View style={{ flex: 1 }}>
      <CScreen onNearEnd={() => setDrawn(n => (n < rows.length ? n + PAGE : n))} onRefresh={() => Promise.all([chat.loadAll(), chat.refreshConvs()])}>
        {back ? <CHeader title={title} onBack={back} />
          : side === 'glow' || pushed ? <CHeader title={pushed ? $t(K + 'messages', 'Messages') : title} right={tools} />
          : night && !loop && side === 'hush' ? <NightTop title={title} right={<><DSwitch active="chat" dark />{tools}</>}
              sub={wrote ? (wrote === 1 ? $t('app.components.OwnLook.one_wrote', '1 person wrote') : $t('app.components.OwnLook.n_wrote', '{n} people wrote').replace('{n}', String(wrote))) : $t('app.chat.night.calm', 'All caught up')}
              faces={all.filter(c => !c.archived).slice(0, 8).map(c => ({ id: c.id, name: c.title, seed: c.members[0]?.id ?? c.id }))}
              pinned={all.filter(c => c.pinned).map(c => ({ id: c.id, name: c.title, seed: c.members[0]?.id ?? c.id }))}
              onOpen={id => navigation.navigate('ChatRoom', { id })} />
          : <CTop title={title} sub={wrote ? (wrote === 1 ? $t('app.components.OwnLook.one_wrote', '1 person wrote') : $t('app.components.OwnLook.n_wrote', '{n} people wrote').replace('{n}', String(wrote))) : undefined} right={tools} onTitleLongPress={vaultOn ? () => navigation.navigate('HushVault') : undefined} />}
        {loop ? null : cards}
        {view !== 'requests' ? <CInput value={q} onChangeText={setQ} placeholder={$t(K + 'search', 'Search')} accessibilityLabel={$t(K + 'search_label', 'Search people and messages')} style={sky ? { borderRadius: sky.radius.pill, ...(loop ? { paddingHorizontal: 20 } : null) } : undefined} /> : null}
        {big.length ? <TalkFaces rows={big} marked={marked} onOpen={open} onHold={setMenu} /> : null}
        {!back && !q ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginVertical: S.md }}>
          {loop ? <Segmented options={tabs.map(([key, label]) => ({ key: key as Filter, label }))} value={f} onChange={setF} style={{ width: '100%' }} /> : tabs.map(([k, l]) => <CChip key={k} label={l} active={f === k} onPress={() => setF(k)} />)}
          {!['all', 'unread', 'groups'].includes(f) ? <CChip label={f === 'pinned' ? $t(K + 'pinned', 'Pinned') : f === 'muted' ? $t(K + 'muted', 'Muted') : lists.find(l => l.id === f)?.name ?? FOLDER[f]?.() ?? f} active onPress={() => setF('all')} /> : null}
        </View> : null}
        {loop && !q ? cards : null}
        {more && !back ? <CCard style={{ marginBottom: S.md }}>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm }}>
            <CChip icon="pin" label={$t(K + 'pinned', 'Pinned')} active={f === 'pinned'} onPress={() => { setF('pinned'); setMore(false); }} />
            <CChip icon="mute" label={$t(K + 'muted', 'Muted')} active={f === 'muted'} onPress={() => { setF('muted'); setMore(false); }} />
            {Object.keys(FOLDER).map(k => <CChip key={k} icon="folder" label={FOLDER[k]()} active={f === k} onPress={() => { setF(k); setMore(false); }} />)}
            {lists.map(l => <CChip key={l.id} icon="folder" label={l.name} active={f === l.id} onPress={() => { setF(l.id); setMore(false); }} />)}
          </View>
          <CRow icon="star" title={$t(K + 'starred', 'Starred messages')} onPress={() => { setMore(false); navigation.navigate('Starred'); }} />
          <CRow icon="folder" title={kept.length ? `${$t(K + 'archived', 'Archived')} · ${kept.length}` : $t(K + 'archived', 'Archived')} onPress={() => { setMore(false); setView('archived'); }} />
        </CCard> : null}
        {st.error ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, marginBottom: S.sm }}><Text accessibilityRole="alert" style={[ct.small, { color: CC.coral, flex: 1 }]}>{st.error}</Text>
          <CBtn small title={$t(K + 'retry', 'Try again')} onPress={() => chat.loadAll().catch((e: any) => useChat.setState({ error: e?.message ?? $t('app.chat.screens.ChatListSimple.couldn_t_load_chats', 'Couldn’t load chats') }))} /></View> : null}
        {top ? <TalkFaces rows={top.faces} marked={marked} onOpen={open} onHold={setMenu} onAdd={write} /> : null}
        {!back && !q && asks.length ? <CCard style={{ marginBottom: S.md, paddingVertical: S.xs }}><CRow icon="shield" title={asksName} sub={own ? (asks.length === 1 ? $t('app.components.OwnLook.one_hello', '1 person wants to talk') : $t('app.components.OwnLook.n_hello', '{n} people want to talk').replace('{n}', String(asks.length))) : asks.slice(0, 2).map(c => c.title).join(', ')} onPress={() => setView('requests')}
          right={<Text style={{ fontWeight: '700', color: CC.ink }}>{asks.length}</Text>} /></CCard> : null}

        {rows.length ? <View style={card}>{rows.slice(0, drawn).map((c, i) => view === 'requests' ? (
          <View key={c.id} style={i && !loop ? line : undefined}>
            <ConvRow c={c} first onPress={() => open(c)} />
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, paddingBottom: S.md }}>
              <CBtn small title={$t(K + 'accept', 'Accept')} onPress={() => chat.patchConv(c.id, { accept: true }).then(() => show($t(K + 'accepted', 'Accepted'))).catch(fail)} />
              <CBtn small kind="ghost" title={$t(K + 'hide', 'Hide')} onPress={() => archive(c)} />
              {c.group ? null : <CBtn small kind="coral" title={$t(K + 'block', 'Block')} onPress={() => { block(c).catch(fail); }} />}
            </View>
          </View>) : (
          <React.Fragment key={c.id}>
            <View accessibilityActions={[{ name: 'archive', label: c.archived ? $t(K + 'unarchive', 'Move back') : $t(K + 'archive', 'Archive') }, { name: 'mute', label: c.muted ? $t(K + 'unmute', 'Unmute') : $t(K + 'mute', 'Mute') }, { name: 'pin', label: c.pinned ? $t(K + 'unpin', 'Unpin') : $t(K + 'pin', 'Pin') }]}
              onAccessibilityAction={e => { const a = e.nativeEvent.actionName; if (a === 'archive') archive(c); else if (a === 'mute') mute(c); else if (a === 'pin') pin(c); }}>
              <SwipeRow left={[act('pin', c.pinned ? $t(K + 'unpin', 'Unpin') : $t(K + 'pin', 'Pin'), 'pin', CC.teal, () => pin(c))]}
                right={[act('mute', c.muted ? $t(K + 'unmute', 'Unmute') : $t(K + 'mute', 'Mute'), 'mute', CC.inkSoft, () => mute(c)), act('archive', c.archived ? $t(K + 'unarchive', 'Move back') : $t(K + 'archive', 'Archive'), 'folder', CC.teal, () => archive(c))]}>
                <ConvRow c={c} first={i === 0} marked={marked.includes(c.id)} onLong={() => setMenu(c)} onPress={() => open(c)} />
              </SwipeRow>
            </View>
            {side === 'hush' && i === 2 && view === 'chats' && !q ? <HushSponsoredRow place="hush_inbox" /> : null}
          </React.Fragment>))}</View> : null}
        {side === 'hush' && !back && view === 'chats' && f === 'all' && !q ? <OldChatRows navigation={navigation} /> : null}

        {hits.length ? <><Text style={[ct.h3, { marginTop: S.lg, marginBottom: S.sm }]} accessibilityRole="header">{$t(K + 'in_messages', 'In messages')}</Text>
          <CCard>{hits.map(m => <CRow key={m.id} icon="chats" title={shortWords(m.plain ?? m.text)} sub={`${st.convs.find(c => c.id === m.convId)?.title ?? ''} · ${when(m.at)}`} onPress={() => navigation.navigate('ChatRoom', { id: m.convId, at: m.id })} />)}</CCard></> : null}

        {!st.ready && !st.error ? <ListSkeleton hush rows={5} label={$t(K + 'loading', 'Loading chats')} /> : null}
        {!all.length && !hits.length && st.ready && !(st.error && !st.convs.length) ? <View style={{ alignItems: 'center', gap: S.md, marginTop: S.xl }}>
          <Text style={[ct.h3, { textAlign: 'center' }]}>{none}</Text>
          {view === 'chats' && !q && f === 'all' ? <><Text style={[ct.small, { textAlign: 'center' }]}>{side === 'glow' ? $t(K + 'glow_hint', 'Write to someone you found on Glow.') : $t(K + 'hush_hint', 'Say hello to a friend or your family.')}</Text>
            <CBtn icon="plus" title={$t(K + 'new_chat', 'New chat')} onPress={write} /></> : null}
        </View> : null}
        {all.length > 1 && view === 'chats' ? <View style={{ marginTop: S.md }}><Tip id="hush-swipe" app="hush" dark text={$t(K + 'tip', 'Swipe a chat to pin, mute or archive it. Holding it shows the same choices.')} /></View> : null}
      </CScreen>
      {menu ? <View accessibilityViewIsModal style={{ position: 'absolute', left: 14, right: 14, bottom: 110 }}><CCard>
        <Text style={[ct.h3, { marginBottom: S.sm }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{menu.title}</Text>
        {([['pin', menu.pinned ? $t(K + 'unpin', 'Unpin') : $t(K + 'pin', 'Pin'), () => pin(menu)], ['mute', menu.muted ? $t(K + 'unmute', 'Unmute') : $t(K + 'mute', 'Mute'), () => mute(menu)],
          ['bell', isUnread(menu) ? $t(K + 'mark_read', 'Mark as read') : $t(K + 'mark_unread', 'Mark as unread'), () => readMark(menu)],
          ['folder', menu.archived ? $t(K + 'unarchive', 'Move back') : $t(K + 'archive', 'Archive'), () => archive(menu)],
          ...(vaultOn ? [['ghost', $t(K + 'vault', 'Move to Vault'), () => { useVault.getState().hide(menu.id).then(() => show($t(K + 'vault_done', 'Moved to your Vault'))).catch(e => { fail(e); if (!useVault.getState().open) navigation.navigate('HushVault'); }); }]] : [])] as [ChatIconName, string, () => void][])
          .map(([i, l, go]) => <CRow key={l} icon={i} title={l} onPress={() => { setMenu(null); go(); }} />)}
        <CBtn small kind="ghost" title={$t(K + 'close', 'Close')} onPress={() => setMenu(null)} />
      </CCard></View> : null}
      {toast}
    </View>
  );
}
const FOLDER: Record<string, () => string> = { friends: () => $t(K + 'friends', 'Friends'), family: () => $t(K + 'family', 'Family'), work: () => $t(K + 'work', 'Work') };

/** Glow's own Messages (features.glowMessages, OFF): only chats started on Glow. */
export function GlowMessages({ navigation }: any) {
  const on = useConfig(s => (s.cfg.features as any)?.glowMessages === true);
  // Hush's tabs load and refresh the chats; opened from Glow before Hush was ever open, nobody else would
  useEffect(() => { if (!on) return; if (useChat.getState().ready) chat.refreshConvs().catch(() => {}); else chat.ensure(); }, [on]);
  if (!on) return <CScreen><CHeader title={$t(K + 'messages', 'Messages')} /><OffNote text={$t(K + 'glow_off', 'Glow messages are switched off right now.')} /></CScreen>;
  return <ChatListSimple navigation={navigation} side="glow" />;
}
