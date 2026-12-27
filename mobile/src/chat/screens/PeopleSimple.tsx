// Simple version, duplicates row 13 (owner, 13 Dec): one People page for Hush and Glow. Friends (with the requests that wait for an answer
// on top), followers and people you follow are its three sections; the search box adds people. Tap a friend to write; "⋯" holds everything else. Same server and same actions as the classic
// Squad and Connections pages, which stay as they are while features.simpleMode is off.
import { AlsoHere } from '../../components/AlsoHere';
import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Steps } from '../../components/Steps';
import { Share, Text, View } from 'react-native';
import { call, online, useSession } from '../../lib/api';
import { same, scope } from '../../lib/accountScope';
import { t as $t, useConfig } from '../../lib/config';
import { nextStep } from '../../lib/nextStep';
import { connectionsOn } from '../../lib/connections';
import { confirm } from '../../lib/dialog';
import { vibeCircleOn } from '../../lib/vibeModules';
import { useSocial } from '../../store/useSocial';
import { S } from '../../theme/tokens';
import type { ChatIconName } from '../ChatIcon';
import { CAvatar, CBtn, CCard, CHeader, CIconBtn, CRow, CScreen, CSegmented, ct, useCToast, when } from '../ui';
import { FriendCodeCard } from '../FriendCode';
import { PartEnd } from '../PartEnd';
import { FriendRows } from '../../components/engines/FriendRows';
import { LitWindows } from '../../components/engines/live27/roadChat';
import { PeopleFinder } from '../PeopleFinder';
import type { Person } from '../people';
import { asker } from '../sealGate';
import { chat, useChatParts } from '../useChat';
import { VibeLinkCard } from '../VibeLinkCard';

const K = 'app.chat.screens.PeopleSimple.';
export type Section = 'friends' | 'followers' | 'following';
type List = { items: Person[]; next: number | null; total: number };
const at = (h: string) => '@' + h.replace(/^@/, '');
const face = (p: { name: string; hue?: number | null; avatar?: string | null }) => <CAvatar name={p.name} h={p.hue ?? 180} size={40} uri={p.avatar} />;

