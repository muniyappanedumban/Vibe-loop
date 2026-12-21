// LoopVib web: three browser-only helpers (vl9, 21 Dec; owner "OK all" on the web-app ideas). Each has its own switch, OFF:
//   webShortcuts       press ? for a list of keys; g then h, c, s or n opens Home, Chats, Search or Notifications
//   webDesktopNotices  a desktop notice for a new LoopVib notice while this tab is in the background (the browser asks first)
//   webLargeText       Ctrl/Cmd + Shift + = / - makes the whole web app larger or smaller, kept in this browser
// Already built elsewhere and not repeated here: dark mode follows the system (appearance "system"), signed-in devices (Devices),
// screen sharing in calls (GroupCall), the search screen.
import React, { useEffect, useRef, useState } from 'react';
import { Platform, Pressable, Text, View } from 'react-native';
import { MoModal } from '../lib/motion';
import { useFeature, t as $t } from '../lib/config';
import { useStore } from '../store/useStore';
import { C, S, T } from '../theme/tokens';

const WEB = Platform.OS === 'web';
const keys = (): [string, string][] => [['?', $t('app.web.keys_help', 'Show these keys')], ['g h', $t('app.web.keys_home', 'Home')], ['g c', $t('app.web.keys_chats', 'Chats')],
  ['g s', $t('app.web.keys_search', 'Search')], ['g n', $t('app.web.keys_notices', 'Notifications')], ['Ctrl + Shift + =', $t('app.web.keys_bigger', 'Larger text')], ['Ctrl + Shift + -', $t('app.web.keys_smaller', 'Smaller text')]];
const GO: Record<string, string> = { h: 'Home', c: 'Chats', s: 'Search', n: 'Notifications' };
const SIZE_KEY = 'lv.web.size';

export const typing = (el: any) => !!el && (el.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(String(el.tagName)));
export const nextSize = (now: number, up: boolean) => Math.round(Math.min(1.5, Math.max(0.85, now + (up ? 0.1 : -0.1))) * 100) / 100;

export function WebExtras() {
  const keysOn = useFeature('webShortcuts'); const noticesOn = useFeature('webDesktopNotices'); const sizeOn = useFeature('webLargeText');
  const [sheet, setSheet] = useState(false); const g = useRef(0);
  useEffect(() => {
    if (!WEB || !(keysOn || sizeOn)) return;
    const d: any = (globalThis as any).document;
    const k = (e: any) => {
      if (sizeOn && (e.ctrlKey || e.metaKey) && e.shiftKey && (e.key === '+' || e.key === '=' || e.key === '-' || e.key === '_')) {
        e.preventDefault(); const n = nextSize(Number(localStorage.getItem(SIZE_KEY) || 1), e.key !== '-' && e.key !== '_'); localStorage.setItem(SIZE_KEY, String(n)); d.body.style.zoom = String(n); return;
      }
      if (!keysOn || typing(e.target) || e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.key === '?') { setSheet(true); return; }
      if (e.key === 'g') { g.current = Date.now(); return; }
      if (Date.now() - g.current < 1200 && GO[e.key]) { g.current = 0; try { require('../../App').navRef?.navigate?.(GO[e.key]); } catch { /* not ready */ } }
    };
    if (sizeOn) d.body.style.zoom = localStorage.getItem(SIZE_KEY) || '';
    d.addEventListener('keydown', k); return () => { d.removeEventListener('keydown', k); if (sizeOn) d.body.style.zoom = ''; };
  }, [keysOn, sizeOn]);

  const seen = useRef<Set<string> | null>(null);
  const notices = useStore(s => s.notices);
  useEffect(() => {
    if (!WEB || !noticesOn) return;
    const N: any = (globalThis as any).Notification; const d: any = (globalThis as any).document;
    if (seen.current === null) { seen.current = new Set(notices.map(n => n.id)); return; }      // only notices that arrive from now on
    const fresh = notices.filter(n => !n.read && !seen.current!.has(n.id)); fresh.forEach(n => seen.current!.add(n.id));
    if (!N || N.permission !== 'granted' || !d.hidden) return;
    for (const n of fresh.slice(0, 3)) { const x = new N(n.title, { body: n.body, icon: '/loopvib-icon.png', tag: n.id }); x.onclick = () => { (globalThis as any).focus?.(); x.close(); }; }
  }, [notices, noticesOn]);
  const N: any = WEB ? (globalThis as any).Notification : null;
  const [ask, setAsk] = useState(() => !!N && N.permission === 'default');

  if (!WEB) return null;
  return <>
    {noticesOn && ask ? <View style={{ position: 'absolute', right: S.md, bottom: S.md, zIndex: 50, backgroundColor: C.surface, borderRadius: 14, padding: S.sm, borderWidth: 1, borderColor: C.line, maxWidth: 320, gap: 6 }}>
      <Text style={T.small}>{$t('app.web.notices_ask', 'Show LoopVib notices on this computer while the tab is in the background?')}</Text>
      <View style={{ flexDirection: 'row', gap: S.sm }}>
        <Pressable accessibilityRole="button" onPress={() => { N.requestPermission().finally(() => setAsk(false)); }}><Text style={[T.small, { color: C.violet, fontWeight: '700' }]}>{$t('app.web.notices_yes', 'Yes, show them')}</Text></Pressable>
        <Pressable accessibilityRole="button" onPress={() => setAsk(false)}><Text style={T.small}>{$t('app.web.notices_no', 'Not now')}</Text></Pressable>
      </View>
    </View> : null}
    <MoModal visible={sheet} transparent onRequestClose={() => setSheet(false)}>
      <Pressable style={{ flex: 1, backgroundColor: '#0008', alignItems: 'center', justifyContent: 'center' }} onPress={() => setSheet(false)} accessibilityLabel={$t('app.web.keys_close', 'Close')}>
        <View style={{ backgroundColor: C.surface, borderRadius: 16, padding: S.md, minWidth: 300, gap: 6 }}>
          <Text style={T.h3}>{$t('app.web.keys_title', 'Keyboard keys')}</Text>
          {keys().map(([k, name]) => <View key={k} style={{ flexDirection: 'row', justifyContent: 'space-between', gap: S.md }}>
            <Text style={T.small}>{name}</Text><Text style={[T.small, { fontWeight: '700' }]}>{k}</Text></View>)}
        </View>
      </Pressable>
    </MoModal>
  </>;
}
