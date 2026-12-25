/* R44 Privacy controls (owner spec 1 Dec, 21:20): screenshot protection and chat privacy mode, each with a GLOBAL master and a Hush
   and a Glow switch, the chat-privacy time bounds, and the chats under a moderation or legal hold (their messages are kept, not swept).
   People get their own switch only where the admin offers it (the server's two layers: screen_protect.offered / chat_privacy).
   Every value lives in the base config layer, so each save is versioned, kept in the history and can be rolled back (shown below). */
import { useCallback, useEffect, useState } from 'react';
import { api, useSettingsChanged } from '../api';
import { was } from '../settingsTag';
import { KIT } from '../App';
import { codeWord } from '../plainWords';

type Layer = Record<string, unknown>;
type Hist = { version: number; action: string; by: string; at: number; before: Layer | null; after: Layer | null };
type Hold = { cid: string; kind: string; reason: string; by: string; at: number };
const OPTIONS = [3600, 86400, 604800];
const LABEL: Record<number, string> = { 3600: '1 hour', 86400: '24 hours', 604800: '7 days' };
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

const get = (o: unknown, path: string): unknown => path.split('.').reduce<unknown>((x, k) => (x && typeof x === 'object' ? (x as Record<string, unknown>)[k] : undefined), o);
function set(o: Layer, path: string, v: unknown): Layer {
  const [k, ...rest] = path.split('.'); const cur = (o[k] && typeof o[k] === 'object' ? o[k] : {}) as Layer;
  return { ...o, [k]: rest.length ? set(cur, rest.join('.'), v) : v };
}
/** The switches on this page: [path in the base layer, label]. Same paths the server reads (screen_protect.py, chat_privacy.py). */
export const SWITCHES: [string, string][] = [
  ['features.screenProtection', 'Screenshot protection: whole app'],
  ['defaults.hush.screenshotProtection', 'Screenshot protection: in Hush'],
  ['defaults.glow.screenshotProtection', 'Screenshot protection: in Glow'],
  ['features.chatPrivacyMode', 'Disappearing chats: whole app'],
  ['features.fadeChat', 'Disappearing chats: in Hush'],
  ['features.glowFadeChat', 'Disappearing chats: in Glow'],
];

