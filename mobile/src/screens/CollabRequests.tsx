// Collab requests (EM-13-111): someone tagged you as a collaborator on their Drop. Your name shows on it only if you accept.
import { AlsoHere } from '../components/AlsoHere';
import { t as $t } from '../lib/config';
import { usePulled } from '../lib/usePulled';
import React, { useEffect, useState } from 'react';
import { View, Text } from 'react-native';
import { C, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, LoadError, useToast, LoadState } from '../components/UI';
import { SkeletonCard } from '../lib/motion';
import { call, online } from '../lib/api';

export function CollabRequests({ navigation }: any) {
  const { toast, show } = useToast(); const [rows, setRows] = useState<any[] | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = () => { if (!online()) return setErr('Sign in to see collab requests.'); setErr(null); Promise.all([call<any[]>('GET', '/me/collab-requests'), call<any[]>('GET', '/me/bridge-requests').catch(() => [])]).then(([a, b]) => setRows([...a, ...b.map(x => ({ ...x, bridge: true }))])).catch(e => setErr(e.message)); };   // item 30: Creator Bridge asks too
  usePulled(() => load());
  useEffect(load, []);
  const decide = (pid: string, accept: boolean, bridge?: boolean) => call('POST', bridge ? `/bridge-requests/${pid}` : `/collab-requests/${pid}`, { accept }).then(() => { setRows(r => (r ?? []).filter(x => !(x.postId === pid && !!x.bridge === !!bridge))); show(accept ? "You're a collaborator now" : 'Declined — your name is removed'); }).catch(e => show(e.message, 'err'));
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t("app.screens.CollabRequests.collab_requests", "Collab requests")} sub={$t("app.screens.CollabRequests.your_name_shows_on_a_drop_only_if_you_sa", "Your name shows on a Drop only if you say yes")} />
      {err ? <LoadError msg={err} onRetry={load} /> : !rows ? <SkeletonCard media={false} /> : !rows.length ? <LoadState empty={$t("app.screens.CollabRequests.no_requests_right_now", "No requests right now.")} /> :
        rows.map(r => <Card key={(r.bridge ? 'b' : 'c') + r.postId} style={{ marginBottom: 8 }}>
          <Text style={T.h3}>{r.from.name} (@{String(r.from.handle).replace(/^@/, '')})</Text>
          <Text style={[T.small, { marginVertical: 6 }]} numberOfLines={3}>{r.text}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
            <Btn small title={$t("app.screens.CollabRequests.accept", "Accept")} onPress={() => decide(r.postId, true, r.bridge)} />
            <Btn small kind="ghost" title={$t("app.screens.CollabRequests.decline", "Decline")} onPress={() => decide(r.postId, false, r.bridge)} />
            <Btn small kind="ghost" title={$t("app.screens.CollabRequests.view", "View")} onPress={() => navigation.navigate('PostDetail', { id: r.postId })} />
          </View>
        </Card>)}
      <AlsoHere routes={['CreatorTeam', 'ScriptTogether']} navigation={navigation} />
    </Screen>{toast}</View>
  );
}
