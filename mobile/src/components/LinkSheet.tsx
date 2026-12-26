// In-app link sheet (owner 21 Dec, next phase; features.inAppBrowser, OFF). A bottom sheet over the post or chat: half
// height, drag-free "Full" button, back/forward, share, open in browser. Same locked web window as RAJI sites: no
// cookies shared, no files, no location, https only. "About this page" shows the page's own description (linkPreviews).
import React, { useEffect, useRef, useState } from 'react';
import { linkInk } from '../lib/linkInk';
import { View, Text, Pressable, Share, Linking, useWindowDimensions } from 'react-native';
import { MoModal } from '../lib/motion';
import { C, T } from '../theme/tokens';
import { Icon } from './Icon';
import { t as $t, useSwitch } from '../lib/config';
import { call } from '../lib/api';
import { setLinkSheet, staysInside } from '../lib/linkSheet';

const K = 'app.components.LinkSheet.';
const host = (u: string) => { try { return new URL(u).hostname.replace(/^www\./, ''); } catch { return u; } };

function Tool({ icon, label, on, off }: { icon: string; label: string; on: () => void; off?: boolean }) {
  return <Pressable onPress={on} disabled={off} accessibilityRole="button" accessibilityLabel={label} hitSlop={6}
    style={{ minWidth: 44, minHeight: 44, alignItems: 'center', justifyContent: 'center', opacity: off ? 0.35 : 1 }}><Icon name={icon as any} size={20} color={C.ink} /></Pressable>;
}

export function LinkSheetHost() {
  const on = useSwitch('inAppBrowser'); const about = useSwitch('linkPreviews'); const { height } = useWindowDimensions();
  const [url, setUrl] = useState<string | null>(null); const [full, setFull] = useState(false); const [nav, setNav] = useState({ back: false, fwd: false, at: '' });
  const [info, setInfo] = useState<string | null>(null); const web = useRef<any>(null);
  useEffect(() => { setLinkSheet(on ? (u: string) => { setUrl(u); setFull(false); setInfo(null); setNav({ back: false, fwd: false, at: u }); } : null); return () => setLinkSheet(null); }, [on]);
  if (!url) return null;
  const { WebView } = require('react-native-webview');
  const close = () => setUrl(null); const at = nav.at || url;
  const describe = () => call<{ title?: string | null; description?: string | null }>('GET', `/link-preview?url=${encodeURIComponent(at)}`)
    .then(p => setInfo([p.title, p.description].filter(Boolean).join('\n') || $t(K + 'none', 'This page says nothing about itself.'))).catch(e => setInfo(String(e?.message ?? '')));
  return <MoModal visible transparent animationType="slide" onRequestClose={close}>
    <Pressable style={{ flex: 1 }} onPress={close} accessibilityLabel={$t(K + 'close', 'Close')} />
    <View style={{ height: full ? height * 0.94 : height * 0.6, backgroundColor: C.bg, borderTopLeftRadius: 18, borderTopRightRadius: 18, overflow: 'hidden' }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', paddingHorizontal: 6, borderBottomWidth: 1, borderColor: C.line }}>
        <Tool icon="close" label={$t(K + 'close', 'Close')} on={close} />
        <Text style={[T.small, { flex: 1, color: C.ink, fontWeight: '700' }]} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{host(at)}</Text>
        <Tool icon="undo" label={$t(K + 'back', 'Back')} on={() => web.current?.goBack()} off={!nav.back} />
        <Tool icon="redo" label={$t(K + 'forward', 'Forward')} on={() => web.current?.goForward()} off={!nav.fwd} />
        <Tool icon="send" label={$t(K + 'share', 'Share')} on={() => { Share.share({ message: at }).catch(() => {}); }} />
        <Tool icon="globe" label={$t(K + 'outside', 'Open in browser')} on={() => { Linking.openURL(at).catch(() => {}); }} />
        <Tool icon={full ? 'download' : 'layers'} label={full ? $t(K + 'half', 'Half') : $t(K + 'full', 'Full')} on={() => setFull(!full)} />
      </View>
      {about ? <Pressable onPress={describe} accessibilityRole="button" style={{ paddingHorizontal: 14, paddingVertical: 8 }}>
        <Text style={[T.small, { color: linkInk(), fontWeight: '700' }]}>{$t(K + 'about', 'RAJI: about this page')}</Text>
        {info ? <Text style={[T.small, { color: C.ink, marginTop: 4 }]} numberOfLines={4} accessibilityLiveRegion="polite">{info}</Text> : null}
      </Pressable> : null}
      <WebView ref={web} source={{ uri: url }} originWhitelist={['https://*']} incognito thirdPartyCookiesEnabled={false} sharedCookiesEnabled={false}
        allowFileAccess={false} allowFileAccessFromFileURLs={false} allowUniversalAccessFromFileURLs={false} setSupportMultipleWindows={false}
        mixedContentMode="never" geolocationEnabled={false} javaScriptEnabled style={{ flex: 1 }}
        onShouldStartLoadWithRequest={(r: { url: string }) => { if (staysInside(r.url)) return true; Linking.openURL(r.url).catch(() => {}); return false; }}
        onNavigationStateChange={(s: { canGoBack: boolean; canGoForward: boolean; url: string }) => setNav({ back: s.canGoBack, fwd: s.canGoForward, at: s.url })} />
    </View>
  </MoModal>;
}
