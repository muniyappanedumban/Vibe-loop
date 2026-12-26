// The page of my own avatar (backend/app/eye_page.py ?do=face) in a locked web view on phones, or a frame in the web app. It looks at photos the person picked and draws the 3D head. A photo goes from the app into this
// page on the same phone and nowhere else; the page has no camera, keeps nothing, and lets go of all it saw when it closes.
import React, { forwardRef, useEffect, useImperativeHandle, useRef } from 'react';
import { Platform, View } from 'react-native';
import { useSession } from '../lib/api';
import { staysInEye } from './eyeRules';
import { faceAddress, readFace, type FaceSays, type FaceTell } from './faceRules';
export type FaceBoxRef = { tell: (m: FaceTell) => void };
const code = (m: FaceTell) => `window.eye&&window.eye(${JSON.stringify(m).replace(/</g, '\\u003c').replace(/\u2028/g, '\\u2028').replace(/\u2029/g, '\\u2029')});true;`;
export const FaceBox = forwardRef<FaceBoxRef, { onSay: (m: FaceSays) => void; style?: any; label: string }>(function FaceBox({ onSay, style, label }, ref) {
  const server = useSession(s => s.apiUrl), src = faceAddress(server), view = useRef<any>(null), hear = useRef(onSay); hear.current = onSay;
  useImperativeHandle(ref, () => ({ tell: m => { if (Platform.OS === 'web') { try { view.current?.contentWindow?.postMessage(m, new URL(server).origin); } catch { /* not there yet */ } } else view.current?.injectJavaScript(code(m)); } }), [server]);
  const got = (raw: unknown) => { const m = readFace(raw); if (m) hear.current(m); }, no = () => hear.current({ t: 'no', why: 'files' });
  useEffect(() => { if (Platform.OS !== 'web') return; const on = (e: any) => { if (view.current && e.source === view.current.contentWindow) got(e.data?.eye); }; const w: any = globalThis; w.addEventListener('message', on); return () => w.removeEventListener('message', on); }, []);
  if (Platform.OS === 'web') return <View style={style}>{React.createElement('iframe', { ref: view, src, title: label, style: { border: 0, width: '100%', height: '100%', background: 'transparent' } })}</View>;
  const { WebView } = require('react-native-webview');
  return <View style={style} accessible accessibilityLabel={label}><WebView ref={view} source={{ uri: src }} originWhitelist={[new URL(server).origin]} onShouldStartLoadWithRequest={(r: { url: string }) => staysInEye(server, r.url)}
    javaScriptEnabled domStorageEnabled mediaCapturePermissionGrantType="deny" thirdPartyCookiesEnabled={false} sharedCookiesEnabled={false} setSupportMultipleWindows={false}
    allowFileAccess={false} allowFileAccessFromFileURLs={false} allowUniversalAccessFromFileURLs={false} mixedContentMode="never" geolocationEnabled={false} allowsLinkPreview={false} scrollEnabled={false} overScrollMode="never"
    onMessage={(e: any) => got(e.nativeEvent.data)} onError={no} onHttpError={no} onRenderProcessGone={no} onContentProcessDidTerminate={no} style={{ flex: 1, backgroundColor: 'transparent' }} /></View>;
});
