/* Gap L1557 creator team roles (tab vibeloop6): a creator gives people a role on their account. viewer sees insights, analyst also
   exports them, editor also edits the creator's Drops. Nobody on the team posts as the creator, reads messages or touches money.
   features.creatorTeams, strict OFF (route wrapped in needs() in App.tsx). Server: backend/app/creator_team.py. */
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { call, online } from '../lib/api';
import { t as $t, useSwitch } from '../lib/config';
import { Btn, Card, Chip, Field, Header, Screen } from '../components/UI';
import { C, S, T } from '../theme/tokens';

type Role = 'viewer' | 'analyst' | 'editor';
type Row = { id: string; handle: string; name: string; role: Role; status: 'invited' | 'accepted' };
const ROLES: Role[] = ['viewer', 'analyst', 'editor'];
const roleWord = (r: Role) => (r === 'viewer' ? $t('app.screens.CreatorTeam.viewer', 'Viewer: sees insights')
  : r === 'analyst' ? $t('app.screens.CreatorTeam.analyst', 'Analyst: sees and exports insights') : $t('app.screens.CreatorTeam.editor', 'Editor: insights, and your Drops’ photos and edits (never the caption)'));
const cleanHandle = (h: string) => h.trim().replace(/^@/, '').slice(0, 40);

export function CreatorTeam() {
  const roomOn = useSwitch('creatorRooms');   // L754 (OFF = as before)
  const [d, setD] = useState<{ team: Row[]; on: Row[]; max: number } | null>(null); const [err, setErr] = useState<string | null>(null);
  const [handle, setHandle] = useState(''); const [role, setRole] = useState<Role>('viewer'); const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const load = () => { if (!online()) return; setErr(null); call<any>('GET', '/me/team').then(setD).catch((e: any) => { setD(null); setErr(e?.message ?? $t('app.screens.CreatorTeam.load_failed', "Couldn't load your team.")); }); };
  useEffect(load, []);
  const go = (p: Promise<any>, ok: string) => { setBusy(true); setMsg(null); p.then(() => { setMsg({ ok: true, t: ok }); load(); }).catch((e: any) => setMsg({ ok: false, t: e?.message ?? $t('app.screens.CreatorTeam.not_done', 'That didn’t work. Try again.') })).finally(() => setBusy(false)); };
  return <Screen>
    <Header title={$t('app.screens.CreatorTeam.title', 'Creator team')} sub={$t('app.screens.CreatorTeam.sub', 'People who help with your account. They never post as you or see your messages.')} />
    {err ? <Card><Text accessibilityRole="alert" style={[T.small, { color: C.danger }]}>{err}</Text><Btn small kind="ghost" title={$t('app.screens.CreatorTeam.retry', 'Try again')} onPress={load} style={{ marginTop: S.sm }} /></Card> : null}
    <Card>
      <Text style={T.h3}>{$t('app.screens.CreatorTeam.your_team', 'Your team')}</Text>
      {!d?.team.length ? <Text style={[T.small, { marginTop: S.sm }]}>{$t('app.screens.CreatorTeam.none', 'Nobody is on your team yet.')}</Text>
        : d.team.map(x => <View key={x.id} style={{ marginTop: S.sm, gap: 4 }}>
          <Text style={T.body}>{x.name} (@{x.handle}) · {x.status === 'accepted' ? roleWord(x.role) : $t('app.screens.CreatorTeam.waiting', 'waiting for a yes')}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
            {ROLES.map(r => <Chip key={r} label={r} active={x.role === r} onPress={() => x.role !== r && go(call('PATCH', `/me/team/${x.id}`, { role: r }), $t('app.screens.CreatorTeam.role_changed', 'Role changed'))} />)}
            <Btn small kind="ghost" title={$t('app.screens.CreatorTeam.remove', 'Remove')} disabled={busy} onPress={() => go(call('DELETE', `/me/team/${x.id}`), $t('app.screens.CreatorTeam.removed', 'Removed from your team'))} />
          </View>
        </View>)}
      {roomOn && d?.team.some(x => x.status === 'accepted') ? <Btn small kind="ghost" style={{ marginTop: S.sm }} disabled={busy} title={$t('app.screens.CreatorTeam.room', 'Open a room with your team')}
        onPress={() => go(call('POST', '/me/team/room', {}), $t('app.screens.CreatorTeam.room_made', 'Room made. It’s in Hush.'))} /> : null}
    </Card>
    <Card style={{ marginTop: S.md }}>
      <Field label={$t('app.screens.CreatorTeam.invite_label', 'Add by @ID')} value={handle} onChangeText={setHandle} autoCapitalize="none" />
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: S.sm }}>{ROLES.map(r => <Chip key={r} label={r} active={role === r} onPress={() => setRole(r)} />)}</View>
      <Text style={[T.small, { marginTop: 4 }]}>{roleWord(role)}</Text>
      <Btn title={$t('app.screens.CreatorTeam.invite', 'Invite')} disabled={busy || !cleanHandle(handle) || (d ? d.team.length >= d.max : false)} style={{ marginTop: S.sm }}
        onPress={() => go(call('POST', '/me/team/invite', { handle: cleanHandle(handle), role }), $t('app.screens.CreatorTeam.invited', 'Invited. They get one notice.'))} />
    </Card>
    {d?.on.length ? <Card style={{ marginTop: S.md }}>
      <Text style={T.h3}>{$t('app.screens.CreatorTeam.teams_im_on', 'Teams you’re on')}</Text>
      {d.on.map(x => <View key={x.id} style={{ marginTop: S.sm, gap: 4 }}>
        <Text style={T.body}>{x.name} (@{x.handle}) · {roleWord(x.role)}</Text>
        <View style={{ flexDirection: 'row', gap: S.sm }}>
          {x.status === 'invited' ? <Btn small title={$t('app.screens.CreatorTeam.yes', 'Yes, join')} disabled={busy} onPress={() => go(call('POST', `/me/team/of/${x.id}/accept`), $t('app.screens.CreatorTeam.joined', 'You joined the team'))} /> : null}
          <Btn small kind="ghost" title={x.status === 'invited' ? $t('app.screens.CreatorTeam.no', 'No thanks') : $t('app.screens.CreatorTeam.leave', 'Leave')} disabled={busy}
            onPress={() => go(call('DELETE', `/me/team/of/${x.id}`), $t('app.screens.CreatorTeam.left', 'Done'))} />
        </View>
      </View>)}
    </Card> : null}
    {msg ? <Text accessibilityRole={msg.ok ? undefined : 'alert'} style={[T.small, { marginTop: S.sm, color: msg.ok ? C.ink : C.danger }]}>{msg.t}</Text> : null}
  </Screen>;
}
