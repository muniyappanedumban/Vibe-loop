// Group invitations from lead forms (owner spec §11): you joined nothing yet — accept or decline each one. Server: /me/group-invites.
import React, { useCallback, useEffect, useState } from 'react';
import { Text, View, ActivityIndicator } from 'react-native';
import { CScreen, CHeader, CCard, CBtn, useCToast, ct } from '../ui';
import { call } from '../../lib/api';
import { useRefreshable } from '../../lib/refreshScope';

type Inv = { formId: string; kind: 'group' | 'town'; title: string; expiresAt: number };

export function GroupInvites() {
  const [items, setItems] = useState<Inv[] | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState<string | null>(null);
  const { toast, show } = useCToast();
  const fetchData = () => call<Inv[]>('GET', '/me/group-invites').then(setItems);
  useRefreshable(() => fetchData().then(() => setErr(null)), items != null);
  const load = useCallback(() => { setErr(null); fetchData().catch(e => setErr(e?.message ?? "Couldn't load invitations")); }, []);
  useEffect(load, [load]);
  const answer = async (i: Inv, action: 'accept' | 'decline') => {
    setBusy(i.formId);
    try { await call('POST', `/me/group-invites/${i.formId}/${action}`); show(action === 'accept' ? `You joined ${i.title}` : 'Invitation declined'); load(); }
    catch (e: any) { show(e?.message ?? 'Something went wrong', true); } finally { setBusy(null); }
  };
  return (
    <CScreen>
      <CHeader title="Invitations" sub="Groups you were invited to after answering a form. Nothing changes until you choose." />
      {err ? <CCard><Text style={ct.small}>{err}</Text><CBtn small title="Retry" onPress={load} /></CCard> : null}
      {!items && !err ? <ActivityIndicator style={{ marginTop: 24 }} accessibilityLabel="Loading invitations" /> : null}
      {items && !items.length ? <CCard><Text style={ct.h3}>No invitations</Text><Text style={ct.small}>When a business invites you to its group or Town, it shows up here.</Text></CCard> : null}
      {(items ?? []).map(i => (
        <CCard key={i.formId}>
          <Text style={ct.h3}>{i.title}</Text>
          <Text style={ct.small}>{i.kind === 'group' ? 'Hush group' : 'Glow Town'} · expires {new Date(i.expiresAt).toLocaleDateString('en-IN')}</Text>
          <Text style={ct.small}>Members won't see your phone number.</Text>
          <View style={{ flexDirection: 'row', gap: 8, marginTop: 8 }}>
            <CBtn small title="Join" disabled={busy === i.formId} onPress={() => answer(i, 'accept')} />
            <CBtn small kind="ghost" title="Decline" disabled={busy === i.formId} onPress={() => answer(i, 'decline')} />
          </View>
        </CCard>))}
      {toast}
    </CScreen>
  );
}
