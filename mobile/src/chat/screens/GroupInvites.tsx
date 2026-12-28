import { t as $t } from '../../lib/config';
import { usePulled } from '../../lib/usePulled';
import { Fx, ListSkeleton, useMotion } from '../../lib/motion';
// Group invitations from lead forms (owner spec §11): you joined nothing yet — accept or decline each one. Server: /me/group-invites.
import React, { useCallback, useEffect, useState } from 'react';
import { Text, View, ActivityIndicator } from 'react-native';
import { CScreen, CHeader, CCard, CBtn, useCToast, ct } from '../ui';
import { call } from '../../lib/api';
import { date } from '../../lib/locale';

type Inv = { formId: string; kind: 'group' | 'town'; title: string; expiresAt: number };

export function GroupInvites() {
  const [items, setItems] = useState<Inv[] | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState<string | null>(null);
  const { toast, show } = useCToast(); const moGroup = useMotion('both.lead_to_group');   // R124 (OFF): an invitation from a lead form
  const load = useCallback(() => { setErr(null); call<Inv[]>('GET', '/me/group-invites').then(setItems).catch(e => setErr(e?.message ?? "Couldn't load invitations")); }, []);
  usePulled(() => load());
  useEffect(load, [load]);
  const answer = async (i: Inv, action: 'accept' | 'decline') => {
    setBusy(i.formId);
    try { await (action === 'accept' ? call('POST', `/me/group-invites/${i.formId}/accept`) : call('POST', `/me/group-invites/${i.formId}/decline`)); show(action === 'accept' ? `You joined ${i.title}` : 'Invitation declined'); load(); }
    catch (e: any) { show(e?.message ?? $t('app.chat.screens.GroupInvites.something_went_wrong', 'Something went wrong'), true); } finally { setBusy(null); }
  };
  return (
    <CScreen>
      <CHeader title={$t("app.chat.screens.GroupInvites.invitations", "Invitations")} sub={$t("app.chat.screens.GroupInvites.groups_you_were_invited_to_after_answeri", "Groups you were invited to after answering a form. Nothing changes until you choose.")} />
      {err ? <CCard><Text style={ct.small}>{err}</Text><CBtn small title={$t("app.chat.screens.GroupInvites.retry", "Retry")} onPress={load} /></CCard> : null}
      {!items && !err ? <ListSkeleton hush rows={3} label={$t("app.chat.screens.GroupInvites.loading_invitations", "Loading invitations")} /> : null}
      {items && !items.length ? <CCard><Text style={ct.h3}>{$t("app.chat.screens.GroupInvites.no_invitations", "No invitations")}</Text><Text style={ct.small}>{$t("app.chat.screens.GroupInvites.when_a_business_invites_you_to_its_group", "When a business invites you to its group or Town, it shows up here.")}</Text></CCard> : null}
      {(items ?? []).map(i => (
        <CCard key={i.formId}>
          <Text style={ct.h3}>{i.title}</Text>
          <Text style={ct.small}>{i.kind === 'group' ? 'Hush group' : 'Glow Town'} · expires {date(new Date(i.expiresAt), { day: 'numeric', month: 'short', year: 'numeric' })}</Text>
          <Text style={ct.small}>{$t("app.chat.screens.GroupInvites.members_won_t_see_your_phone_number", "Members won't see your phone number.")}</Text>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginTop: 8 }}>
            <Fx on={moGroup} kind="pop"><CBtn small title={$t("app.chat.screens.GroupInvites.join", "Join")} disabled={busy === i.formId} onPress={() => answer(i, 'accept')} /></Fx>
            <CBtn small kind="ghost" title={$t("app.chat.screens.GroupInvites.decline", "Decline")} disabled={busy === i.formId} onPress={() => answer(i, 'decline')} />
          </View>
        </CCard>))}
      {toast}
    </CScreen>
  );
}
