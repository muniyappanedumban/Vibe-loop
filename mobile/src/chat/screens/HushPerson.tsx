// A person's page in Hush (owner, 16 Dec; features.hushPerson, OFF): calm, no follower numbers, and Glow only if they link it. What was shared with them is the page
// that exists (ChatMedia) shown inside; a chat that is hidden or locked is not opened from here. Somebody who is not a friend yet gets one request with a few words
// (features.findRequest). Server: GET /people/{id}/hush, POST /friends/request {text}.
import { withParams } from '../../components/RouteGuard';
import { vfs, vsp } from '../../theme/tokens';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { Seals } from '../../components/Seals';
import { call, online, useSession } from '../../lib/api';
import { same, scope } from '../../lib/accountScope';
import { block } from '../../lib/blocked';
import { t as $t, useFeature, useSwitch } from '../../lib/config';
import { confirm } from '../../lib/dialog';
import { date } from '../../lib/locale';
import { speakUp } from '../../lib/speakUp';
import { usePulled } from '../../lib/usePulled';
import { S } from '../../theme/tokens';
import { CC } from '../theme';
import { CAvatar, CBtn, CCard, CHeader, CInput, CNotReady, CRow, CScreen, CSegmented, ct, useCToast } from '../ui';
import { chat, useChat } from '../useChat';
import { useShown } from '../vault';
import { ChatMedia } from './ChatMedia';

const K = 'app.chat.screens.HushPerson.';
type Tab = 'media' | 'files' | 'links' | 'groups';
type Page = { user: { id: string; handle: string; name: string; hue: number; bio?: string; avatar?: string | null }; friend: boolean; pending: boolean; me: boolean; line: { text?: string } | null; since: number | null; groups: { id: string; title: string }[]; glow: boolean; aiPerson: boolean; request: { id: string; text: string } | null };

