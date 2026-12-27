// LoopVib web: three browser-only helpers (vl9, 21 Dec; owner "OK all" on the web-app ideas). Each has its own switch, OFF:
//   webShortcuts       press ? for a list of keys; g then h, c, s or n opens Home, Chats, Search or Notifications
//   webDesktopNotices  a desktop notice for a new LoopVib notice while this tab is in the background (the browser asks first)
//   webLargeText       Ctrl/Cmd + Shift + = / - makes the whole web app larger or smaller, kept in this browser
//   webDragDrop        drop photos or videos on the window: a new post opens with them (the same upload checks as picking); on an open chat, or pasted there: they are sent to that chat after a question
//   webPopOut          a chat opens in its own window (chat menu)
//   webSplitView       on a wide screen the chat list keeps a second pane with the open chat, in a frame
// A chat is never opened from a web address (webTarget keeps that rule): this page writes the chat's id in this browser's own
// storage for a few seconds, and the new window or frame of the same site reads it once and opens that chat.
// Already built elsewhere and not repeated here: dark mode follows the system (appearance "system"), signed-in devices (Devices),
// screen sharing in calls (GroupCall), the search screen, post drafts kept while writing (Drafts).
// Always there, without a switch (26 Dec: faults of the web app): the name on the browser's tab, and arrows for rows that run sideways (lib/webRows.ts).
import React, { useEffect, useRef, useState } from 'react';
import { linkInk } from '../lib/linkInk';
import { Platform, Pressable, Text, View, useWindowDimensions } from 'react-native';
import { MoModal } from '../lib/motion';
import { useFeature, t as $t } from '../lib/config';
import { useSession } from '../lib/api';
import { hushUnread } from '../lib/counts';
import { flash } from '../lib/flash';
import { chatOpen, giveChat, type Given } from '../lib/givenFiles';
import { inHush, quiet, useRoute } from '../lib/guard';
import { DESK_MIN } from '../lib/webDesk';
import { askAgain, tabName, typing } from '../lib/webInput';
import { startWebRows } from '../lib/webRows';
import { useChat } from '../chat/useChat';
import { useVaultForCounts } from '../chat/vault';
import { useStore } from '../store/useStore';
import { C, S, T } from '../theme/tokens';

const WEB = Platform.OS === 'web';
const keys = (): [string, string][] => [['?', $t('app.web.keys_help', 'Show these keys')], ['g h', $t('app.web.keys_home', 'Home')], ['g c', $t('app.web.keys_chats', 'Chats')],
  ['g s', $t('app.web.keys_search', 'Search')], ['g n', $t('app.web.keys_notices', 'Notifications')], ['↓ ↑', $t('app.web.keys_video', 'Next or previous video')], [$t('app.web.keys_space', 'Space'), $t('app.web.keys_pause', 'Pause or play the video')],
  ['m', $t('app.web.keys_sound', 'Sound of the videos on or off')], ['Esc', $t('app.web.keys_back', 'Back')], ['Ctrl + Shift + =', $t('app.web.keys_bigger', 'Larger text')], ['Ctrl + Shift + -', $t('app.web.keys_smaller', 'Smaller text')]];
const GO: Record<string, string> = { h: 'Home', c: 'Chats', s: 'Search', n: 'Notifications' };
const SIZE_KEY = 'lv.web.size'; const NO_KEY = 'lv.web.noticesNo';

