/* R172 Friends & Connections (owner approved the preview, 5 Dec; tab vibeloop6). features.connectionsCenter, strict OFF.
   ONE screen for Hush and Glow, reusing what exists: friends and requests (/friends), follows (/users/{id}/followers|following),
   contact matching (FindByNumber, features.contactMatch), nearby (Orbit; admin-only), blocks (HushBlocked). New here: counts,
   cancel a sent request, remove a follower, mutual friends. Invite = the phone's share sheet only; LoopVib sends no texts. */
import React, { useEffect, useState } from 'react';
import { Share, Text, View } from 'react-native';
import { call, online, useSession } from '../lib/api';
import { useNewest } from '../lib/newest';
import { siteBase } from '../lib/links';
import { t as $t, useConfig } from '../lib/config';
import { nextStep } from '../lib/nextStep';
import { TABS, connectionsOn, type Tab } from '../lib/connections';
import { Avatar, Btn, Card, Chip, Header, LoadState, Screen } from '../components/UI';
import { OffNote } from '../components/OffNote';
import { useSimple } from '../lib/simple';
import PeopleSimple from '../chat/screens/PeopleSimple';
import { useSocial } from '../store/useSocial';
import { S, T } from '../theme/tokens';

type P = { id: string; name: string; handle: string; hue?: number };

