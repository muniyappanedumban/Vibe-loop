/* R132 screens 61-63 (vibeloop2's safety_rules.py; features.safetyRules OFF): alerts, what to do with the account, and the rules.
   Alerts are listed without their content; opening one needs a reason and is kept in the history. Rules can only be made stricter. */
import { sure } from '../Ask';
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { SafetyWords } from './SafetyWords';
import { With } from './SmallCards';
import { ACTION_TEXT, TYPE_TEXT, allowed, lengthProblem, type Alert, type Rules } from '../safetyDesk';
import { codeWord } from '../plainWords';
import { WorkLine, useUrgentFirst } from './WorkMeta';

type Layer = Record<string, unknown> & { contentRules?: { rules?: Record<string, Record<string, string>>; warningsBeforeSuspend?: number; newAccountDays?: number } };
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

export function SafetyDesk() {
  const { Card, Kpi, Pill } = KIT; const first = useUrgentFirst('alerts'); const sum = useApi<{ urgent: number; open: number; blockedToday: number; appeals: number }>('/admin/safety/summary');
  const [status, setStatus] = useState('open'); const [items, setItems] = useState<Alert[] | null>(null); const [rules, setRules] = useState<Rules | null>(null);
  const [sel, setSel] = useState<Alert | null>(null); const [detail, setDetail] = useState<Record<string, unknown> | null>(null); const [why, setWhy] = useState('');
  const [draft, setDraft] = useState<Record<string, Record<string, string>>>({}); const [warn, setWarn] = useState<number | null>(null); const [fresh, setFresh] = useState<number | null>(null);
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(async () => {
    try { setItems((await api<{ items: Alert[] }>(`/admin/safety/alerts?status=${status}`)).items); } catch (e) { setItems([]); setMsg((e as Error).message); }
    try { setRules(await api<Rules>('/admin/safety/rules')); } catch (e) { setMsg((e as Error).message); }
  }, [status]);
  useEffect(() => { load(); }, [load]);
  const run = async (f: () => Promise<void>) => { setBusy(true); setMsg(null); try { await f(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const pick = (a: Alert) => { setSel(a); setDetail(null); setWhy(''); setMsg(null); };
  const open = () => { if (!sel) return; const p = lengthProblem(why, 10); if (p) { setMsg(p); return; }
    run(async () => { setDetail(await api<Record<string, unknown>>(`/admin/safety/alerts/${encodeURIComponent(sel.id)}/view`, { method: 'POST', body: { reason: why.trim() } })); setMsg('Opened. This is in the audit log.'); }); };
  const act = async (action: 'warn' | 'suspend' | 'block' | 'dismiss' | 'quiet' | 'unquiet', days?: number, devices?: boolean) => { if (!sel) return; const p = lengthProblem(why, 5); if (p) { setMsg(p); return; }
    if (action === 'block' && !await sure(devices ? 'Block this account and its devices? Nobody can sign in on those devices then, people who share them neither. A block has no appeal window.' : 'Block this account? A block has no appeal window.')) return;
    run(async () => { await api(`/admin/safety/accounts/${encodeURIComponent(sel.uid)}/action`, { method: 'POST', body: { action, reason: why.trim(), alertId: sel.id, ...(days ? { days } : {}), ...(devices ? { devices } : {}) } }); setSel(null); sum.reload(); await load(); setMsg('Done'); }); };
  const [many, setMany] = useState(''); const n = Number(many); const okDays = Number.isInteger(n) && n >= 1 && n <= 365;
  const save = () => run(async () => {
    const base: Layer = { ...((await api<{ layers: Record<string, Layer> }>('/admin/config/layers')).layers.base ?? {}) }; const cr = base.contentRules ?? {};
    const next = { ...(cr.rules ?? {}) }; for (const [c, per] of Object.entries(draft)) next[c] = { ...(next[c] ?? {}), ...per };
    await api('/admin/config/base', { method: 'PUT', body: { ...base, contentRules: { ...cr, rules: next, ...(warn === null ? {} : { warningsBeforeSuspend: warn }), ...(fresh === null ? {} : { newAccountDays: fresh }) } } });
    setDraft({}); setWarn(null); setFresh(null); await load(); setMsg('Saved successfully.'); });
  const dirty = warn !== null || fresh !== null || Object.keys(draft).length > 0;
  return <div className="grid">
    {msg ? <p className="small" role="status">{msg}</p> : null}
    {sum.data ? <div className="kpis"><Kpi label="Urgent now" value={String(sum.data.urgent)} tone={sum.data.urgent ? 'bad' : ''} /><Kpi label="Waiting" value={String(sum.data.open)} /><Kpi label="Blocked today" value={sum.data.blockedToday.toLocaleString('en-IN')} /><Kpi label="Appeals" value={String(sum.data.appeals)} /></div> : null}
    <Card title={`Safety alerts · ${items?.length ?? '…'}`} extra={<div className="tabs">{['open', 'actioned', 'dismissed', 'all'].map(s => <button key={s} className={status === s ? 'on' : ''} aria-pressed={status === s} onClick={() => { setSel(null); setStatus(s); }}>{codeWord(s)}</button>)}</div>}>
      <table className="tbl"><thead><tr><th>Time</th><th>Where</th><th>Type</th><th>Account</th><th>Status</th><th /></tr></thead><tbody>
        {first(items ?? [], a => a.status === 'open' && a.id).map(a => <tr key={a.id}><td>{when(a.at)}</td><td>{a.app}</td><td>{TYPE_TEXT[a.type] ?? a.type}{a.status === 'open' ? <WorkLine q="alerts" id={a.id} at={a.at} label={`the alert about ${a.uid}`} /> : null}</td><td><code>{a.uid}</code></td>
          <td><Pill tone={a.urgent ? 'coral' : 'amber'}>{a.urgent ? 'urgent' : a.status}</Pill></td><td><button className="btn sm ghost" onClick={() => pick(a)}>Decide</button></td></tr>)}
        {items && !items.length ? <tr><td colSpan={6} className="muted small">No alerts.</td></tr> : null}
      </tbody></table>
    </Card>
    {sel ? <Card title={`${TYPE_TEXT[sel.type] ?? sel.type} · ${sel.uid}`}>
      <p className="muted small">The reason goes in the audit log. For a warning, suspension or block, the person sees it too.</p>
      <div className="row"><input aria-label="Reason" placeholder="Reason" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} />
        <button className="btn sm ghost" disabled={busy} onClick={open}>Open the details</button>
        <button className="btn sm" disabled={busy} onClick={() => act('warn')}>Warn</button><button className="btn sm" disabled={busy} onClick={() => act('suspend')}>Suspend</button>{rules?.suspendDays?.map(d => <button key={d} className="btn sm" disabled={busy} onClick={() => act('suspend', d)}>Suspend {d} days</button>)}
        <button className="btn sm danger" disabled={busy} onClick={() => act('block')}>Block</button>{rules?.deviceBlock ? <button className="btn sm danger" disabled={busy} onClick={() => act('block', undefined, true)}>Block with devices</button> : null}<button className="btn sm ghost" disabled={busy} onClick={() => act('dismiss')}>Dismiss</button></div>
      {rules?.anyDays || rules?.quiet ? <div className="row mt"><label className="small">For how many days <input aria-label="For how many days" inputMode="numeric" style={{ width: 64 }} value={many} onChange={e => setMany(e.target.value)} /></label>
        {rules.anyDays ? <button className="btn sm" disabled={busy || !okDays} onClick={() => act('suspend', n)}>Suspend for these days</button> : null}
        {rules.quiet ? <><button className="btn sm" disabled={busy || !okDays} onClick={() => act('quiet', n)}>Read but not post</button><button className="btn sm ghost" disabled={busy} onClick={() => act('unquiet')}>Let them post again</button></> : null}</div> : null}
      {detail ? <ul className="small">{Object.entries(detail).map(([k, v]) => <li key={k}>{k}: {String(v)}</li>)}</ul> : null}
    </Card> : null}
    {rules ? <Card title="Rules (can only be made stricter)">
      <p className="muted small">{rules.honestLimit}</p>
      <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Never allowed</th>{rules.apps.map(a => <th key={a}>{a}</th>)}</tr></thead><tbody>
        {Object.keys(rules.locked).map(c => <tr key={c}><td>{TYPE_TEXT[c] ?? c}</td>{rules.apps.map(a => <td key={a}><select aria-label={`${TYPE_TEXT[c] ?? c} in ${a}`} value={draft[c]?.[a] ?? rules.rules[c]?.[a] ?? rules.locked[c]}
          onChange={e => setDraft({ ...draft, [c]: { ...(draft[c] ?? {}), [a]: e.target.value } })}>{allowed(rules, c).map(x => <option key={x} value={x}>{ACTION_TEXT[x] ?? x}</option>)}</select></td>)}</tr>)}
      </tbody></table></div>
      <div className="row mt"><label className="small">Warnings before an urgent alert <select value={warn ?? rules.warningsBeforeSuspend} onChange={e => setWarn(Number(e.target.value))}>{[1, 2, 3].map(n => <option key={n} value={n}>{codeWord(n)}</option>)}</select></label>
        {rules.newAccountDays === undefined ? null : <label className="small">New accounts: every match is urgent for <select value={fresh ?? rules.newAccountDays} onChange={e => setFresh(Number(e.target.value))}>{[...new Set([0, 3, 7, 14, 30, rules.newAccountDays])].sort((a, b) => a - b).map(n => <option key={n} value={n}>{n ? `${n} days` : 'off'}</option>)}</select></label>}
        <With perm="config.write"><button className="btn sm" disabled={busy || !dirty} onClick={save}>Save rules</button></With></div>
    </Card> : null}
    <SafetyWords />
  </div>;
}