/** Files dropped on the window, waiting for the new-post screen to take them (once). */
let dropped: any[] = [];
export const takeDropped = () => { const d = dropped; dropped = []; return d; };
const OPEN_KEY = 'lv.web.openChat';
/** Leave the chat's id for the next window or frame of this site to open (10 seconds), and give the address to load: the chats page. */
export const chatLink = (id: string) => { try { (globalThis as any).localStorage?.setItem(OPEN_KEY, JSON.stringify({ id, at: Date.now() })); } catch { /* storage off */ } return `${(globalThis as any).location?.pathname ?? '/'}?s=Chats&w=${encodeURIComponent(id)}`; };
export const popOut = (id: string) => { (globalThis as any).open?.(chatLink(id), `chat-${id}`, 'popup,width=440,height=760'); };
/** In the new window or frame: the chat left by this site's own page, if it is fresh and the address names the same one. */
export function openLeft(w: string | null): string | null {
  try { const ls = (globalThis as any).localStorage; const v = JSON.parse(ls?.getItem(OPEN_KEY) || 'null'); ls?.removeItem(OPEN_KEY);
    return v && typeof v.id === 'string' && v.id === w && Date.now() - Number(v.at) < 10000 ? v.id : null; } catch { return null; }
}
export const pickedFrom = (f: { name: string; type: string; size: number }, uri: string) =>
  f.type.startsWith('image/') || f.type.startsWith('video/') ? { uri, name: f.name, mime: f.type, size: f.size, kind: f.type.startsWith('video/') ? 'video' as const : 'image' as const } : null;

export const nextSize = (now: number, up: boolean) => Math.round(Math.min(1.5, Math.max(0.85, now + (up ? 0.1 : -0.1))) * 100) / 100;

