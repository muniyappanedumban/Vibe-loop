// My 3D person (owner 27 Dec 2026, OFF): our 36 invented moving 3D people on one page from our server, in the same locked web view as the live engines.
// A person picks one, a move, a mood, types words the mouth follows, colours the clothes or dresses them for a festival; nothing of the person leaves the phone.
import React, { useEffect, useState } from 'react';
import { Platform, Text, View } from 'react-native';
import { useSession } from '../../lib/api';
import { t as $t, useConfig } from '../../lib/config';
import { loadHidden, setHidden, useMineHidden } from '../../lib/mineHide';
import { me3dAddress } from '../../lib/me3d';
import { usePageWindow } from '../../lib/pageWidth';
import { Btn, ToggleRow } from '../UI';
import { C, S, T } from '../../theme/tokens';
const K = 'app.components.engines.Me3d.';
export function Me3d() {
  const server = useSession(s => s.apiUrl), win = usePageWindow(), [turn, setTurn] = useState(0), [err, setErr] = useState('');
  const mayHide = useConfig(c => (c.cfg.defaults as any)?.social?.me3dMine !== false), hidden = useMineHidden('me3d'); useEffect(() => { loadHidden(); }, []);      // admin: people may take the row out of their own list
  const src = me3dAddress(server), w = Math.min(win.width - S.lg * 2, 520), h = Math.round(Math.max(w * 1.25, Math.min(win.height * 0.7, w * 1.6)));
  const gone = () => setErr($t(K + 'no_net', 'The page did not open. Check your connection.'));
  const view = Platform.OS === 'web' ? React.createElement('iframe', { key: turn, src, title: $t(K + 'picture', 'Your 3D person. Drag to turn.'), referrerPolicy: 'origin', style: { width: w, height: h, border: 0, borderRadius: 18 } })
    : (() => { const { WebView } = require('react-native-webview'); return <WebView key={turn} source={{ uri: src }} originWhitelist={[new URL(server).origin]} onError={gone} onHttpError={gone}
      onContentProcessDidTerminate={() => setTurn(n => n + 1)} onRenderProcessGone={() => setTurn(n => n + 1)} incognito domStorageEnabled={false} thirdPartyCookiesEnabled={false} sharedCookiesEnabled={false} allowFileAccess={false} allowFileAccessFromFileURLs={false} allowUniversalAccessFromFileURLs={false} setSupportMultipleWindows={false}
      geolocationEnabled={false} mixedContentMode="never" mediaCapturePermissionGrantType="deny" javaScriptEnabled scrollEnabled bounces={false} overScrollMode="never" onShouldStartLoadWithRequest={(r: { url: string }) => r.url === src} style={{ width: w, height: h, backgroundColor: 'transparent' }} />; })();
  return <View style={{ alignItems: 'center', gap: S.sm }}>
    <Text style={[T.small, { color: C.inkSoft, alignSelf: 'flex-start' }]}>{$t(K + 'why', 'Pick a person, a move and a mood. Type words and the mouth follows. Nothing of you leaves the phone.')}</Text>
    {err ? <View style={{ gap: S.sm, alignItems: 'center', paddingVertical: S.lg }}><Text style={T.body}>{err}</Text><Btn kind="ghost" title={$t(K + 'again', 'Try again')} onPress={() => { setErr(''); setTurn(n => n + 1); }} /></View> : view}
    {mayHide ? <ToggleRow label={$t(K + 'hide', 'Take this out of my list')} value={hidden} onChange={v => { void setHidden('me3d', v); }} /> : null}
  </View>;
}
