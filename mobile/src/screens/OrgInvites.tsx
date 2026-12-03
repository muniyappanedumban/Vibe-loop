// Invitations to a business workspace (server: routes_org.py /org/invites; its notice leads here). Nobody is a member before they accept.
import { t as $t } from '../lib/config';
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, Row, useToast } from '../components/UI';
import { SkeletonCard } from '../lib/motion';
import { call, useSession } from '../lib/api';
import { scope, same } from '../lib/accountScope';

type Invite = { orgId: string; orgName: string; role: string; department?: string | null; by: string };
const words = (role: string) => role.replace(/_/g, ' ');

export function OrgInvites() {
  const [items, setItems] = useState<Invite[] | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState<string | null>(null); const { toast, show } = useToast();
  const me = useSession(s => s.activeId);
  const load = () => { const who = scope(); call<{ items: Invite[] }>('GET', '/org/invites').then(r => { if (same(who)) { setItems(r.items ?? []); setErr(null); } }).catch(e => { if (same(who)) setErr(e.message); }); };
  useEffect(() => { setItems(null); setErr(null); setBusy(null); load(); }, [me]);   // another account: its own invitations, never the last one's
  const answer = async (i: Invite, accept: boolean) => {
    if (busy) return;
    const who = scope(); setBusy(i.orgId);
    try {
      await (accept ? call('POST', `/org/invites/${i.orgId}/accept`) : call('POST', `/org/invites/${i.orgId}/decline`));
      if (!same(who)) return;
      setItems(x => (x ?? []).filter(y => y.orgId !== i.orgId)); show(accept ? $t("app.screens.OrgInvites.joined", "You joined the workspace") : $t("app.screens.OrgInvites.declined", "Invitation declined"));
    } catch (e: any) { if (same(who)) { show(e.message, 'err'); load(); } } finally { if (same(who)) setBusy(null); }
  };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.OrgInvites.title", "Workspace invitations")} sub={$t("app.screens.OrgInvites.sub", "You join only if you accept")} />
      {err ? <Card><Text style={T.small}>{err}</Text><Btn small kind="ghost" title={$t("app.screens.OrgInvites.try_again", "Try again")} style={{ marginTop: 8, alignSelf: 'flex-start' }} onPress={load} /></Card> : !items ? <SkeletonCard media={false} /> :
        !items.length ? <Card><Text style={T.small}>{$t("app.screens.OrgInvites.none", "No invitations right now.")}</Text></Card> :
        items.map(i => (
          <Card key={i.orgId} style={{ marginBottom: S.md }}>
            <Row icon="users" title={i.orgName} sub={[words(i.role), i.department, i.by].filter(Boolean).join(' · ')} />
            <View style={{ flexDirection: 'row', gap: 8, marginTop: 10 }}>
              <Btn small title={$t("app.screens.OrgInvites.accept", "Accept")} icon="check" disabled={!!busy} onPress={() => answer(i, true)} />
              <Btn small kind="ghost" title={$t("app.screens.OrgInvites.decline", "Decline")} icon="close" disabled={!!busy} onPress={() => answer(i, false)} />
            </View>
          </Card>))}
    </Screen>{toast}</View>
  );
}
