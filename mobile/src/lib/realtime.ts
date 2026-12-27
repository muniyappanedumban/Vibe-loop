// Real-time gateway client (WebSocket). Replaces polling when the server's `realtime` feature is on.
// Reconnects with backoff, re-subscribes after network changes, and falls back to polling if the socket can't connect.
import { create } from 'zustand';
import { AppState, Platform } from 'react-native';
import { useSession, online, cover } from './api';
import { feature } from './config';
import { onLeave } from './accountScope';
import { needFullResync, ownResync, seqFrame, sinceParam, type SeqState } from './rtSeq';
import { inCall, onCallsOver } from './guard';

type Handler = (ev: any) => void;
// In the background a phone holds no connection, except during a call: it costs battery, and the server rings a phone that is connected only through it, not with a notification.
const away = () => Platform.OS !== 'web' && AppState.currentState === 'background' && !inCall();
const handlers = new Map<string, Set<Handler>>();
export const onEvent = (type: string, fn: Handler) => { if (!handlers.has(type)) handlers.set(type, new Set()); handlers.get(type)!.add(fn); return () => handlers.get(type)!.delete(fn); };
type RT = { status: 'off' | 'connecting' | 'live' | 'retrying'; typing: Record<string, Record<string, number>>; presence: Record<string, { online: boolean; lastSeen: number | null }> };
export const useRealtime = create<RT>(() => ({ status: 'off', typing: {}, presence: {} }));

// What was missed while the connection was gone comes again (?since=); only when the server can't, everything is read anew ('reconnected' says which). Never shared across accounts.
let seq: SeqState = { account: null, last: null }; let askedSince = false; let reloaded = false; let helloTimer: any = null;
const emit = (type: string, ev: any) => handlers.get(type)?.forEach(fn => { try { fn(ev); } catch {} });
let ws: WebSocket | null = null; let tries = 0; let opened = 0; let timer: any = null; let pinger: any = null;
export function rtSend(msg: any) { if (ws && ws.readyState === 1) { ws.send(JSON.stringify(msg)); return true; } return false; }
export function connectRealtime() {
  if (!online() || !feature('realtime') || away()) return;
  const { apiUrl, token } = useSession.getState(); if (!token) return;
  if (ws && (ws.readyState === 0 || ws.readyState === 1)) return;
  { const id = useSession.getState().activeId; if (cover.holds(id)) { cover.clear(id).then(connectRealtime, schedule); return; } }   // lib/appPin
  useRealtime.setState({ status: tries ? 'retrying' : 'connecting' });
  const since = sinceParam(seq, useSession.getState().activeId); askedSince = !!since;
  const url = apiUrl.replace(/^http/, 'ws') + `/ws?token=${encodeURIComponent(token)}${since}`;
  try { ws = new WebSocket(url); } catch { return schedule(); }
  const mine = ws;   // a closed socket can still deliver what was on its way: it was another account's
  ws.onopen = () => { if (ws !== mine) return; opened = Date.now(); useRealtime.setState({ status: 'live' }); clearInterval(pinger); pinger = setInterval(() => rtSend({ type: 'ping' }), 25_000);
    clearTimeout(helloTimer); reloaded = false; helloTimer = setTimeout(() => { if (ws === mine) emit('reconnected', { full: true }); }, 5000); };   // no word from the server: as if nothing was replayed
  ws.onmessage = e => {
    if (ws !== mine) return;
    let ev: any; try { ev = JSON.parse(String(e.data)); } catch { return; }
    const r = seqFrame(seq, useSession.getState().activeId, ev); seq = r.st; if (r.drop) return;
    if (ev.type === 'hello') { clearTimeout(helloTimer); const full = needFullResync(askedSince, ev); reloaded = ownResync(askedSince, ev); emit('reconnected', { full }); }
    if (ev.type === 'resync' && reloaded) { reloaded = false; return; }   // the one that comes with hello: read anew already
    if ([ev.convId, ev.userId].some(k => k === '__proto__' || k === 'constructor' || k === 'prototype')) return;   // CodeQL remote property injection
    // CodeQL remote property injection: remote ids never become a computed property write; the maps are rebuilt from entries
    const cid = String(ev.convId ?? ''), uid = String(ev.userId ?? '');
    if (ev.type === 'typing') useRealtime.setState(s => ({ typing: Object.fromEntries([...Object.entries(s.typing).filter(([k]) => k !== cid),
      [cid, Object.fromEntries([...Object.entries(new Map(Object.entries(s.typing)).get(cid) ?? {}).filter(([k]) => k !== uid), [uid, ev.on ? Date.now() : 0]])]]) }));
    if (ev.type === 'presence') useRealtime.setState(s => ({ presence: Object.fromEntries([...Object.entries(s.presence).filter(([k]) => k !== uid), [uid, { online: !!ev.online, lastSeen: ev.lastSeen ?? null }]]) }));
    handlers.get(ev.type)?.forEach(fn => { try { fn(ev); } catch {} }); handlers.get('*')?.forEach(fn => { try { fn(ev); } catch {} });
  };
  ws.onclose = (e: any) => {
    if (ws !== mine) return;
    clearInterval(pinger); ws = null;
    // 4401 = session expired/replaced, 4403 = suspended or realtime switched off by admin → stop and fall back to polling (no reconnect storm).
    if (e?.code === 4401 || e?.code === 4403) { tries = 0; useRealtime.setState({ status: 'off' }); return; }
    if (online()) schedule(); else useRealtime.setState({ status: 'off' });
  };
  ws.onerror = () => { try { mine.close(); } catch {} };
}
function schedule() { clearTimeout(timer); if (opened && Date.now() - opened > 10_000) tries = 0; opened = 0; tries++; useRealtime.setState({ status: 'retrying' }); timer = setTimeout(connectRealtime, retryWait(tries)); }
/** Growing waits, each spread over its own length: after a server restart every phone would come back in the same second, and the next server would fall too. */
export function retryWait(n: number, draw = Math.random) { const base = Math.min(30_000, 1000 * 2 ** Math.min(n, 5)); return Math.round(base / 2 + draw() * base / 2); }
export function disconnectRealtime() { clearTimeout(timer); clearTimeout(helloTimer); clearInterval(pinger); tries = 0; const old = ws; ws = null; try { old?.close(); } catch {} useRealtime.setState({ status: 'off', typing: {}, presence: {} }); }
export const typingIn = (convId: string) => Object.entries(useRealtime.getState().typing[convId] ?? {}).filter(([, t]) => t && Date.now() - t < 6000).map(([u]) => u);
// At once, not after a while: Android stops an app's timers when it is left. Also when the last call ends there.
const leave = () => { if (away()) disconnectRealtime(); };
AppState.addEventListener('change', s => { if (s === 'active') connectRealtime(); else leave(); });
onCallsOver(leave);
useSession.subscribe((s, p) => { if (s.activeId !== p.activeId) seq = { account: s.activeId, last: null }; if (s.token !== p.token) { disconnectRealtime(); if (s.token) setTimeout(connectRealtime, 300); } });
onLeave(disconnectRealtime);
