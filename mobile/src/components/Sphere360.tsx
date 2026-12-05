// A real 360° sphere on phones (owner decision 5, features.view360Sphere, needs view360): the bundled Pannellum viewer inside a locked
// WebView. Locked: the page is written here (no outside address), its Content-Security-Policy lets it load only this picture from our own
// server, nothing it shows can navigate anywhere, there is no message bridge, and file access is off. The web build and phones without the
// switch keep Look360's flat strip.
import React from 'react';
import { Platform, View } from 'react-native';
import { PANNELLUM_CSS, PANNELLUM_JS } from '../lib/pannellumAssets';

const esc = (s: string) => s.replace(/[<>&"']/g, c => `&#${c.charCodeAt(0)};`);
export function sphereHtml(uri: string): string {
  const origin = (() => { try { return new URL(uri).origin; } catch { return ''; } })();
  return `<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src ${esc(origin)} data: blob:; connect-src ${esc(origin)}">
<style>${PANNELLUM_CSS} html,body,#p{margin:0;height:100%;background:#000}</style></head><body><div id="p"></div>
<script>${PANNELLUM_JS}</script><script>pannellum.viewer('p',{type:'equirectangular',panorama:${JSON.stringify(uri).replace(/</g, '\\u003c')},autoLoad:true,showZoomCtrl:false,showFullscreenCtrl:false,compass:false,crossOrigin:'anonymous'});</script></body></html>`;
}

export function Sphere360({ uri }: { uri: string }) {
  if (Platform.OS === 'web') return null;
  const { WebView } = require('react-native-webview');
  return <View style={{ flex: 1, backgroundColor: '#000' }}>
    <WebView source={{ html: sphereHtml(uri) }} originWhitelist={['about:*']} javaScriptEnabled domStorageEnabled={false}
      allowFileAccess={false} allowFileAccessFromFileURLs={false} allowUniversalAccessFromFileURLs={false} allowsLinkPreview={false}
      setSupportMultipleWindows={false} onShouldStartLoadWithRequest={(r: { url: string }) => r.url === 'about:blank' || r.url.startsWith('about:')}
      style={{ flex: 1, backgroundColor: '#000' }} />
  </View>;
}
