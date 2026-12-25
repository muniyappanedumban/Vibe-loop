/* Vibe Connect (EM-10, #308): every outside provider in one place — on/off, limits and spend caps per plug,
   providers an admin adds (EM-10-021, registered but not wired until code calls them) and the AI usage + cost view
   (EM-22-018). Reads need config.read; every change needs config.write and a reason (audited on the server).
   Keys are only ever shown masked. */
import { ask } from '../Ask';
import { useState } from 'react';
import { ConnectRoutes } from './StaffTools';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { codeWord } from '../plainWords';

type Policy = { enabled?: boolean; dailySpendCapPaise?: number; monthlySpendCapPaise?: number; dailyCallQuota?: number; ratePerMin?: number };
type Plug = { configured: boolean; mode: string | null; policy: Policy; usage: any; capabilities: string[]; custom: boolean; label?: string; baseUrl?: string; apiKey?: string; costPerCallPaise?: number; status?: string };
type Overview = { global: any; routes: Record<string, any>; capabilities: Record<string, string[]>; plugs: Record<string, Plug> };
type Usage = { day: string; month: string; totalMonthSpendPaise: number; note?: string; items: { plug: string; enabled: boolean; today: { calls: number; failures: number; spendPaise: number }; monthSpendPaise: number; dailySpendCapPaise: number | null; monthlySpendCapPaise: number | null; monthCapUsed: number | null; p95Ms: number | null; scope?: string }[] };

