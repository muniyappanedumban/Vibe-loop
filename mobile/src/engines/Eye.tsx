// The eye: shows our own camera page (backend/app/eye_page.py) in a locked web view on phones, or a frame in the web app, and hands on what it sees. The picture never leaves the phone: the page may only read
// files from our server. The app asks for the camera first, and the page gets it for our own address only. Away from the app it lets go of the camera.
import React, { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react';
import { AppState, Platform, View } from 'react-native';
import { call, useSession } from '../lib/api';
import { t as $t } from '../lib/config';
import { offInSettings } from '../lib/permission';
import { eyeAddress, readSeen, staysInEye, tellCode, type Seen, type Tell, type Why } from './eyeRules';

const K = 'app.engines.Eye.';
/** Why the camera does not look, in the words of all parts that use it. */
export const whyWord = (w: Why): string => ({ old: $t(K + 'old', 'This phone’s system is too old for this.'), camera: $t(K + 'no_camera', 'This needs the camera. You can allow it in your phone’s settings.'), busy: $t(K + 'busy', 'Another app or a call is using the camera.'), nocamera: $t(K + 'none', 'No camera was found.'),
  offline: $t(K + 'offline', 'You are offline. The first time needs the internet.'), wait: $t(K + 'soon', 'Not ready yet. Please try again in a minute.') } as Partial<Record<Why, string>>)[w] ?? $t(K + 'broke', 'It did not start. Please try again.');
/** How much a part loads the first time (MB); 0: our staff have not fetched its files yet; -1: no answer. */
export const filesFor = (pack: string): Promise<number> => call<Record<string, { here: boolean; bytes: number }>>('GET', '/engine-packs').then(p => (p.eye?.here && p[pack]?.here ? (p.eye.bytes + p[pack]!.bytes) / 1_000_000 : 0)).catch(() => -1);
export type EyeRef = { tell: (m: Tell) => void };
type Props = { look: 'hand' | 'pose' | 'name'; back?: boolean; kind?: string; onSeen: (m: Seen) => void; style?: any; label: string };
/** Asks for the camera; the web page asks by itself. */
async function mayLook(): Promise<boolean> {
  if (Platform.OS === 'web') return true;
  try { const { Camera } = require('expo-camera'); const r = await Camera.requestCameraPermissionsAsync(); if (!r.granted && r.canAskAgain === false) await offInSettings('camera'); return !!r.granted; } catch { return false; }
}

export const Eye = forwardRef<EyeRef, Props>(function Eye({ look, back, kind, onSeen, style, label }, ref) {
  const server = useSession(s => s.apiUrl), src = eyeAddress(server, look, { back, kind }), view = useRef<any>(null), hear = useRef(onSeen), [may, setMay] = useState(false); hear.current = onSeen;
  const tell = (m: Tell) => { if (Platform.OS === 'web') { try { view.current?.contentWindow?.postMessage(m, new URL(server).origin); } catch { /* not there yet */ } } else view.current?.injectJavaScript(tellCode(m)); };
  useImperativeHandle(ref, () => ({ tell }), [server]);
  const got = (raw: unknown) => { const m = readSeen(raw); if (m) hear.current(m); }, no = () => hear.current({ t: 'no', why: 'files' });
  useEffect(() => { let live = true; void mayLook().then(ok => { if (!live) return; if (ok) setMay(true); else hear.current({ t: 'no', why: 'camera' }); }); return () => { live = false; }; }, []);
  useEffect(() => { const s = AppState.addEventListener('change', x => { if (x === 'background') tell({ t: 'stop' }); else if (x === 'active') tell({ t: 'go' }); }); return () => s.remove(); }, [server]);
  useEffect(() => { if (Platform.OS !== 'web') return; const on = (e: any) => { if (view.current && e.source === view.current.contentWindow) got(e.data?.eye); }; const w: any = globalThis; w.addEventListener('message', on); return () => w.removeEventListener('message', on); }, []);
  if (!may) return <View style={[{ backgroundColor: '#000' }, style]} />;
  if (Platform.OS === 'web') return <View style={style}>{React.createElement('iframe', { ref: view, src, allow: 'camera', title: label, style: { border: 0, width: '100%', height: '100%', background: '#000' } })}</View>;
  const { WebView } = require('react-native-webview');
  return <View style={style} accessible accessibilityLabel={label}><WebView ref={view} source={{ uri: src }} originWhitelist={[new URL(server).origin]} onShouldStartLoadWithRequest={(r: { url: string }) => staysInEye(server, r.url)}
    javaScriptEnabled domStorageEnabled mediaPlaybackRequiresUserAction={false} allowsInlineMediaPlayback mediaCapturePermissionGrantType="grantIfSameHostElseDeny" thirdPartyCookiesEnabled={false} sharedCookiesEnabled={false} setSupportMultipleWindows={false}
    allowFileAccess={false} allowFileAccessFromFileURLs={false} allowUniversalAccessFromFileURLs={false} mixedContentMode="never" geolocationEnabled={false} allowsLinkPreview={false} scrollEnabled={false} overScrollMode="never"
    onMessage={(e: any) => got(e.nativeEvent.data)} onError={no} onHttpError={no} onRenderProcessGone={no} onContentProcessDidTerminate={no} style={{ flex: 1, backgroundColor: '#000' }} /></View>;
});
