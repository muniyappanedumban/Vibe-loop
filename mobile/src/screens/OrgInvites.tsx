// Workspace invitations: a business asks you to join its workspace, you accept or decline; here you can also leave the one you are in.
// Server: GET /org/invites, POST /org/invites/{orgId}/accept | decline, GET /org, DELETE /org/members/{me}.
import { sayWith } from '../lib/sayWith';
import { t as $t } from '../lib/config';
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { Screen, Header, Card, Btn, Section, LoadError, useToast } from '../components/UI';
import { BirthDateCard } from '../components/BirthDateCard';
import { SkeletonCard } from '../lib/motion';
import { S, T } from '../theme/tokens';
import { ApiError, call, online, useSession } from '../lib/api';
import { date } from '../lib/locale';

type Invite = { orgId: string; orgName: string; role: string; department?: string | null; by: string; at: number };
type Org = { orgId: string; name: string; myRole: string };
const roleName = (r: string) => r.replace(/_/g, ' ').replace(/^./, c => c.toUpperCase());
const words = (e: any) => e?.message ?? $t("app.screens.OrgInvites.something_went_wrong", "Something went wrong. Try again.");

/** Another account starts afresh: nothing of the last one's stays on the screen. */
export function OrgInvites() { const me = useSession(s => s.activeId); return <Invitations key={me ?? ''} me={me} />; }

function Invitations({ me }: { me: string | null }) {
  const { toast, show } = useToast(); const [items, setItems] = useState<Invite[] | null>(null); const [org, setOrg] = useState<Org | null>(null); const [err, setErr] = useState<string | null>(null);
  const [why, setWhy] = useState<{ id: string; text: string; age: boolean } | null>(null); const [sure, setSure] = useState(false); const [busy, setBusy] = useState(false); const going = useRef(false);
  const load = useCallback(async () => {
    if (!online()) return setErr($t("app.screens.OrgInvites.sign_in_to_see", "Sign in to see your invitations."));
    setErr(null);
    try {
      const [i, o] = await Promise.all([call<{ items: Invite[] }>('GET', '/org/invites'), call<Org>('GET', '/org').catch(e => { if (e instanceof ApiError && e.status === 404) return null; throw e; })]);      // 404: in no workspace
      setItems(i.items); setOrg(o);
    } catch (e) { setErr(words(e)); }
  }, []);
  useEffect(() => { load(); }, [load]);
  const once = async (f: () => Promise<void>) => { if (going.current) return; going.current = true; setBusy(true); try { await f(); } finally { going.current = false; setBusy(false); } };
  const answer = (i: Invite, yes: boolean) => once(async () => {
    setWhy(null);
    try { await (yes ? call('POST', `/org/invites/${i.orgId}/accept`) : call('POST', `/org/invites/${i.orgId}/decline`)); show(yes ? $t("app.screens.OrgInvites.you_joined", "You joined the workspace") : $t("app.screens.OrgInvites.declined", "Invitation declined")); await load(); }
    catch (e) {
      if (e instanceof ApiError && e.status === 404) { show(words(e), 'err'); await load(); }      // taken back meanwhile
      else setWhy({ id: i.orgId, text: words(e), age: e instanceof ApiError && e.status === 403 });
    }
  });
  const leave = () => once(async () => {
    try { await call('DELETE', `/org/members/${me}`); show($t("app.screens.OrgInvites.you_left", "You left the workspace")); setWhy(null); await load(); }
    catch (e) { show(words(e), 'err'); } finally { setSure(false); }
  });
  return <View style={{ flex: 1 }}><Screen>
    <Header title={$t("app.screens.OrgInvites.workspaces", "Workspaces")} sub={$t("app.screens.OrgInvites.join_only_if_you_know", "Join a business only if you know it")} />
    {err ? <LoadError msg={err} onRetry={load} /> : !items ? <SkeletonCard media={false} /> : <>
      {org ? <Section title={$t("app.screens.OrgInvites.your_workspace", "Your workspace")}><Card>
        <Text style={T.h3}>{org.name}</Text><Text style={T.small}>{roleName(org.myRole)}</Text>
        {org.myRole === 'owner' ? null : sure ? <><Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.OrgInvites.leave_this_workspace", "Leave this workspace? You can only come back with a new invitation.")}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}><Btn small kind="danger" title={$t("app.screens.OrgInvites.leave", "Leave")} disabled={busy} onPress={leave} /><Btn small kind="ghost" title={$t("app.screens.OrgInvites.stay", "Stay")} disabled={busy} onPress={() => setSure(false)} /></View></>
          : <Btn small kind="ghost" title={$t("app.screens.OrgInvites.leave_workspace", "Leave workspace")} disabled={busy} onPress={() => setSure(true)} style={{ marginTop: S.sm, alignSelf: 'flex-start' }} />}
      </Card></Section> : null}
      <Section title={$t("app.screens.OrgInvites.invitations", "Invitations")}>
        {!items.length ? <Card><Text style={T.small}>{$t("app.screens.OrgInvites.no_invitations", "No invitations waiting.")}</Text></Card> : null}
        {items.map(i => <Card key={i.orgId} style={{ marginBottom: S.sm }}>
          <Text style={T.h3}>{i.orgName}</Text>
          <Text style={T.small}>{[roleName(i.role), i.department, date(i.at)].filter(Boolean).join(' · ')}</Text>
          <Text style={T.small}>{sayWith($t('app.screens.OrgInvites.invited_by', "Invited by {x}"), i.by)}</Text>
          <Text style={[T.small, { marginTop: S.sm }]}>{$t("app.screens.OrgInvites.members_see", "If you join, its members see your name and LoopVib ID.")}</Text>
          {why?.id === i.orgId ? <Text accessibilityRole="alert" style={[T.body, { marginTop: S.sm }]}>{why.text}</Text> : null}
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.sm }}>
            <Btn small title={$t("app.screens.OrgInvites.accept", "Accept")} disabled={busy} onPress={() => answer(i, true)} />
            <Btn small kind="ghost" title={$t("app.screens.OrgInvites.decline", "Decline")} disabled={busy} onPress={() => answer(i, false)} />
          </View>
        </Card>)}
        {why?.age ? <BirthDateCard show={show} /> : null}
      </Section></>}
  </Screen>{toast}</View>;
}