export function PrivacyControls() {
  const { Card, Pill, Toggle } = KIT;
  const [base, setBase] = useState<Layer | null>(null); const [resolved, setResolved] = useState<Layer | null>(null);
  const [hist, setHist] = useState<Hist[]>([]); const [holds, setHolds] = useState<Hold[] | null>(null);
  const [err, setErr] = useState<string | null>(null); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(async () => {
    try {
      const l = await api<{ layers: Record<string, Layer> }>('/admin/config/layers'); setBase(l.layers.base ?? {});
      setResolved(await api<Layer>('/admin/config/preview').catch(() => null));
      const h = await api<Hist[]>('/admin/config/base/history');
      setHist(h.filter(x => SWITCHES.some(([p]) => JSON.stringify(get(x.before, p)) !== JSON.stringify(get(x.after, p)))
        || ['limits.fadeMinSec', 'limits.fadeMaxSec'].some(p => JSON.stringify(get(x.before, p)) !== JSON.stringify(get(x.after, p)))).slice(0, 20));
      setHolds(await api<Hold[]>('/admin/conv/holds').catch(() => null)); setErr(null);
    } catch (e) { setErr((e as Error).message); }
  }, []);
  useEffect(() => { load(); }, [load]); useSettingsChanged(load);
  const value = (p: string) => { const own = get(base, p); return own === undefined ? get(resolved, p) : own; };
  const save = async (next: Layer, done: string) => {
    setBusy(true); setMsg(null);
    try { await api('/admin/config/base', { method: 'PUT', body: next }); setMsg(done); await load(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  const undo = async (v: number) => {
    setBusy(true); setMsg(null);
    try { await api(`/admin/config/base/rollback/${v}` + was(base), { method: 'POST' }); setMsg(`Put back the change v${v}`); await load(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  if (!base) return <Card title="Privacy controls"><p className="muted">{err ?? 'Loading…'}</p></Card>;
  const lo = (value('limits.fadeMinSec') as number) ?? OPTIONS[0]; const hi = (value('limits.fadeMaxSec') as number) ?? OPTIONS[2];
  const masterOff = (p: string) => p.startsWith('defaults.') ? value('features.screenProtection') !== true : !p.endsWith('chatPrivacyMode') && value('features.chatPrivacyMode') !== true;

  return (
    <div className="grid">
      <Card title="Screenshot protection and chat privacy mode">
        <p className="muted">With the whole-app switch off, neither Hush nor Glow offers it. A person can turn it on
          for themselves (or a chat) only where it is offered here. Screenshot protection can't stop a photo of a screen taken with another phone;
          the app says so.</p>
        <table className="tbl"><tbody>{SWITCHES.map(([p, label]) => {
          const on = value(p) === true;
          return <tr key={p}><td>{label}</td>
            <td>{masterOff(p) && !p.includes('master') ? <Pill tone="gray">whole-app switch is off</Pill> : null}</td>
            <td><Toggle on={on} disabled={busy} onClick={() => save(set(base, p, !on), `${label}: ${on ? "OFF" : "ON"}`)} label={label} /></td></tr>;
        })}</tbody></table>
        {msg ? <p className="muted">{msg}</p> : null}
      </Card>
      <Card title="Chat privacy mode: how long people may choose">
        <div className="row">
          <label>Shortest <select aria-label="Shortest" value={lo} disabled={busy} onChange={e => save(set(base, 'limits.fadeMinSec', Number(e.target.value)), 'Saved successfully.')}>
            {OPTIONS.filter(o => o <= hi).map(o => <option key={o} value={o}>{LABEL[o]}</option>)}</select></label>
          <label>Longest <select aria-label="Longest" value={hi} disabled={busy} onChange={e => save(set(base, 'limits.fadeMaxSec', Number(e.target.value)), 'Saved successfully.')}>
            {OPTIONS.filter(o => o >= lo).map(o => <option key={o} value={o}>{LABEL[o]}</option>)}</select></label>
        </div>
        <p className="muted small">Messages are removed from LoopVib after the chosen time, except in a chat under a hold (below).</p>
      </Card>
      <Card title={`Chats under a hold · ${holds ? holds.length : '…'}`}>
        {holds == null ? <p className="muted">Holds can't be read with your role.</p> : holds.length === 0 ? <p className="muted">No chat is held.</p> : (
          <table className="tbl"><thead><tr><th>Chat</th><th>Kind</th><th>Why</th><th>By</th><th>Since (IST)</th></tr></thead>
            <tbody>{holds.map(h => <tr key={h.cid}><td className="mono">{h.cid}</td><td>{codeWord(h.kind)}</td><td>{h.reason}</td><td>{h.by}</td><td>{h.at ? when(h.at) : ''}</td></tr>)}</tbody></table>)}
        <p className="muted small">A hold is placed or lifted from the chat's case (privacy permission), with a reason, and kept in the history.</p>
      </Card>
      <Card title="Changes to these settings">
        {hist.length === 0 ? <p className="muted">No changes yet.</p> : (
          <table className="tbl"><thead><tr><th>Version</th><th>When (IST)</th><th>Who</th><th>What changed</th><th></th></tr></thead>
            <tbody>{hist.map(h => <tr key={h.version}><td>v{h.version}</td><td>{when(h.at)}</td><td>{h.by}</td>
              <td className="small">{[...SWITCHES.map(([p]) => p), 'limits.fadeMinSec', 'limits.fadeMaxSec']
                .filter(p => JSON.stringify(get(h.before, p)) !== JSON.stringify(get(h.after, p))).map(p => `${p}: ${String(get(h.before, p) ?? '—')} → ${String(get(h.after, p) ?? '—')}`).join(' · ')}</td>
              <td><button className="btn sm ghost" disabled={busy} onClick={() => undo(h.version)}>Put back</button></td></tr>)}</tbody></table>)}
      </Card>
    </div>
  );
}
