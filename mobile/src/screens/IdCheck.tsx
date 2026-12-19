// R193 (owner approved 12 Dec): a new account made while the switch signupId is on opens after ONE ID proof is accepted.
// The server answers 403 code id_pending everywhere else; lib/api sends the person here. The upload itself is the existing
// trust vault screen (MyTrustDoc): encrypted, Aadhaar masked only. This screen shows where they are and what the checker found.
import { vsp } from '../theme/tokens';
import React, { useCallback, useState } from 'react';
import { View, Text } from 'react-native';
import { useFocusEffect } from '@react-navigation/native';
import { C, S, T } from '../theme/tokens';
import { Screen, Header, Card, Btn, LoadState } from '../components/UI';
import { Icon } from '../components/Icon';
import { call, useGate, useSession } from '../lib/api';
import { signOut } from '../lib/sync';
import { t as $t } from '../lib/config';

type St = { on: boolean; state: 'open' | 'pending' | 'in_review' | 'refused'; kinds: string[]; checks?: { check: string; ok: boolean }[]; reason?: string };
const KIND: Record<string, string> = { aadhaar: 'Aadhaar (masked)', pan: 'PAN card', voter_id: 'Voter ID', driving_licence: 'Driving licence', passport: 'Passport' };
const CHECK: Record<string, string> = { photo: 'Photo added', aadhaar_masked: 'Aadhaar number is masked', name_matches: 'Name matches your profile',
  dob_matches: 'Date of birth matches', old_enough: 'Old enough for LoopVib' };

export function IdCheck({ navigation }: any) {
  const [s, setS] = useState<St | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = useCallback(() => { setErr(null); call<St>('GET', '/me/signup-id').then(r => {
    setS(r); if (r.state === 'open') { useGate.setState({ kind: null, message: '' }); navigation.reset({ index: 0, routes: [{ name: 'Main' }] }); }
  }).catch(e => setErr(e.message)); }, [navigation]);
  useFocusEffect(load);
  const title = $t('app.screens.IdCheck.title', 'Confirm who you are');
  if (!s) return <Screen><Header title={title} back={false} /><LoadState loading={!err} err={err} onRetry={load} /></Screen>;
  const busy = s.state === 'in_review';
  return <Screen>
    <Header back={false} title={title} sub={$t('app.screens.IdCheck.sub', 'Your account opens after one ID proof is approved')} />
    <Card style={{ marginBottom: S.md }}>
      <Text style={T.h3}>{busy ? $t('app.screens.IdCheck.review', 'We are checking your ID') : s.state === 'refused' ? $t('app.screens.IdCheck.refused', 'Please add your ID again') : $t('app.screens.IdCheck.add', 'Add one of these')}</Text>
      {busy ? <Text style={[T.body, { marginTop: 6 }]}>{$t('app.screens.IdCheck.review_sub', 'A LoopVib team member confirms it, usually within 24 hours.')}</Text>
        : <View style={{ marginTop: 8, gap: 4 }}>{s.reason ? <Text accessibilityRole="alert" style={[T.body, { color: C.danger, marginBottom: 6 }]}>{s.reason}</Text> : null}{s.kinds.map(k => <Text key={k} style={T.body}>· {KIND[k] ?? k}</Text>)}</View>}
    </Card>
    {s.checks?.length ? <Card style={{ marginBottom: S.md }}>{s.checks.map(c => <View key={c.check} style={{ flexDirection: 'row', alignItems: 'center', gap: 10, paddingVertical: vsp(8), borderBottomWidth: 1, borderColor: C.line }}>
      <Icon name={c.ok ? 'check' : 'close'} size={18} color={c.ok ? C.violet : C.danger} /><Text style={[T.body, { flex: 1 }]}>{CHECK[c.check] ?? c.check}</Text></View>)}</Card> : null}
    {busy ? <Btn kind="ghost" title={$t('app.screens.IdCheck.refresh', 'Check again')} onPress={load} />
      : <Btn title={$t('app.screens.IdCheck.upload', 'Add my ID proof')} onPress={() => navigation.navigate('MyTrustDoc', { kinds: s.kinds })} />}
    <Text style={[T.small, { marginTop: S.md }]}>{$t('app.screens.IdCheck.privacy', 'Stored encrypted. Never shown on your profile. For Aadhaar, use the masked one with only the last 4 digits.')}</Text>
    <Btn kind="ghost" title={$t('app.screens.IdCheck.sign_out', 'Sign out')} onPress={async () => { await signOut(); navigation.reset({ index: 0, routes: [{ name: useSession.getState().activeId ? 'Main' : 'SignIn' }] }); }} style={{ marginTop: S.sm }} />
  </Screen>;
}
