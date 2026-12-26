// Loop invitations: the creator's one-time code (made by the server), and the page where the invited person uses it.
// Server: loop_invites.py. A code is sent in the body, never in an address.
import { sayWith } from '../lib/sayWith';
import React, { useEffect, useState } from 'react';
import { Share, Text, View } from 'react-native';
import { C, S, T } from '../theme/tokens';
import { Btn, Card, Field, Header, Screen, useToast } from '../components/UI';
import { useTagline } from '../components/Tagline';
import { t as $t } from '../lib/config';
import { call } from '../lib/api';
import { same, scope } from '../lib/accountScope';
import { dateTime } from '../lib/locale';
import { useStore } from '../store/useStore';

type Invite = { code: string; expiresAt: number; used: boolean };
const put = (id: string, invite?: Invite) => useStore.setState(s => ({ loops: s.loops.map(l => l.id === id ? { ...l, invite } : l) }));

/** The creator's card: makes a code, shares it, takes it back. */
export function InviteCard({ id, invite, onClose }: { id: string; invite?: Invite; onClose: () => void }) {
  const inviteLine = useTagline('invite');   // 19 Dec taglines (OFF)
  const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  const run = async (how: 'POST' | 'DELETE') => {
    const mine = scope(); setBusy(true); setErr(null);
    try { const r = await call<any>(how, `/loops/${encodeURIComponent(id)}/invite`); if (same(mine)) { put(id, how === 'POST' ? r : undefined); if (how === 'DELETE') onClose(); } }
    catch (e: any) { if (same(mine)) setErr(e?.message ?? $t("app.screens.LoopInvite.failed", "That didn't work. Try again.")); } finally { setBusy(false); }
  };
  const ok = invite && !invite.used && invite.expiresAt > Date.now();
  useEffect(() => { if (!ok) run('POST'); }, [id]);
  return <Card style={{ marginBottom: S.md }}>
    <Text accessibilityRole="header" style={T.h3}>{$t("app.screens.LoopInvite.title", "Invite one person")}</Text>
    {ok ? <>
      <Text selectable accessibilityLabel={[...invite.code].join(' ')} style={[T.h2, { letterSpacing: 3, color: C.ink, marginVertical: 8 }]}>{invite.code}</Text>
      <Text style={T.small}>{sayWith($t('app.screens.LoopInvite.until', "Works once, until {x}"), dateTime(invite.expiresAt))}</Text>
    </> : invite?.used ? <Text style={[T.small, { marginTop: 6 }]}>{$t("app.screens.LoopInvite.used", "This code was used.")}</Text> : null}
    {err ? <Text accessibilityRole="alert" style={[T.small, { color: C.danger, marginTop: 6 }]}>{err}</Text> : null}
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginTop: 12 }}>
      {ok ? <Btn small icon="link" title={$t("app.screens.LoopInvite.share", "Share")} onPress={() => { Share.share({ message: `${$t("app.screens.LoopInvite.message", "Join my Loop on LoopVib: open Loop Lab, choose 'I have an invite code' and enter")} ${invite.code}${inviteLine ? `\n${inviteLine}` : ''}` }).catch(() => {}); }} /> : null}
      <Btn small kind="ghost" disabled={busy} title={$t("app.screens.LoopInvite.another", "New code")} onPress={() => run('POST')} />
      {ok ? <Btn small kind="ghost" disabled={busy} title={$t("app.screens.LoopInvite.take_back", "Take it back")} onPress={() => run('DELETE')} /> : null}
      <Btn small kind="ghost" title={$t("app.screens.LoopInvite.close", "Close")} onPress={onClose} />
    </View>
  </Card>;
}

type Look = { title: string; by: { name: string; handle: string }; members: number; joined: boolean };
/** Says whose Loop it is before anybody joins. */
export function JoinLoop({ navigation }: any) {
  const [code, setCode] = useState(''); const [look, setLook] = useState<Look | null>(null); const [busy, setBusy] = useState(false); const { toast, show } = useToast();
  const go = async (path: 'look' | 'join') => {
    const mine = scope(); setBusy(true);
    try {
      const r = await call<any>('POST', path === 'look' ? '/loop-invites/look' : '/loop-invites/join', { code }); if (!same(mine)) return;
      if (path === 'look') setLook(r); else navigation.replace('LoopDetail', { id: r.loopId });
    } catch (e: any) { if (same(mine)) { setLook(null); show(e?.message ?? $t("app.screens.LoopInvite.failed", "That didn't work. Try again."), 'err'); } } finally { setBusy(false); }
  };
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.LoopInvite.join_title", "Join a Loop")} sub={$t("app.screens.LoopInvite.join_sub", "With the code its creator gave you")} />
    <Field label={$t("app.screens.LoopInvite.code", "Invite code")} value={code} maxLength={60} autoCapitalize="characters" autoCorrect={false} editable={!busy} onChangeText={x => { setCode(x); setLook(null); }} />
    {look ? <Card style={{ marginBottom: S.md }}><Text style={T.h3}>{look.title}</Text><Text style={[T.small, { marginTop: 4 }]}>{look.by.name} · {look.by.handle} · {look.members} {$t("app.screens.LoopInvite.members", "members")}</Text>
      <Text style={[T.small, { marginTop: 8 }]}>{$t("app.screens.LoopInvite.means", "The creator and members will see your name.")}</Text></Card> : null}
    <Btn disabled={busy || code.replace(/[^a-z0-9]/gi, '').length < 10} onPress={() => go(look ? 'join' : 'look')}
      title={look ? (look.joined ? $t("app.screens.LoopInvite.open", "Open the Loop") : $t("app.screens.LoopInvite.join", "Join")) : $t("app.screens.LoopInvite.next", "Continue")} />
  </Screen>{toast}</View>;
}
