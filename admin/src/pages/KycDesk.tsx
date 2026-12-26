/* Payout identity checks (KYC) (#86 KYC-UI): finance staff verify or reject creator payout details (GET/POST /admin/kyc, settings
   /admin/kyc/settings). Sensitive values arrive masked from the server; nothing here can reveal them. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { named, PaperHistory } from '../PaperHistory';
import { codeWord } from '../plainWords';
import { WorkLine, useUrgentFirst } from './WorkMeta';

type Row = { creatorId: string; handle: string; status: 'pending' | 'verified' | 'rejected'; legalName: string; pan: string;
  bank: { account: string; ifsc: string } | null; vpa: string | null; note: string; at: number; reviewedAt: number | null };
const when = (t?: number | null) => (t ? new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata',  day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '—');

export function KycDesk() {
  const { Card, Pill, Toggle } = KIT; const first = useUrgentFirst('kyc');
  const [status, setStatus] = useState<'pending' | 'verified' | 'rejected'>('pending');
  const list = useApi<Row[]>(`/admin/kyc?status=${status}`); const settings = useApi<{ required: boolean }>('/admin/kyc/settings');
  const [notes, setNotes] = useState<Record<string, string>>({}); const [busy, setBusy] = useState<string | null>(null); const [msg, setMsg] = useState<string | null>(null);
  const decide = async (r: Row, s: 'verified' | 'rejected') => {
    if (!await named()) { setMsg('Not decided: write your name first.'); return; }
    setBusy(r.creatorId); setMsg(null);
    try { await api(`/admin/kyc/${r.creatorId}`, { method: 'POST', body: { status: s, note: notes[r.creatorId] ?? '' } }); setMsg(`${r.handle}: ${s}`); list.reload(); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(null); }
  };
  const setRequired = async (v: boolean) => { try { await api('/admin/kyc/settings', { method: 'PUT', body: { required: v } }); settings.reload(); } catch (e) { setMsg((e as Error).message); } };
  return (
    <div className="grid">
      <Card title="KYC required for payouts" extra={settings.data ? <Toggle label="KYC required" on={settings.data.required} onClick={() => setRequired(!settings.data!.required)} /> : null}>
        <p className="muted small">When on (recommended), a creator can't request a cashout until their payout details are verified, and nothing is sent to an unverified account.</p>
      </Card>
      <Card title="Payout details" extra={<div className="row">{(['pending', 'verified', 'rejected'] as const).map(s => <button key={s} className={'btn sm ' + (status === s ? 'prism' : 'ghost')} aria-pressed={status === s} onClick={() => setStatus(s)}>{codeWord(s)}</button>)}</div>}>
        {msg ? <p className="small">{msg}</p> : null}
        {list.error ? <Off r={list} /> : list.loading && !list.data ? <p className="muted">Loading…</p> : !list.data?.length ? <p className="muted">Nothing {status}.</p> : (
          <table className="mt"><thead><tr><th>Creator</th><th>Legal name</th><th>PAN</th><th>Pay to</th><th>Submitted</th><th>Status</th><th /></tr></thead>
            <tbody>{first(list.data, r => r.status === 'pending' && r.creatorId).map(r => (
              <tr key={r.creatorId}>
                <td><b>{r.handle}</b>{r.status === 'pending' ? <WorkLine q="kyc" id={r.creatorId} at={r.at} label={`the payout details of ${r.handle}`} /> : null}</td><td>{r.legalName}</td><td><code>{r.pan}</code></td>
                <td>{r.bank ? <span>Bank <code>{r.bank.account}</code> · {r.bank.ifsc}</span> : null}{r.bank && r.vpa ? <br /> : null}{r.vpa ? <span>UPI <code>{r.vpa}</code></span> : null}</td>
                <td className="small">{when(r.at)}</td>
                <td><Pill tone={r.status === 'verified' ? 'green' : r.status === 'rejected' ? 'red' : 'amber'}>{r.status}</Pill>{r.note ? <div className="small muted">{r.note}</div> : null}</td>
                <td>{r.status === 'pending' ? (
                  <div className="row" style={{ gap: 6, alignItems: 'center' }}>
                    <input aria-label={`Note for ${r.handle}`} placeholder="Note (needed to reject)" value={notes[r.creatorId] ?? ''} onChange={e => setNotes(n => ({ ...n, [r.creatorId]: e.target.value }))} style={{ minWidth: 180 }} />
                    <button className="btn sm prism" disabled={busy === r.creatorId} onClick={() => decide(r, 'verified')}>Verify</button>
                    <button className="btn sm ghost" disabled={busy === r.creatorId || (notes[r.creatorId] ?? '').trim().length < 3} onClick={() => decide(r, 'rejected')}>Reject</button>
                  </div>) : <span className="small muted">by staff · {when(r.reviewedAt)}</span>}</td>
              </tr>))}</tbody></table>)}
        <p className="muted small">PAN, account numbers and UPI ids are stored encrypted and only ever shown masked. Every decision is kept below. PAN is needed, and a bank account or a UPI id.</p>
      </Card>
      <PaperHistory />
    </div>
  );
}
