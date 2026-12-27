// Owner 12 Dec (e): a computer's web app showed a sign-in QR and you scanned it here. Shows which device and city
// (when known) is asking before you approve; Deny is always there. Server: device_qr_pair.py (features.qrPair, OFF).
import React, { useEffect, useState } from 'react';
import { Text, View } from 'react-native';
import { t as $t } from '../lib/config';
import { call } from '../lib/api';
import { Btn, Card, Header, LoadError, Screen, useToast } from '../components/UI';
import { S, T } from '../theme/tokens';

type Ask = { device: string; city: string | null; ip: string; at: number; expiresAt: number };

export function QrPairApprove({ navigation, route }: any) {
  const id = String(route?.params?.id ?? ''); const n = String(route?.params?.n ?? '');
  const { show, toast } = useToast(); const [ask, setAsk] = useState<Ask | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [code, setCode] = useState<string | null>(null);
  const look = () => { setErr(null); call<Ask>('POST', `/me/qr-pair/${encodeURIComponent(id)}/look`, { n }).then(setAsk).catch(e => setErr(e.message)); };
  useEffect(look, [id, n]);
  const decide = async (approve: boolean) => {
    setBusy(true);
    try { const r = await call<{ code?: string }>('POST', `/me/qr-pair/${encodeURIComponent(id)}`, { n, approve }); if (approve && r?.code) { setCode(r.code); return; } show(approve ? $t('app.screens.QrPairApprove.done', 'Approved. The computer is signing in.') : $t('app.screens.QrPairApprove.denied', 'Denied')); setTimeout(() => navigation.goBack(), 900); }
    catch (e: any) { show(e.message, 'err'); } finally { setBusy(false); }
  };
  return (
    <View style={{ flex: 1 }}><Screen>
      <Header title={$t('app.screens.QrPairApprove.title', 'Sign in a computer?')} sub={$t('app.screens.QrPairApprove.sub', 'Approve only if you are at that computer right now')} />
      {code ? (
        <Card style={{ alignItems: 'center' }}>
          <Text style={T.small}>{$t('app.screens.QrPairApprove.type_code', 'Type this code on the computer')}</Text>
          <Text accessibilityLabel={code.split('').join(' ')} style={[T.h1, { letterSpacing: 8, marginVertical: S.md }]}>{code.slice(0, 3) + ' ' + code.slice(3)}</Text>
          <Text style={[T.small, { textAlign: 'center' }]}>{$t('app.screens.QrPairApprove.code_note', 'It works once, for 2 minutes. Only type it on loopvib.in. Nobody from LoopVib will ask you for it.')}</Text>
          <Btn kind="ghost" style={{ marginTop: S.md }} title={$t('app.screens.QrPairApprove.close', 'Close')} onPress={() => navigation.goBack()} />
        </Card>) : err ? <LoadError msg={err} onRetry={look} /> : !ask ? <Text style={T.small}>{$t('app.screens.QrPairApprove.checking', 'Checking the code…')}</Text> : (
        <Card>
          <Text style={T.h3}>{ask.device}</Text>
          <Text style={[T.small, { marginTop: 4 }]}>{[ask.city, ask.ip].filter(Boolean).join(' · ')}</Text>
          <Text style={[T.small, { marginTop: 4 }]}>{$t('app.screens.QrPairApprove.warn', 'It will be signed in to your account as you. If you did not just show this code yourself, tap Deny.')}</Text>
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: S.sm, marginTop: S.md }}>
            <Btn kind="ghost" title={$t('app.screens.QrPairApprove.deny', 'Deny')} disabled={busy} onPress={() => decide(false)} />
            <Btn title={$t('app.screens.QrPairApprove.approve', 'Approve')} icon="lock" disabled={busy} onPress={() => decide(true)} />
          </View>
        </Card>)}
    </Screen>{toast}</View>
  );
}