export default function PeopleSimple({ navigation }: { navigation: any }) {
  const st = useChatParts('friends', 'incoming', 'outgoing'); const me = useSession(s => s.activeId) ?? ''; const f = useConfig(s => s.cfg.features as any);
  const { toast, show } = useCToast(); const [tab, setTab] = useState<Section>('friends'); const [more, setMore] = useState(false); const [menu, setMenu] = useState<string | null>(null);
  const [list, setList] = useState<List | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const turn = useRef(0);
  const follows = tab === 'followers' || tab === 'following';
  // an answer for another section or another account is dropped
  const load = (from = 0) => { if (!follows || !me) return; const n = ++turn.current; const mine = scope(); const now = () => n === turn.current && same(mine); setErr(null); if (!from) setList(null);
    call<List>('GET', `/users/${encodeURIComponent(me)}/${tab}?cursor=${from}`).then(r => { if (now()) setList(l => ({ ...r, items: from && l ? [...l.items, ...r.items] : r.items })); }).catch((e: any) => { if (now()) setErr(e?.message ?? $t(K + 'failed', 'That did not work. Try again.')); }); };
  useEffect(() => { load(); return () => { turn.current++; }; }, [tab, me]);   // eslint-disable-line react-hooks/exhaustive-deps
  const fail = (e: any) => show(e?.message ?? $t(K + 'failed', 'That did not work. Try again.'), true);
  const run = (go: () => Promise<any>, ok: string) => { if (busy) return; setBusy(true); go().then(() => show(ok)).catch(fail).finally(() => setBusy(false)); };
  const write = (id: string) => { if (busy) return; setBusy(true); chat.newConv([id]).then(c => navigation.navigate('ChatRoom', { id: c.id })).catch(fail).finally(() => setBusy(false)); };
  const askOn = f?.findRequest === true; const pageOn = f?.hushPerson === true;
  const profile = (id: string) => navigation.navigate(pageOn || askOn ? 'HushPerson' : 'CreatorProfile', { id });
  const unfriend = (id: string, name: string) => asker.ask(`${$t(K + 'remove_ask', 'Remove this friend? They are not told:')} ${name}`, $t(K + 'remove', 'Remove friend'), $t(K + 'remove_ok', 'Remove')).then(yes => { if (yes) run(() => chat.unfriend(id), $t(K + 'removed', 'Friend removed')); });
  const unfollow = async (p: Person) => { if (!(await confirm({ title: `${$t(K + 'unfollow', 'Unfollow')} ${p.name}?`, message: $t(K + 'unfollow_why', 'Their posts leave your feed. They are not told.'), ok: $t(K + 'unfollow', 'Unfollow'), destructive: true }))) return;
    // the server answers what is true now; "Unfollowed" is said only when it is
    run(async () => { const r = await call<{ on?: boolean; state?: string }>('POST', `/edges/follow/${encodeURIComponent(p.id)}`); load(); if (r?.on || r?.state === 'following') throw new Error($t(K + 'failed', 'That did not work. Try again.'));
      useSocial.setState(s => ({ following: s.following.filter(x => x !== p.id) })); }, $t(K + 'unfollowed', 'Unfollowed')); };
  const dropFollower = async (p: Person) => { if (!(await confirm({ title: `${$t(K + 'drop', 'Remove follower')}: ${p.name}?`, message: $t(K + 'drop_why', 'They are not told, and they can follow you again.'), ok: $t(K + 'remove_ok', 'Remove'), destructive: true }))) return;
    run(async () => { await call('DELETE', `/me/followers/${encodeURIComponent(p.id)}`); load(); }, $t(K + 'dropped', 'Follower removed')); };
  const isFriend = (id: string) => st.friends.some(x => x.id === id); const asked = (id: string) => st.outgoing.some(o => o.to.id === id);
  const add = (p: Person) => isFriend(p.id) ? undefined : asked(p.id) ? <Text style={ct.small}>{$t(K + 'asked', 'Asked')}</Text>
    : askOn ? <CBtn small title={$t(K + 'request', 'Request')} onPress={() => profile(p.id)} />
    : <CBtn small icon="plus" title={$t(K + 'add', 'Add')} disabled={busy} onPress={() => run(() => chat.friendRequest(at(p.handle)), $t(K + 'sent', 'Friend request sent'))} />;
  const friends = useMemo(() => [...st.friends].sort((a, b) => Number(!!b.bestie) - Number(!!a.bestie)), [st.friends]);
  const privateMe = useSocial(s => s.privacy?.privateAccount === true); const waiting = st.incoming.length; const pal = menu ? st.friends.find(x => x.id === menu) : undefined;
  const nobody = (words: string, step: ReturnType<typeof nextStep> = {}) => <View style={{ alignItems: 'center', marginVertical: S.lg, gap: S.sm }}><Text style={[ct.small, { textAlign: 'center' }]}>{words}</Text>{step.action ? <CBtn small kind="ghost" title={step.action} onPress={step.onAction} /> : null}</View>;

  const body = tab === 'friends' ? <>
      {privateMe ? <CCard style={{ marginBottom: S.md }}><CRow icon="friends" title={$t(K + 'follow_requests', 'People who want to follow you')} onPress={() => navigation.navigate('FollowRequests')} /></CCard> : null}
      {waiting ? <><Text accessibilityRole="header" style={[ct.h3, { marginBottom: S.sm }]}>{$t(K + 'requests', 'Friend requests')}</Text><CCard style={{ marginBottom: S.lg }}>{st.incoming.map(r => <View key={r.id}>
        <CRow lead={face(r.from)} title={r.from.name} sub={r.text || `${at(r.from.handle)} · ${when(r.at)}`} onPress={() => profile(r.from.id)} />
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, paddingBottom: S.md }}><CBtn small title={$t(K + 'accept', 'Accept')} disabled={busy} onPress={() => run(() => chat.answer(r.id, true), $t(K + 'now_friends', 'You are friends now'))} />
          <CBtn small kind="ghost" title={$t(K + 'decline', 'Decline')} disabled={busy} onPress={() => run(() => chat.answer(r.id, false), $t(K + 'declined', 'Declined'))} /></View></View>)}</CCard></> : null}
      {st.friends.length ? <CCard><Steps items={friends} row={p => <CRow key={p.id} lead={face(p)} title={p.name} onPress={() => write(p.id)}
      sub={[at(p.handle), p.bestie ? $t(K + 'bestie', 'Bestie') : '', p.close ? $t(K + 'inner', 'Inner Circle') : ''].filter(Boolean).join(' · ')}
      right={<CIconBtn size={44} name="more" label={`${$t(K + 'more_for', 'More for')} ${p.name}`} onPress={() => setMenu(p.id)} />} />} /></CCard> : <PartEnd part="friends" none={nobody($t(K + 'no_friends', 'No friends yet. Find someone with the box above.'))} />}
      {st.outgoing.length ? <><Text accessibilityRole="header" style={[ct.h3, { marginTop: S.lg, marginBottom: S.sm }]}>{$t(K + 'you_asked', 'You asked')}</Text>
        <CCard>{st.outgoing.map(o => <CRow key={o.id} lead={face(o.to)} title={o.to.name} sub={at(o.to.handle)} onPress={() => profile(o.to.id)}
          right={connectionsOn(f) ? <CBtn small kind="ghost" title={$t(K + 'cancel', 'Cancel')} disabled={busy} onPress={() => run(async () => { await call('POST', `/me/friend-requests/${encodeURIComponent(o.id)}/cancel`); await chat.loadAll(); }, $t(K + 'cancelled', 'Request cancelled'))} /> : undefined} />)}</CCard></> : null}</>
    : err ? <CCard><Text accessibilityRole="alert" style={ct.small}>{err}</Text><CBtn small title={$t(K + 'retry', 'Try again')} onPress={() => load()} /></CCard>
    : !list ? nobody($t(K + 'loading', 'Loading…'))
    : !list.items.length ? nobody(tab === 'followers' ? $t(K + 'no_followers', 'Nobody follows you yet.') : $t(K + 'no_following', 'You follow nobody yet.'), nextStep({ route: 'SearchAll', params: { tab: 'people' }, title: $t('app.next.people', 'Find people') }))
    : <CCard>{list.items.map(p => <CRow key={p.id} lead={face(p)} title={p.name} sub={at(p.handle)} onPress={() => profile(p.id)}
        right={tab === 'following' ? <CBtn small kind="ghost" title={$t(K + 'unfollow', 'Unfollow')} disabled={busy} onPress={() => { unfollow(p).catch(fail); }} />
          : connectionsOn(f) ? <CBtn small kind="ghost" title={$t(K + 'remove_ok', 'Remove')} disabled={busy} onPress={() => { dropFollower(p).catch(fail); }} /> : undefined} />)}
        {list.next != null ? <CBtn small kind="ghost" title={$t(K + 'show_more', 'Show more')} onPress={() => load(list.next!)} /> : null}</CCard>;

  const acts = pal ? [
    ['chats', $t(K + 'write', 'Write a message'), () => write(pal.id)], ['friends', $t(K + 'see_profile', 'See profile'), () => profile(pal.id)],
    ['wave', $t(K + 'wave', 'Wave'), () => run(() => chat.ping(pal.id, 64, 'wave'), $t(K + 'waved', 'You waved'))],
    ['heart', $t(K + 'heart', 'Send a heart'), () => run(() => chat.ping(pal.id, 17, 'heart'), $t(K + 'heart_sent', 'Heart sent'))],
    ['star', pal.bestie ? $t(K + 'not_bestie', 'Remove from Besties') : $t(K + 'make_bestie', 'Make a Bestie'), () => run(() => chat.friendFlag(pal.id, { bestie: !pal.bestie }), $t(K + 'saved', 'Saved'))],
    ['shield', pal.close ? $t(K + 'not_inner', 'Remove from Inner Circle') : $t(K + 'make_inner', 'Add to Inner Circle'), () => run(() => chat.friendFlag(pal.id, { close: !pal.close }), $t(K + 'saved', 'Saved'))],
    ['close', $t(K + 'remove', 'Remove friend'), () => unfriend(pal.id, pal.name)],
  ] as [ChatIconName, string, () => void][] : [];
  const go = (route: string) => () => { setMore(false); navigation.navigate(route); };
  return (
    <View style={{ flex: 1 }}><CScreen onRefresh={() => { load(); return chat.loadAll(); }}>
      <CHeader title={$t(K + 'title', 'People')} right={<View style={{ flexDirection: 'row', gap: S.sm }}>
        <CIconBtn size={44} name="qr" label={$t(K + 'my_code', 'My code')} onPress={() => navigation.navigate('MyCode')} />
        <CIconBtn size={44} name="more" label={$t(K + 'more', 'More')} onPress={() => setMore(!more)} /></View>} />
      {more ? <View style={{ marginBottom: S.md }}>
        <CCard style={{ marginBottom: S.md }}>
          <CRow icon="share" title={$t(K + 'invite', 'Invite a friend')} onPress={() => { setMore(false); Share.share({ message: $t(K + 'invite_text', 'Join me on LoopVib') }).catch(() => {}); }} />
          {vibeCircleOn(f) ? <CRow icon="friends" title={$t('app.screens.VibeCircle.title', 'My Circle')} onPress={go('VibeCircle')} /> : null}
          {f?.nearby === true ? <CRow icon="pin" title={$t(K + 'nearby', 'People nearby')} onPress={go('Orbit')} /> : null}
          <CRow icon="shield" title={$t(K + 'blocked', 'Blocked people')} onPress={() => navigation.navigate('MutedAndBlocked', { module: 'hush' })} />
        </CCard>
        <AlsoHere hush routes={['Connections']} navigation={navigation} />
        <FriendRows navigation={navigation} before={() => setMore(false)} /><LitWindows navigation={navigation} /><FriendCodeCard show={show} /><VibeLinkCard show={show} navigation={navigation} />
      </View> : null}
      <PeopleFinder navigation={navigation} known={false} right={add} onPick={p => (isFriend(p.id) ? write(p.id) : profile(p.id))} after={<>
        <CSegmented style={{ marginBottom: S.md }} value={tab} onChange={setTab} options={[{ key: 'friends' as Section, label: $t(K + 'friends', 'Friends') }, { key: 'followers' as Section, label: $t(K + 'followers', 'Followers') }, { key: 'following' as Section, label: $t(K + 'following', 'Following') }]} />
        {body}</>} />
    </CScreen>
      {pal ? <View accessibilityViewIsModal style={{ position: 'absolute', left: 14, right: 14, bottom: 110 }}><CCard>
        <Text style={[ct.h3, { marginBottom: S.sm }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{pal.name}</Text>
        {acts.map(([i, l, act]) => <CRow key={l} icon={i} title={l} onPress={() => { setMenu(null); act(); }} />)}
        <CBtn small kind="ghost" title={$t(K + 'close', 'Close')} onPress={() => setMenu(null)} />
      </CCard></View> : null}
      {toast}</View>
  );
}
