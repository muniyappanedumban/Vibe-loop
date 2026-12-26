/* Company sign-in (backend/app/enterprise_sso.py; features.entSso, OFF): staff check each company's setup before it works. The client secret is never sent here. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { TurnOn } from '../TurnOn';
import { ask } from '../Ask';
import { WorkLine, useUrgentFirst } from './WorkMeta';

type Row = { companyId: string; name: string; issuer: string; domains: string[]; status: 'waiting' | 'on' | 'refused' | 'stopped'; note: string; at: number };
const WORD = { waiting: 'Waiting for a check', on: 'Working', refused: 'Refused', stopped: 'Stopped' } as const; const TONE = { waiting: 'amber', on: 'mint', refused: 'red', stopped: 'muted' } as const;

export function CompanySignIn({ say }: { say: (s: string | null) => void }) {
  const { Card, Pill } = KIT; const first = useUrgentFirst('companysignin'); const q = useApi<{ returnUrl: string; items: Row[] }>('/admin/ent/sso'); const [url, setUrl] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const run = async (question: string, f: (reason: string) => Promise<unknown>) => {
    const reason = (await ask(question))?.trim(); if (reason == null) return; if (reason.length < 10) { say('Write a reason of at least 10 letters.'); return; }
    setBusy(true); say(null); try { await f(reason); setUrl(null); say('Saved successfully.'); q.reload(); } catch (e) { say((e as Error).message); } finally { setBusy(false); } };
  if (q.error) return <Card title="Company sign-in"><TurnOn k="entSso" title="Company sign-in" then={q.reload} /></Card>;
  const d = q.data; if (!d) return <Card title="Company sign-in"><p className="muted">Loading…</p></Card>;
  const site = url ?? d.returnUrl;
  return <><Card title="Address of the Ads website"><p className="muted small">People come back to this page after their company's sign-in. Every company enters the same address in its own system. Until it is saved, no company sign-in works.</p>
      <div className="row"><input aria-label="Address of the Ads website" placeholder="https://…/ads/index.html" maxLength={300} value={site} onChange={e => setUrl(e.target.value)} style={{ flex: 1, minWidth: 0 }} />
        <button className="btn sm prism" disabled={busy || site === d.returnUrl} onClick={() => run('Why change this address? (at least 10 letters)', reason => api('/admin/ent/sso/site', { method: 'PUT', body: { returnUrl: site.trim(), reason } }))}>Save</button></div></Card>
    <Card title="Companies"><p className="muted small">Before you approve: make sure the company owns the email domain and the sign-in address is its own. Each person still connects their own account.</p>
      {!d.items.length ? <p className="muted">No company has set this up yet.</p> : <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Company</th><th>Email domains</th><th>Sign-in address</th><th>State</th><th /></tr></thead>
        <tbody>{first(d.items, r => r.status === 'waiting' && r.companyId).map(r => <tr key={r.companyId}><td>{r.name}{r.status === 'waiting' ? <WorkLine q="companysignin" id={r.companyId} at={r.at} label={`the sign-in of ${r.name}`} /> : null}</td><td>{r.domains.join(', ')}</td><td style={{ overflowWrap: 'anywhere' }}>{r.issuer}</td><td><Pill tone={TONE[r.status]}>{WORD[r.status]}</Pill>{r.note ? <div className="small muted">{r.note}</div> : null}</td>
          <td><span className="row">{([['approve', 'Approve', r.status !== 'on'], ['refuse', 'Refuse', r.status === 'waiting'], ['stop', 'Stop', r.status === 'on']] as const).filter(x => x[2]).map(([k, l]) =>
            <button key={k} className={`btn sm ${k === 'approve' ? 'prism' : 'ghost'}`} disabled={busy} onClick={() => run(`Why ${l.toLowerCase()} ${r.name}? (at least 10 letters)`, reason => api(`/admin/ent/sso/${encodeURIComponent(r.companyId)}/${k}`, { method: 'POST', body: { reason, at: r.at } }))}>{l}</button>)}</span></td></tr>)}</tbody></table></div>}</Card></>;
}
