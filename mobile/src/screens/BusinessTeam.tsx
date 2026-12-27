// R169 §9 / owner directive §8: the business team on the phone (server: backend/app/routes_org.py /org, /org/members). Owner and admins only.
// Same roles as the web team page; an invite goes to the person, who accepts it in Workspace invitations.
import { t as $t, useSwitch } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { S, T } from '../theme/tokens';
import { Avatar, Btn, Chip, Field, Header, LoadState, Row, Screen, Section, Tag, useToast } from '../components/UI';
import { Card } from '../components/CompactCard';
import { call } from '../lib/api';
import { confirm } from '../lib/dialog';

type Member = { userId: string; handle: string | null; name: string | null; role: string };
type Org = { orgId: string; myRole: string; seats: number; seatsUsed: number; members: Member[]; invites: { userId: string; handle: string; role: string }[] };
const ROLES = ['admin', 'campaign_manager', 'creative_editor', 'analyst', 'lead_operator', 'billing_manager', 'read_only'];
const said = (r: string) => r.replace(/_/g, ' ').replace(/^./, c => c.toUpperCase());

export function BusinessTeam() {
  const looped = useSwitch('loopLook'); const { toast, show } = useToast(); const [o, setO] = useState<Org | null>(null); const [no, setNo] = useState<string | null>(null);
  const [handle, setHandle] = useState(''); const [role, setRole] = useState('read_only'); const [busy, setBusy] = useState(false);
  const load = () => { setNo(null); return call<Org>('GET', '/org').then(setO).catch(e => setNo(e?.message ?? $t('app.common.not_available', 'Not available'))); };
  useEffect(() => { load(); }, []);
  const invite = async () => { if (busy || !handle.trim()) return; setBusy(true);
    try { setO(await call<Org>('POST', '/org/members', { handle: handle.trim(), role })); setHandle(''); show($t('app.screens.BusinessTeam.invited', 'Invited. They accept it in their app.')); } catch (e: any) { show(e?.message ?? $t('app.common.not_sent', 'Not sent'), 'err'); } finally { setBusy(false); } };
  const remove = async (m: Member) => { if (!await confirm({ title: $t('app.screens.BusinessTeam.remove_q', 'Remove from the team?'), message: m.name ?? m.handle ?? '', ok: $t('app.screens.BusinessTeam.remove', 'Remove'), cancel: $t('app.screens.BusinessTeam.keep', 'Keep') })) return;
    try { await call('DELETE', `/org/members/${encodeURIComponent(m.userId)}`); load(); } catch (e: any) { show(e?.message ?? $t('app.common.not_removed', 'Not removed'), 'err'); } };
  const boss = o && ['owner', 'admin'].includes(o.myRole);
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t('app.screens.BusinessTeam.title', 'Team')} sub={o ? `${o.seatsUsed} / ${o.seats} ${$t('app.screens.BusinessTeam.seats', 'seats used')}` : undefined} />
    {!o ? <LoadState loading={!no} err={no} onRetry={load} /> : <>
      <Section title={$t('app.screens.BusinessTeam.members', 'Members')}><Card>{o.members.map(m => <View key={m.userId} style={{ flexDirection: 'row', alignItems: 'center', gap: S.md }}>{looped ? <Avatar name={m.name ?? m.handle ?? m.userId} size={48} /> : null}<View style={{ flex: 1 }}><Row icon={looped ? undefined : 'user'} title={m.name ?? m.handle ?? m.userId} sub={said(m.role)}
        right={boss && m.role !== 'owner' ? <Btn small kind="ghost" title={$t('app.screens.BusinessTeam.remove', 'Remove')} onPress={() => remove(m)} /> : undefined} /></View></View>)}</Card></Section>
      {o.invites.length ? <Section title={$t('app.screens.BusinessTeam.waiting', 'Invited, not accepted yet')}><Card>{o.invites.map(i => <Row key={i.userId} icon="send" title={i.handle} right={<Tag label={said(i.role)} />} />)}</Card></Section> : null}
      {boss ? <Section title={$t('app.screens.BusinessTeam.invite', 'Invite someone')}><Card>
        <Field label={$t('app.screens.BusinessTeam.handle', 'Their @ID')} value={handle} maxLength={60} autoCapitalize="none" onChangeText={setHandle} />
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginBottom: S.sm }}>{ROLES.filter(r => r !== 'admin' || o.myRole === 'owner').map(r => <Chip key={r} label={$t(`app.screens.BusinessTeam.r_${r}`, said(r))} active={role === r} onPress={() => setRole(r)} />)}</View>
        <Text style={[T.small, { marginBottom: S.sm }]}>{$t('app.screens.BusinessTeam.adults', 'Team seats are for adults. They accept the invite in Workspace invitations.')}</Text>
        <Btn title={$t('app.screens.BusinessTeam.send', 'Send invite')} disabled={busy || !handle.trim()} onPress={invite} /></Card></Section> : null}
    </>}
  </Screen>{toast}</View>;
}
