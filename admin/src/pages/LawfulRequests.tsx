/* Lawful-request desk (lawful_requests.py, features.lawfulRequestDesk OFF): a court or police request for a person's account details is logged
   by a security admin, approved by a DIFFERENT security admin (step-up), then released as a fixed list of fields. The server itself requires the
   two people, so no client-side maker-checker is layered on. Never: message or call content, passwords, card data, live location (not held). */
import { PersonBox } from './PersonBox';
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { SwitchHere } from '../TurnOn';
import { api } from '../api';
import { sure } from '../Ask';
import { WorkLine, useUrgentFirst } from './WorkMeta';
import { codeWord } from '../plainWords';

type Req = { id: string; at: number; byHandle: string; authority: string; reference: string; basis: string; uid: string; fields: string[]; reason: string;
  status: 'logged' | 'approved' | 'released' | 'refused' | 'withdrawn'; approvedByHandle?: string; approvedAt?: number; releasedAt?: number; releasedFields?: string[]; note?: string };
type Fields = { releasable: Record<string, string>; never: string; on: boolean };
const when = (t?: number) => t ? new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '';
const TONE: Record<Req['status'], 'amber' | 'mint' | 'violet' | 'grey'> = { logged: 'amber', approved: 'violet', released: 'mint', refused: 'grey', withdrawn: 'grey' };

export function LawfulRequests() {
  const { Card, Pill } = KIT; const first = useUrgentFirst('lawful');
  const [meta, setMeta] = useState<Fields | null>(null); const [items, setItems] = useState<Req[] | null>(null); const [status, setStatus] = useState('');
  const [data, setData] = useState<{ id: string; data: Record<string, unknown> } | null>(null); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [draft, setDraft] = useState({ authority: '', reference: '', basis: '', uid: '', reason: '', fields: [] as string[] });
  const load = useCallback(async () => { try { setMeta(await api<Fields>('/admin/lawful/fields')); setItems((await api<{ items: Req[] }>(`/admin/lawful${status ? `?status=${status}` : ''}`)).items); } catch (e) { setMsg((e as Error).message); } }, [status]);
  useEffect(() => { load(); }, [load]);
  const run = async (f: () => Promise<void>) => { setBusy(true); setMsg(null); try { await f(); await load(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const log = () => run(async () => { await api('/admin/lawful', { method: 'POST', body: draft }); setDraft({ authority: '', reference: '', basis: '', uid: '', reason: '', fields: [] }); setMsg('Logged. A second security admin must approve.'); });
  const act = (r: Req, a: 'approve' | 'release' | 'refuse' | 'withdraw') => run(async () => {
    if (a === 'release' && !await sure(`Release ${r.fields.length} field(s) about this account to ${r.authority} (${r.reference})? This is kept in the history and the owner is told.`)) return;
    const out = await api<Req & { data?: Record<string, unknown> }>(`/admin/lawful/${encodeURIComponent(r.id)}/${a}`, { method: 'POST' });
    if (a === 'release' && out.data) setData({ id: r.id, data: out.data });
  });
  if (meta && !meta.on) return <Card title="Lawful requests"><p className="muted">Nothing can be logged or released while this desk is off.</p> <SwitchHere k={'lawfulRequestDesk'} /></Card>;
  return <>
    <Card title="Lawful requests: court or police requests for account details">
      <p className="muted">Log the request, a different security admin approves, then release only the listed fields. Everything is kept in the history. {meta?.never}</p>
      <div className="grid2">
        <input aria-label="authority" placeholder="Authority (court or police station)" value={draft.authority} onChange={e => setDraft({ ...draft, authority: e.target.value })} />
        <input aria-label="reference" placeholder="Order or notice number" value={draft.reference} onChange={e => setDraft({ ...draft, reference: e.target.value })} />
        <input aria-label="basis" placeholder="Legal basis (section, date)" value={draft.basis} onChange={e => setDraft({ ...draft, basis: e.target.value })} />
        <PersonBox aria-label="account id" placeholder="Name, @name or ID" value={draft.uid} onChange={e => setDraft({ ...draft, uid: e.target.value })} />
      </div>
      <textarea aria-label="reason" placeholder="Why, and where the paper copy is filed (10+ characters)" value={draft.reason} onChange={e => setDraft({ ...draft, reason: e.target.value })} />
      <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>{Object.entries(meta?.releasable ?? {}).map(([k, d]) => <button key={k} title={d} className={'chip' + (draft.fields.includes(k) ? ' on' : '')} aria-pressed={draft.fields.includes(k)} onClick={() => setDraft({ ...draft, fields: draft.fields.includes(k) ? draft.fields.filter(x => x !== k) : [...draft.fields, k] })}>{codeWord(k)}</button>)}</div>
      <button className="btn sm" disabled={busy || !draft.fields.length || draft.reason.length < 10} onClick={log}>Log request</button>
      {msg && <p className="muted">{msg}</p>}
    </Card>
    <Card title="Requests" extra={<select aria-label="status" value={status} onChange={e => setStatus(e.target.value)}><option value="">all</option>{Object.keys(TONE).map(s => <option key={s} value={s}>{codeWord(s)}</option>)}</select>}>
      <table className="tbl"><thead><tr><th>When</th><th>Authority</th><th>Account</th><th>Fields</th><th>Logged by</th><th>Approved by</th><th>Status</th><th></th></tr></thead><tbody>
        {first(items ?? [], r => (r.status === 'logged' || r.status === 'approved') && r.id).map(r => <tr key={r.id}>
          <td>{when(r.at)}</td><td>{r.authority}<div className="muted">{r.reference} · {r.basis}</div>{r.status === 'logged' || r.status === 'approved' ? <WorkLine q="lawful" id={r.id} at={r.at} label={`the request ${r.reference}`} /> : null}</td><td>{r.uid}</td><td>{r.fields.map(codeWord).join(', ')}</td><td>{r.byHandle}</td>
          <td>{r.approvedByHandle ? <>{r.approvedByHandle}<div className="muted">{when(r.approvedAt)}</div></> : '—'}{r.releasedAt ? <div className="muted">released {when(r.releasedAt)}</div> : null}</td>
          <td><Pill tone={TONE[r.status]}>{codeWord(r.status)}</Pill></td>
          <td className="row" style={{ gap: 4 }}>
            {r.status === 'logged' && <button className="btn sm" disabled={busy} onClick={() => act(r, 'approve')}>Approve (second admin)</button>}
            {r.status === 'approved' && <button className="btn sm" disabled={busy} onClick={() => act(r, 'release')}>Release</button>}
            {(r.status === 'logged' || r.status === 'approved') && <><button className="btn sm danger" disabled={busy} onClick={() => act(r, 'refuse')}>Refuse</button><button className="btn sm ghost" disabled={busy} onClick={() => act(r, 'withdraw')}>Withdraw</button></>}
          </td></tr>)}
        {items && !items.length && <tr><td colSpan={8} className="muted">No requests.</td></tr>}
      </tbody></table>
      {data && <><h4>Released for {data.id} (copy to the authority's channel; this page does not store it)</h4><pre>{JSON.stringify(data.data, null, 2)}</pre><button className="btn sm ghost" onClick={() => setData(null)}>Clear from screen</button></>}
    </Card>
  </>;
}