function HushPersonPage({ route, navigation }: any) {
  const id = String(route.params?.id ?? ''); const pageOn = useSwitch('hushPerson'), askOn = useSwitch('findRequest'); const calls = useFeature('calls'); const me = useSession(s => s.activeId); const ready = useSession(s => s.mode === 'online' && !!s.token);      // opened from a link: the sign-in can come after the page
  const [d, setD] = useState<Page | null>(null); const [err, setErr] = useState<string | null>(null); const [tab, setTab] = useState<Tab>('media'); const [text, setText] = useState(''); const [busy, setBusy] = useState(false); const { toast, show } = useCToast();
  const shown = useShown(); const convs = useChat(s => s.convs); const turn = React.useRef(0);
  const load = () => { if (!id || !online()) return; const n = ++turn.current; const mine = scope(); setErr(null); call<Page>('GET', `/people/${encodeURIComponent(id)}/hush`).then(r => { if (n === turn.current && same(mine)) setD(r); }).catch((e: any) => { if (n === turn.current) setErr(e?.message ?? ''); }); };
  useEffect(() => { setD(null); load(); return () => { turn.current++; }; }, [id, me, ready, pageOn, askOn]);   // eslint-disable-line react-hooks/exhaustive-deps
  usePulled(load);
  if (!pageOn && !askOn) return <CNotReady what={$t(K + 'title', 'Profile')} why={$t('app.screens.GlowLists.not_on_yet', "This isn't switched on yet.")} />;
  if (!d) return <CScreen><CHeader title={$t(K + 'title', 'Profile')} /><Text accessibilityLiveRegion="polite" style={ct.small}>{err ?? $t(K + 'loading', 'Loading…')}</Text>{err !== null ? <CBtn small kind="ghost" title={$t(K + 'retry', 'Try again')} onPress={load} /> : null}</CScreen>;
  const u = d.user; const at = '@' + u.handle.replace(/^@/, ''); const conv = convs.find(c => !c.group && !c.self && !c.request && c.members[0]?.id === id && shown(c.id)); const groups = d.groups.filter(g => shown(g.id) && !convs.find(c => c.id === g.id)?.locked);
  const bad = (e: any) => show(e?.message ?? $t(K + 'failed', 'That did not work. Try again.'), true);
  const run = (go: () => Promise<any>, ok?: string) => { if (busy) return; setBusy(true); go().then(() => { if (ok) show(ok); load(); }).catch(bad).finally(() => setBusy(false)); };
  const write = () => run(async () => { const c = await chat.newConv([id]); navigation.navigate('ChatRoom', { id: c.id }); });
  const ring = (media: 'audio' | 'video') => () => navigation.navigate('Call', { peer: { id: u.id, name: u.name, handle: u.handle, hue: u.hue, avatar: u.avatar }, media });
  const blockAndReport = async (rid: string) => { if (!(await confirm({ title: $t(K + 'block_ask', 'Block {who} and report this request?').replace('{who}', u.name), message: $t(K + 'block_why', 'They are not told. You can unblock them later.'), ok: $t(K + 'block_ok', 'Block and report'), destructive: true }))) return;
    run(async () => { await speakUp(call, me, { category: 'harassment', targetType: 'user', targetId: u.id, details: d.request?.text ? `Friend request: ${d.request.text}` : 'Friend request' }); await chat.answer(rid, false).catch(() => {}); await block(u.id, true); navigation.goBack(); }, $t(K + 'blocked', 'Blocked and reported')); };
  const tabs: [Tab, string][] = [['media', $t(K + 'media', 'Media')], ['files', $t(K + 'files', 'Files')], ['links', $t(K + 'links', 'Links')], ['groups', $t(K + 'groups', 'Groups')]];
  const sub = d.friend ? [d.since ? $t(K + 'since', 'Friends since {when}').replace('{when}', date(d.since, { month: 'long', year: 'numeric' })) : $t(K + 'friends', 'Friends'), groups.length ? (groups.length === 1 ? $t(K + 'one_group', '1 group together') : $t(K + 'n_groups', '{n} groups together').replace('{n}', String(groups.length))) : ''].filter(Boolean).join('\n') : u.bio;
  return <View style={{ flex: 1 }}><CScreen>
    <CHeader title={u.name} mark={<Seals of={u as any} side="hush" size={17} />} sub={at} />
    {d.line?.text ? <View style={{ alignSelf: 'flex-start', maxWidth: '92%', backgroundColor: CC.surface, borderColor: CC.line, borderWidth: 1, borderRadius: 18, borderBottomLeftRadius: 6, paddingHorizontal: vsp(14), paddingVertical: vsp(10), marginBottom: S.sm }}><Text style={[ct.h3, { fontSize: vfs(15) }]}>{d.line.text}</Text></View> : null}
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 14, marginBottom: S.md }}><CAvatar name={u.name} h={u.hue} size={84} uri={u.avatar} /><View style={{ flex: 1 }}>{sub ? <Text style={[ct.small, { lineHeight: 19 }]}>{sub}</Text> : null}</View></View>
    {d.friend && u.bio ? <Text style={[ct.small, { color: CC.ink, marginBottom: S.md }]}>{u.bio}</Text> : null}
    {d.aiPerson ? <Text style={[ct.small, { marginBottom: S.md }]}>{$t('app.screens.ProfileParts.ai', 'This profile shows an AI-made person')}</Text> : null}
    {d.me ? null : d.friend ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginBottom: S.lg }}>
      <CBtn small icon="chats" title={$t(K + 'message', 'Message')} disabled={busy} onPress={write} />{calls ? <><CBtn small kind="ghost" icon="phone" title={$t(K + 'call', 'Call')} onPress={ring('audio')} /><CBtn small kind="ghost" icon="video" title={$t(K + 'video', 'Video')} onPress={ring('video')} /></> : null}</View>
      : d.request ? <CCard style={{ marginBottom: S.md }}><Text accessibilityRole="header" style={ct.h3}>{$t(K + 'asks', '{who} wants to be friends').replace('{who}', u.name)}</Text>{d.request.text ? <Text style={[ct.small, { color: CC.ink, marginTop: 6 }]}>{d.request.text}</Text> : null}
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}><CBtn small title={$t(K + 'accept', 'Accept')} disabled={busy} onPress={() => run(() => chat.answer(d.request!.id, true), $t(K + 'now_friends', 'You are friends now'))} /><CBtn small kind="ghost" title={$t(K + 'delete', 'Delete')} disabled={busy} onPress={() => run(() => chat.answer(d.request!.id, false), $t(K + 'deleted', 'Request deleted'))} />
          <CBtn small kind="ghost" title={$t(K + 'block_ok', 'Block and report')} disabled={busy} onPress={() => { blockAndReport(d.request!.id).catch(bad); }} /></View></CCard>
      : d.pending ? <CCard style={{ marginBottom: S.md }}><Text style={ct.small}>{$t(K + 'waiting', 'Your request waits for an answer.')}</Text></CCard>
      : <CCard style={{ marginBottom: S.md }}>
        {askOn ? <><CInput label={$t(K + 'say', 'Say who you are')} value={text} onChangeText={setText} maxLength={200} multiline placeholder={$t(K + 'say_eg', 'Hi, we met at the film club')} /><Text style={[ct.small, { marginBottom: S.md }]}>{$t(K + 'only_one', 'One request with a few words. No photos, links or calls until {who} says yes.').replace('{who}', u.name.split(' ')[0])}</Text></> : null}
        <CBtn title={$t(K + 'send', 'Send request')} disabled={busy} onPress={() => run(async () => { await chat.friendRequest(at, askOn ? text.trim() : undefined); setText(''); }, $t(K + 'sent', 'Request sent'))} /></CCard>}
    {pageOn && d.friend ? <><CSegmented options={tabs.map(([key, label]) => ({ key, label }))} value={tab} onChange={setTab} style={{ marginBottom: S.md }} />
      {tab === 'groups' ? groups.length ? <CCard>{groups.filter(g => shown(g.id)).map(g => <CRow key={g.id} icon="friends" title={g.title} onPress={() => navigation.navigate('ChatRoom', { id: g.id })} />)}</CCard> : <Text style={ct.small}>{$t(K + 'no_groups', 'No groups together.')}</Text>
        : !conv ? <Text style={ct.small}>{$t(K + 'no_chat', 'Nothing shared yet.')}</Text> : conv.locked ? <Text style={ct.small}>{$t(K + 'locked', 'This chat is locked. Open the chat to see what is in it.')}</Text>
        : <ChatMedia key={conv.id} navigation={navigation} route={{ ...route, params: { id: conv.id, title: u.name, inside: tab } }} />}</> : null}
    {d.me || d.request ? null : <CCard style={{ marginTop: S.md }}><CRow icon="shield" title={$t('app.chat.ChatSafety.report_or_block', 'Report or block')} onPress={() => navigation.navigate('SpeakUp', { target: { type: 'user', id: u.id } })} /></CCard>}
    {d.glow ? <CCard style={{ marginTop: S.md }}><CRow icon="star" title={$t(K + 'glow', 'Glow profile')} sub={$t(K + 'glow_by', 'Linked by {who}').replace('{who}', u.name.split(' ')[0])} onPress={() => navigation.navigate('CreatorProfile', { id: u.id })} /></CCard> : null}
  </CScreen>{toast}</View>;
}
/** Opened without its item (an old link): a plain sentence instead of an empty page. */
export const HushPerson = withParams(HushPersonPage, ['id'], 'Profile');
