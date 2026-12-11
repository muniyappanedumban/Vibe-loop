// Owner 12 Dec (e): a computer's web app showed a sign-in QR and you scanned it here. Shows which device and city
// (when known) is asking before you approve; Deny is always there. Server: device_qr_pair.py (features.qrPair, OFF).
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { call } from '../lib/api';
import { Btn, Card, Header, Screen, useToast } from '../components/UI';
import { S, T } from '../theme/tokens';

type Ask = { device: string; city: string | null; ip: string; at: number; expiresAt: number };

export function QrPairApprove({ navigation, route }: any) {
  const id = String(route?.params?.id ?? ''); const n = String(route?.params?.n ?? '');
  const { show, toast } = useToast(); const [ask, setAsk] = useState<Ask | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { call<Ask>('GET', `/me/qr-pair/${encodeURIComponent(id)}?n=${encodeURIComponent(n)}`).then(setAsk).catch(e => setErr(e.message)); }, [id, n]);
  const decide = async (approve: boolean) => {
    setBusy(true);
    try { await call('POST', `/me/qr-pair/${encodeURIComponent(id)}`, { n, approve }); show(approve ? $t('app.screens.QrPairApprove.done', 'Approved. The computer is signing in.') : $t('app.screens.QrPairApprove.denied', 'Denied')); setTimeout(() => navigation.goBack(), 900); }
    catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t('app.screens.QrPairApprove.title', 'Sign in a computer?')} sub={$t('app.screens.QrPairApprove.sub', 'Approve only if you are at that computer right now')} />
      {err ? <Card><Text style={T.body}>{err}</Text></Card> : !ask ? <Text style={T.small}>{$t('app.screens.QrPairApprove.checking', 'Checking the code…')}</Text> : (
        <Card>
          <Text style={T.h3}>{ask.device}</Text>
          <Text style={[T.small, { marginTop: 4 }]}>{[ask.city, ask.ip].filter(Boolean).join(' · ')}</Text>
          <Text style={[T.small, { marginTop: 4 }]}>{$t('app.screens.QrPairApprove.warn', 'It will be signed in to your account as you. If you did not just show this code yourself, tap Deny.')}</Text>
          <View style={{ flexDirection: 'row', gap: S.sm, marginTop: S.md }}>
            <Btn kind="ghost" title={$t('app.screens.QrPairApprove.deny', 'Deny')} disabled={busy} onPress={() => decide(false)} />
            <Btn title={$t('app.screens.QrPairApprove.approve', 'Approve')} icon="lock" disabled={busy} onPress={() => decide(true)} />
          </View>
        </Card>)}
    </Screen>{toast}</View>
  );
}
