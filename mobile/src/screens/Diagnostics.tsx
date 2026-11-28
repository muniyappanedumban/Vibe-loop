// CAT10K M092 Recovery (vibeloop4): crash-report consent (A01), last successful sync (A09) and a troubleshooting bundle (A10)
// the person can copy into a support ticket — app version, platform, server, last sync, push test result. No personal data.
import React, { useState } from 'react';
import { Text, Platform, Share } from 'react-native';
import { T } from '../theme/tokens';
import { Screen, Header, Card, Toggle, Btn, useToast } from '../components/UI';
import { call, useSession, APP_VERSION } from '../lib/api';
import { crashReportsOn, setCrashReports } from '../lib/crash';
import { useCatalogOn, itemId } from '../lib/catalog10k';

const ago = (t: number | null) => (!t ? 'never' : new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }));

export function Diagnostics() {
  const { toast, show } = useToast(); const [crash, setCrash] = useState(crashReportsOn());
  const lastSync = useSession(s => s.lastSync); const apiUrl = useSession(s => s.apiUrl); const [push, setPush] = useState<string | null>(null);
  const showCrash = useCatalogOn(itemId(92, 1, 2), 'glow'); const showSync = useCatalogOn(itemId(92, 9, 1), 'glow'); const showBundle = useCatalogOn(itemId(92, 10, 1), 'glow');
  const testPush = () => call<any>('POST', '/me/push-test', {}).then(r => setPush(r?.ok === false ? `failed: ${r.message ?? ''}` : 'sent')).catch(e => setPush(`failed: ${e.message}`));
  const bundle = () => [`VibeLoop ${APP_VERSION}`, `Platform: ${Platform.OS} ${Platform.Version ?? ''}`, `Server: ${apiUrl}`, `Last sync: ${ago(lastSync)}`,
    `Crash reports: ${crash ? 'on' : 'off'}`, `Push test: ${push ?? 'not run'}`, `Time: ${new Date().toISOString()}`].join('\n');
  return <Screen>
    <Header title="Recovery & diagnostics" sub="Help us fix problems — on your terms" />
    {showCrash ? <Card style={{ marginBottom: 10 }}><Text style={T.h3}>Crash reports</Text>
      <Text style={T.small}>When the app crashes it sends the error and app version (no messages, no photos). Turn off any time.</Text>
      <Toggle label="Send crash reports" value={crash} onChange={v => { setCrash(v); setCrashReports(v); show(v ? 'Crash reports on' : 'Crash reports off'); }} /></Card> : null}
    {showSync ? <Card style={{ marginBottom: 10 }}><Text style={T.h3}>Last successful sync</Text><Text style={T.body}>{ago(lastSync)}</Text></Card> : null}
    {showBundle ? <Card><Text style={T.h3}>Troubleshooting details</Text>
      <Text style={[T.small, { marginVertical: 6 }]}>{bundle()}</Text>
      <Btn small kind="ghost" title="Send a test notification" onPress={testPush} style={{ marginBottom: 6 }} />
      <Btn small title="Share with support" onPress={() => Share.share({ message: bundle() }).catch(() => {})} /></Card> : null}
    {toast}
  </Screen>;
}