export function WebExtras() {
  const keysOn = useFeature('webShortcuts'); const noticesOn = useFeature('webDesktopNotices'); const sizeOn = useFeature('webLargeText');
  const [sheet, setSheet] = useState(false); const g = useRef(0);
  useEffect(() => {
    if (!WEB || !(keysOn || sizeOn)) return;
    const d: any = (globalThis as any).document;
    let sheetOpen = false; const first = () => { sheetOpen = !!d.querySelector('[aria-modal="true"]'); };      // looked at before the sheet hears the key: Esc closes the sheet and nothing else
    const k = (e: any) => {
      if (sizeOn && (e.ctrlKey || e.metaKey) && e.shiftKey && (e.key === '+' || e.key === '=' || e.key === '-' || e.key === '_')) {
        e.preventDefault(); const n = nextSize(Number(localStorage.getItem(SIZE_KEY) || 1), e.key !== '-' && e.key !== '_'); localStorage.setItem(SIZE_KEY, String(n)); d.body.style.zoom = String(n); return;
      }
      if (!keysOn || typing(e.target) || e.ctrlKey || e.metaKey || e.altKey) return;
      if (e.key === 'Escape') { if (sheetOpen || e.defaultPrevented || quiet()) return; try { const nav = require('../../App').navRef; if (nav?.canGoBack?.()) nav.goBack(); } catch { /* not ready */ } return; }      // a call or a payment is never left by a key
      if (e.key === '?') { setSheet(true); return; }
      if (e.key === 'g') { g.current = Date.now(); return; }
      if (Date.now() - g.current < 1200 && GO[e.key]) { g.current = 0; try { require('../../App').navRef?.navigate?.(GO[e.key]); } catch { /* not ready */ } }
    };
    if (sizeOn) d.body.style.zoom = localStorage.getItem(SIZE_KEY) || '';
    d.addEventListener('keydown', first, true); d.addEventListener('keydown', k); return () => { d.removeEventListener('keydown', first, true); d.removeEventListener('keydown', k); if (sizeOn) d.body.style.zoom = ''; };
  }, [keysOn, sizeOn]);

  const popOn = useFeature('webPopOut'); const splitOn = useFeature('webSplitView');
  useEffect(() => {
    if (!WEB || !(popOn || splitOn)) return;
    const id = openLeft(new URLSearchParams((globalThis as any).location?.search ?? '').get('w')); if (!id) return;
    const t = setTimeout(() => { try { require('../../App').navRef?.navigate?.('ChatRoom', { id }); } catch { /* not ready */ } }, 400); return () => clearTimeout(t);
  }, [popOn, splitOn]);
  const dropOn = useFeature('webDragDrop');
  useEffect(() => {
    if (!WEB || !dropOn) return;
    const d: any = (globalThis as any).document; const URL_: any = (globalThis as any).URL;
    const mine = (files: any[]) => files.slice(0, 10).map((f: any) => pickedFrom(f, URL_.createObjectURL(f))).filter(Boolean) as Given[];
    const over = (e: any) => { if ([...(e.dataTransfer?.types ?? [])].includes('Files')) e.preventDefault(); };
    const drop = (e: any) => {
      const files = [...(e.dataTransfer?.files ?? [])]; if (!files.length) return; e.preventDefault(); const got = mine(files);
      if (!got.length) return flash($t('app.web.only_media', 'Only photos and videos can be dropped here'), 'err');
      if (chatOpen()) { giveChat(got); return; }      // dropped on an open chat: it goes there, never into a public post
      if (inHush()) return flash($t('app.web.open_chat_first', 'Open a chat first, then drop the photo on it'), 'err');
      dropped = got; try { require('../../App').navRef?.navigate?.('NewPost', { dropped: true }); } catch { /* not ready */ }
    };
    const paste = (e: any) => { const files = [...(e.clipboardData?.files ?? [])]; if (!files.length || !chatOpen()) return; const got = mine(files); if (got.length) { e.preventDefault(); giveChat(got); } };      // a screenshot pasted into a chat
    d.addEventListener('dragover', over); d.addEventListener('drop', drop); d.addEventListener('paste', paste, true);
    return () => { d.removeEventListener('dragover', over); d.removeEventListener('drop', drop); d.removeEventListener('paste', paste, true); };
  }, [dropOn]);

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
  const mayAsk = useRef<boolean | null>(null); if (mayAsk.current === null) mayAsk.current = (() => { if (!N || N.permission !== 'default') return false; try { return askAgain(Number((globalThis as any).localStorage?.getItem(NO_KEY)), Date.now()); } catch { return true; } })(); const [ask, setAsk] = useState(false);      // "Not now" is remembered: it came back with every reload
  const notNow = () => { setAsk(false); try { (globalThis as any).localStorage?.setItem(NO_KEY, String(Date.now())); } catch { /* storage off */ } };
  const signedIn = useSession(s => s.mode === 'online' && !!s.activeId); useRoute(s => s.name); const narrow = useWindowDimensions().width < DESK_MIN;      // not on the sign-in page, not over a call or a payment; above the tab bar in a narrow window
  const vault = useVaultForCounts(); const waiting = useChat(s => (WEB ? hushUnread(s.convs, vault) : 0));
  useEffect(() => { if (WEB) (globalThis as any).document.title = tabName(waiting); }, [waiting]);
  useEffect(() => startWebRows(), []);
  /* one question a day, like the place question and the others (lib/push): two at once lay on top of each other */
  useEffect(() => { if (!noticesOn || !signedIn || !mayAsk.current) return; let live = true; const P = require('../lib/push') as typeof import('../lib/push');
    const t = setTimeout(async () => { if (quiet() || await P.askedToday() || !live) return; mayAsk.current = false; await P.markAsked(); if (live) setAsk(true); }, 8000);
    return () => { live = false; clearTimeout(t); }; }, [noticesOn, signedIn]);

  if (!WEB) return null;
  return <>
    {noticesOn && ask && signedIn && !quiet() ? <View style={{ position: 'absolute', right: S.md, bottom: S.md + (narrow ? 84 : 0), zIndex: 50, backgroundColor: C.surface, borderRadius: 14, paddingTop: S.sm, paddingHorizontal: S.sm, borderWidth: 1, borderColor: C.line, maxWidth: 320 }}>
      <Text style={T.small}>{$t('app.web.notices_ask', 'Show LoopVib notices on this computer while the tab is in the background?')}</Text>
      <View style={{ flexDirection: 'row', gap: S.sm }}>
        <Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} accessibilityRole="button" style={{ minHeight: 44, justifyContent: 'center' }} onPress={() => { N.requestPermission().finally(() => setAsk(false)); }}><Text style={[T.small, { color: linkInk(), fontWeight: '700' }]}>{$t('app.web.notices_yes', 'Yes, show them')}</Text></Pressable>
        <Pressable hitSlop={{ top: 13, bottom: 13, left: 4, right: 4 }} accessibilityRole="button" style={{ minHeight: 44, minWidth: 64, justifyContent: 'center' }} onPress={notNow}><Text style={T.small}>{$t('app.web.notices_no', 'Not now')}</Text></Pressable>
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
