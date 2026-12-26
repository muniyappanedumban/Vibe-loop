// One locked web view for our own pages with vision files (backend/app/eye_page.py): the camera page (Eye) and the page of my own avatar (FaceBox). On phones a web view that opens only that page and reads no file of the phone;
// in the web app a frame. Only `camera` gives it the camera, for our own address alone.
import React, { forwardRef, useEffect, useImperativeHandle, useRef } from 'react';
import { Platform, View } from 'react-native';
import { staysInEye, tellCode } from './eyeRules';
export type LockedRef = { tell: (m: object) => void };
type Props = { server: string; src: string; camera?: boolean; dark?: boolean; label: string; style?: any; /** what the page said, unchecked */ onText: (raw: unknown) => void; /** it did not open, or the phone ended it */ onGone: () => void };
export const LockedPage = forwardRef<LockedRef, Props>(function LockedPage({ server, src, camera, dark, label, style, onText, onGone }, ref) {
  const view = useRef<any>(null), hear = useRef(onText), gone = useRef(onGone), no = () => gone.current(), back = dark ? '#000' : 'transparent'; hear.current = onText; gone.current = onGone;
  useImperativeHandle(ref, () => ({ tell: m => { if (Platform.OS === 'web') { try { view.current?.contentWindow?.postMessage(m, new URL(server).origin); } catch { /* not there yet */ } } else view.current?.injectJavaScript(tellCode(m)); } }), [server]);
  useEffect(() => { if (Platform.OS !== 'web') return; const on = (e: any) => { if (view.current && e.source === view.current.contentWindow) hear.current(e.data?.eye); }; const w: any = globalThis; w.addEventListener('message', on); return () => w.removeEventListener('message', on); }, []);
  if (Platform.OS === 'web') return <View style={style}>{React.createElement('iframe', { ref: view, src, ...(camera ? { allow: 'camera' } : {}), title: label, style: { border: 0, width: '100%', height: '100%', background: back } })}</View>;
  const { WebView } = require('react-native-webview');
  return <View style={style} accessible={!!label} accessibilityLabel={label || undefined}><WebView ref={view} source={{ uri: src }} originWhitelist={[new URL(server).origin]} onShouldStartLoadWithRequest={(r: { url: string }) => staysInEye(server, r.url)}
    {...(camera ? { mediaPlaybackRequiresUserAction: false, allowsInlineMediaPlayback: true } : {})} mediaCapturePermissionGrantType={camera ? 'grantIfSameHostElseDeny' : 'deny'}
    javaScriptEnabled domStorageEnabled thirdPartyCookiesEnabled={false} sharedCookiesEnabled={false} setSupportMultipleWindows={false}
    allowFileAccess={false} allowFileAccessFromFileURLs={false} allowUniversalAccessFromFileURLs={false} mixedContentMode="never" geolocationEnabled={false} allowsLinkPreview={false} scrollEnabled={false} overScrollMode="never"
    onMessage={(e: any) => hear.current(e.nativeEvent.data)} onError={no} onHttpError={no} onRenderProcessGone={no} onContentProcessDidTerminate={no} style={{ flex: 1, backgroundColor: back }} /></View>;
});