const inr = (p?: number | null) => p == null ? '—' : `₹${(p / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
const why = async (what: string) => { const r = await ask(`Reason for ${what} (saved in Change history)`); return r && r.trim().length >= 3 ? r.trim() : null; };

export function ConnectPage() {
  const { Gate, Card, Pill } = KIT;
  const o = useApi<Overview>('/admin/connect'); const u = useApi<Usage>('/admin/connect/ai-usage');
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState('');
  const [f, setF] = useState({ name: '', label: '', capability: '', baseUrl: '', apiKey: '', costPerCallPaise: '0' });
  const run = async (key: string, fn: () => Promise<any>, ok: string) => {
    setBusy(key); setMsg(null);
    try { await fn(); setMsg(ok); o.reload(); u.reload(); } catch (e: any) { setMsg(e?.message ?? 'Failed'); } finally { setBusy(''); }
  };
  const toggle = async (name: string, p: Plug) => { const reason = await why(`turning ${name} ${p.policy.enabled === false ? 'on' : 'off'}`); if (reason) run(name, () => api(`/admin/connect/plugs/${name}`, { method: 'PUT', body: { enabled: p.policy.enabled === false, reason } }), `${name} updated`); };
  const caps = async (name: string, p: Plug) => {
    const d = await ask('Daily spend cap in ₹ (blank = none)', p.policy.dailySpendCapPaise != null ? String(p.policy.dailySpendCapPaise / 100) : ''); if (d === null) return;
    const m = await ask('Monthly spend cap in ₹ (blank = none)', p.policy.monthlySpendCapPaise != null ? String(p.policy.monthlySpendCapPaise / 100) : ''); if (m === null) return;
    const reason = await why(`changing ${name} spend caps`); if (!reason) return;
    const paise = (x: string) => (x.trim() === '' ? undefined : Math.round(Number(x) * 100));
    if ([d, m].some(x => x.trim() !== '' && !(Number(x) >= 0))) return setMsg('Caps must be numbers ≥ 0');
    run(name, () => api(`/admin/connect/plugs/${name}`, { method: 'PUT', body: { dailySpendCapPaise: paise(d), monthlySpendCapPaise: paise(m), reason } }), `${name} caps saved`);
  };
  const add = async () => {
    if (!/^[a-z][A-Za-z0-9]{2,30}$/.test(f.name)) return setMsg('Name: camelCase, 3–31 characters');
    if (!/^[a-z][a-z0-9_]{1,40}$/.test(f.capability)) return setMsg('Capability: snake_case, e.g. text_to_speech');
    if (!f.baseUrl.startsWith('https://')) return setMsg('Base URL must start with https://');
    const reason = await why(`adding provider ${f.name}`); if (!reason) return;
    run('add', () => api('/admin/connect/providers', { method: 'POST', body: { name: f.name, label: f.label.trim() || f.name, capability: f.capability, baseUrl: f.baseUrl.trim(), apiKey: f.apiKey || undefined, costPerCallPaise: Math.round((Number(f.costPerCallPaise) || 0) * 100), reason } }),
      `${f.name} added. It is listed here but not used by the app yet`).then(() => setF({ name: '', label: '', capability: '', baseUrl: '', apiKey: '', costPerCallPaise: '0' }));
  };
  const remove = async (name: string) => { const reason = await why(`removing ${name}`); if (reason) run(name, () => api(`/admin/connect/providers/${name}?reason=${encodeURIComponent(reason)}`, { method: 'DELETE' }), `${name} removed`); };

  return <>
    {msg && <p className="note">{msg}</p>}
    <Card title="AI usage and cost" extra={<span className="muted small">{u.data ? `${u.data.month} · ${inr(u.data.totalMonthSpendPaise)} this month` : ''}</span>}>
      <Gate rs={[u]}>{() => !u.data!.items.length ? <p className="muted">No AI plugs yet.</p> : <>
        {u.data!.note && <p className="muted small">{u.data!.note}</p>}
        <table><thead><tr><th>Plug</th><th>Today</th><th>Spend today</th><th>This month</th><th>Monthly cap</th><th>p95</th></tr></thead><tbody>
          {u.data!.items.map(i => <tr key={i.plug}>
            <td><b>{codeWord(i.plug)}</b> {i.enabled ? <Pill tone="mint">on</Pill> : <Pill tone="gray">off</Pill>}{i.scope ? <div className="muted small">{codeWord(i.scope)}</div> : null}</td>
            <td>{i.today.calls.toLocaleString('en-IN')} calls{i.today.failures ? ` · ${i.today.failures} failed` : ''}</td>
            <td>{inr(i.today.spendPaise)}{i.dailySpendCapPaise != null ? <span className="muted small"> / {inr(i.dailySpendCapPaise)}</span> : null}</td>
            <td>{inr(i.monthSpendPaise)}</td>
            <td>{i.monthlySpendCapPaise != null ? <>{inr(i.monthlySpendCapPaise)}{i.monthCapUsed != null ? <div className="muted small">{Math.round(i.monthCapUsed * 100)}% used</div> : null}</> : '—'}</td>
            <td>{i.p95Ms != null ? `${i.p95Ms} ms` : '—'}</td>
          </tr>)}</tbody></table></>}</Gate>
    </Card>
    {o.data ? <ConnectRoutes o={o.data} reload={o.reload} /> : null}
    <Card title="Outside services" extra={<span className="muted small">Turn off, set a limit, or remove one you added</span>}>
      <Gate rs={[o]}>{() => <table><thead><tr><th>Provider</th><th>Capabilities</th><th>Status</th><th>Caps (day / month)</th><th /></tr></thead><tbody>
        {Object.entries(o.data!.plugs).map(([name, p]) => <tr key={name}>
          <td><b>{p.label ?? codeWord(name)}</b>{p.custom ? <> <Pill tone="violet">added</Pill><div className="muted small">{p.baseUrl} · key {p.apiKey ?? 'none'} · {inr(p.costPerCallPaise)}/call</div></> : <div className="muted small">{p.mode ?? ''}</div>}</td>
          <td>{p.capabilities.map(codeWord).join(', ') || '—'}</td>
          <td>{p.custom ? <span className="muted small">{codeWord(p.status)}</span> : p.configured ? <Pill tone="mint">configured</Pill> : <Pill tone="gray">not set up</Pill>}{p.policy.enabled === false ? <> <Pill tone="red">off</Pill></> : null}</td>
          <td>{inr(p.policy.dailySpendCapPaise)} / {inr(p.policy.monthlySpendCapPaise)}</td>
          <td style={{ whiteSpace: 'nowrap' }}>
            <button className="btn sm ghost" disabled={busy === name} onClick={() => toggle(name, p)}>{p.policy.enabled === false ? 'Turn on' : 'Turn off'}</button>{' '}
            <button className="btn sm ghost" disabled={busy === name} onClick={() => caps(name, p)}>Caps</button>{' '}
            {p.custom ? <button className="btn sm ghost" disabled={busy === name} onClick={() => remove(name)}>Remove</button> : null}
          </td></tr>)}</tbody></table>}</Gate>
    </Card>
    <Card title="Add an outside service" extra={<span className="muted small">Only puts it in the list. It works after a developer has connected it</span>}>
      <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
        <input placeholder="name (camelCase)" value={f.name} onChange={e => setF({ ...f, name: e.target.value })} aria-label="Provider name" />
        <input placeholder="Label" value={f.label} onChange={e => setF({ ...f, label: e.target.value })} aria-label="Label" />
        <input placeholder="capability (snake_case)" value={f.capability} onChange={e => setF({ ...f, capability: e.target.value })} aria-label="Capability" list="vl-caps" />
        <datalist id="vl-caps">{Object.keys(o.data?.capabilities ?? {}).map(c => <option key={c} value={c} />)}</datalist>
        <input placeholder="https://base.url" value={f.baseUrl} onChange={e => setF({ ...f, baseUrl: e.target.value })} aria-label="Base URL" />
        <input placeholder="API key (optional)" type="password" autoComplete="off" value={f.apiKey} onChange={e => setF({ ...f, apiKey: e.target.value })} aria-label="API key" />
        <input placeholder="₹ for one call" inputMode="decimal" value={f.costPerCallPaise} onChange={e => setF({ ...f, costPerCallPaise: e.target.value })} aria-label="Cost of one call in rupees" style={{ width: 120 }} />
        <button className="btn ink" disabled={busy === 'add'} onClick={add}>{busy === 'add' ? 'Adding…' : 'Add provider'}</button>
      </div>
    </Card>
  </>;
}