export function Connections(p: any) { const simple = useSimple(); return simple && online() ? <PeopleSimple {...p} /> : <ConnectionsFull {...p} />; }   // simple version: the one People page
function ConnectionsFull({ navigation }: any) {
  const on = useConfig(s => connectionsOn(s.cfg.features)); const f = useConfig(s => s.cfg.features as any); const me = useSession(s => s.activeId) ?? '';
  const so = useSocial(); const [tab, setTab] = useState<Tab>('requests'); const [counts, setCounts] = useState<Record<string, number>>({});
  const [list, setList] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  const [sure, setSure] = useState<string | null>(null);   // audit #36: unfollow / remove a follower asks once more (tap again)
  const ask = useNewest();      // the requests of the tab before never stand under this tab: their buttons are others
  const load = () => {
    if (!on || !online()) return; setErr(null); setList(null);
    call<any>('GET', '/me/connections').then(setCounts).catch(() => {});
    const p = tab === 'requests' || tab === 'sent' ? call<any>('GET', '/friends').then(r => (tab === 'requests' ? r.incoming : r.outgoing) ?? [])
      : tab === 'followers' || tab === 'following' ? call<any>('GET', `/users/${me}/${tab}`).then(r => r.items ?? r ?? []) : Promise.resolve([]);
    ask(p, setList, (e: any) => { setList([]); setErr(e?.message ?? $t("app.screens.Connections.load_failed", "Couldn't load this list.")); });
  };
  useEffect(load, [on, tab]);   // eslint-disable-line react-hooks/exhaustive-deps
  if (!on) return <Screen><Header title={$t("app.screens.Connections.title", "Connections")} /><OffNote text={$t("app.screens.Connections.off", "Connections isn't available right now.")} of={['connectionsCenter']} /></Screen>;
  const act = (p: Promise<any>, ok: string) => { setBusy(true); setMsg(null); p.then(() => { setMsg(ok); load(); }).catch((e: any) => setMsg(e?.message ?? 'Not done')).finally(() => setBusy(false)); };
  const shown = TABS.filter(t => t.key !== 'nearby' || f?.nearby === true).filter(t => t.key !== 'contacts' || f?.contactMatch === true);
  const person = (x: any): P => x.from ?? x.to ?? x.user ?? x;
  const row = (x: any) => { const p = person(x); return <Card key={x.id ?? p.id} style={{ marginBottom: S.sm, flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: S.sm }}>
    <Avatar name={p.name} hue={p.hue ?? 260} size={40} />
    <View style={{ flexGrow: 1, flexShrink: 1, flexBasis: 140 }}><Text style={[T.body, { fontWeight: '700' }]}>{p.name}</Text><Text style={T.small}>{p.handle}</Text></View>
    {tab === 'requests' ? <><Btn small title={$t("app.screens.Connections.accept", "Accept")} disabled={busy} onPress={() => act(call('POST', `/friends/requests/${x.id}/accept`), $t("app.screens.Connections.now_friends", "You're friends now"))} />
      <Btn small kind="ghost" title={$t("app.screens.Connections.decline", "Decline")} disabled={busy} onPress={() => act(call('POST', `/friends/requests/${x.id}/decline`), $t("app.screens.Connections.declined", "Declined"))} /></> : null}
    {tab === 'sent' ? <Btn small kind="ghost" title={$t("app.screens.Connections.cancel", "Cancel request")} disabled={busy} onPress={() => act(call('POST', `/me/friend-requests/${x.id}/cancel`), $t("app.screens.Connections.cancelled", "Request cancelled"))} /> : null}
    {tab === 'followers' ? <Btn small kind={sure === 'r' + p.id ? 'danger' as any : 'ghost'} title={sure === 'r' + p.id ? $t("app.screens.Connections.remove_sure", "Tap again to remove") : $t("app.screens.Connections.remove", "Remove")} disabled={busy} onPress={() => sure === 'r' + p.id ? (setSure(null), act(call('DELETE', `/me/followers/${p.id}`), $t("app.screens.Connections.removed", "Removed from your followers"))) : setSure('r' + p.id)} /> : null}
    {tab === 'following' ? <Btn small kind={sure === 'u' + p.id ? 'danger' as any : 'ghost'} title={sure === 'u' + p.id ? $t("app.screens.Connections.unfollow_sure", "Tap again to unfollow") : $t("app.screens.Connections.unfollow", "Unfollow")} disabled={busy} onPress={() => { if (sure !== 'u' + p.id) return setSure('u' + p.id); setSure(null); so.follow(p.id); setTimeout(load, 600); }} /> : null}
  </Card>; };
  return <Screen>
    <Header title={$t("app.screens.Connections.title", "Connections")} sub={$t("app.screens.Connections.sub", "Friends, follows and invitations in one place")} />
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: S.md }}>
      {shown.map(t => <Chip key={t.key} label={`${$t(`app.screens.Connections.tab_${t.key}`, t.label)}${counts[t.count ?? ''] ? ` ${counts[t.count!]}` : ''}`} active={tab === t.key} onPress={() => setTab(t.key)} />)}
    </View>
    {tab === 'contacts' ? <Card><Text style={T.body}>{$t("app.screens.Connections.contacts_how", "Find people you know by their phone number. Only people who chose to be findable show; the numbers are checked once and not kept.")}</Text>
      <Btn title={$t("app.screens.Connections.find_contacts", "Find from contacts")} style={{ marginTop: S.sm }} onPress={() => navigation.navigate('FindByNumber')} /></Card>
    : tab === 'nearby' ? <Card><Text style={T.body}>{$t("app.screens.Connections.nearby_how", "Nearby is off until you turn it on. Others see only a rough distance, never where you are.")}</Text>
      <Btn title={$t("app.screens.Connections.open_nearby", "Open Nearby")} style={{ marginTop: S.sm }} onPress={() => navigation.navigate('Orbit')} /></Card>
    : tab === 'invite' ? <Card><Text style={T.body}>{$t("app.screens.Connections.invite_how", "Share LoopVib with someone yourself. LoopVib never sends texts for you.")}</Text>
      <Btn title={$t("app.screens.Connections.invite", "Invite a friend")} style={{ marginTop: S.sm }} onPress={() => { Share.share({ message: $t("app.screens.Connections.invite_link_text", "Join me on LoopVib: {link}").replace('{link}', siteBase() + '/') }).catch(() => {}); }} /></Card>
    : tab === 'blocked' ? <Card><Text style={T.body}>{$t("app.screens.Connections.blocked_how", "People you blocked can't find or reach you.")}</Text>
      <Btn kind="ghost" title={$t("app.screens.Connections.open_blocked", "Blocked accounts")} style={{ marginTop: S.sm }} onPress={() => navigation.navigate('MutedAndBlocked', { module: 'hush' })} /></Card>
    : <>{msg ? <Text style={[T.small, { marginBottom: S.sm }]}>{msg}</Text> : null}
      <LoadState loading={list === null} err={err} onRetry={load} offline={!online()} empty={list && !list.length ? $t("app.screens.Connections.empty", "Nobody here yet.") : null} {...nextStep({ route: 'SearchAll', params: { tab: 'people' }, title: $t('app.next.people', 'Find people') })} />
      {(list ?? []).map(row)}</>}
  </Screen>;
}
