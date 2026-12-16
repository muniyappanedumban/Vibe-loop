// What listens for calls from the first second. The call pages (screens/Parity, screens/GroupCall) are only fetched when a call is opened.
import { Platform } from 'react-native';
import { online, useSession } from '../lib/api';
import { hosted, partOn } from '../lib/callParts';
import { opened, rang, secondOver, setLines } from '../lib/callLines';
import { inOneCall } from '../lib/callRules';
import { feature } from '../lib/config';
import { connectRealtime, onEvent, rtSend } from '../lib/realtime';
import { callRang } from '../lib/vaultState';

export function startParity(nav: { navigate: (r: string, p?: any) => void; isReady: () => boolean }) {
  onEvent('call.invite', ev => { if (!feature('calls') || !nav.isReady()) return;
    if (!inOneCall()) { if (hosted()) setLines(s => opened(s, { incoming: ev }, false)); else nav.navigate('Call', { incoming: ev }); return; }
    if (!partOn('callWaiting') || ev.silent === true) return;      // rings out and shows as missed, as before
    setLines(s => rang(s, ev)); rtSend({ type: 'call.waiting', callId: ev.callId }); });      // their phone says "speaking to someone else", never who
  for (const t of ['call.end', 'call.reject', 'call.answer'] as const) onEvent(t, ev => setLines(s => secondOver(s, ev.callId)));
  const boot = async () => {
    if (!useSession.getState().token || !online()) return;
    connectRealtime();
    if (feature('e2ee')) { const { ensureKeys } = await import('./e2ee'); ensureKeys().catch(() => {}); }
    if (feature('push') && Platform.OS !== 'web') { const { registerPushQuietly } = await import('../lib/push'); registerPushQuietly(); }
  };
  boot(); useSession.subscribe((s, p) => { if (s.token && s.token !== p.token) setTimeout(boot, 500); });
}

/** App-wide: a ring in one of my groups opens the join sheet. */
export function startGroupCalls(nav: { navigate: (r: string, p?: any) => void; isReady: () => boolean }) {
  onEvent('call.group.ring', ev => { if (feature('calls') && feature('groupCalls') && nav.isReady() && !inOneCall()) { callRang(ev.convId); if (hosted()) setLines(s => opened(s, { ...ev, ring: true, group: true }, false)); else nav.navigate('GroupCall', { ...ev, ring: true }); } });
}
