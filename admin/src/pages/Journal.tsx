/* The books: every double entry, newest first, with the balance and the check on demand (both read the whole book, so never by themselves).
   GET /admin/journal|accounts|trial-balance|integrity (finance.read); POST …/{id}/reverse, …/backfill (finance.write, kept in the history). */
import { ask, sure } from '../Ask';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { codeWord } from '../plainWords';

type Line = { account: string; party: string | null; debit: number; credit: number };
type Entry = { id: string; kind: string; ref: string; memo: string; currency: string; reversesId: string | null; testMode: boolean; by: string; at: number; lines: Line[] };
type Balance = { rows: { account: string; type: string; debit: number; credit: number }[]; totalDebit: number; totalCredit: number; balanced: boolean };
const money = (p: number, cur = 'INR') => p ? (p / 100).toLocaleString('en-IN', { style: 'currency', currency: cur }) : '';
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: '2-digit', hour: '2-digit', minute: '2-digit' });
const word = (s: string) => s.replace(/_/g, ' ');

export function Journal() {
  const { Card, Gate, Pill } = KIT;
  const [account, setAccount] = useState(''); const [q, setQ] = useState(''); const [by, setBy] = useState<'ref' | 'party'>('ref');
  const [at, setAt] = useState<string[]>([]);   // where each older page starts; the last one is shown
  const accounts = useApi<{ account: string }[]>('/admin/journal/accounts');
  const find = new URLSearchParams({ ...(account && { account }), ...(q.trim() && { [by]: q.trim() }) }).toString();
  const list = useApi<{ items: Entry[]; next: number | null }>(`/admin/journal?${find}${at.length ? `&${at[at.length - 1]}` : ''}`);
  const me = useApi<{ perms: string[] }>('/admin/me/permissions'); const can = !!me.data?.perms.includes('finance.write');
  const [bal, setBal] = useState<Balance | null>(null); const [issues, setIssues] = useState<{ detail: string }[] | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const go = async (fn: () => Promise<string>) => { setBusy(true); setMsg(''); try { setMsg(await fn()); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const reverse = async (e: Entry) => { const reason = await ask('This adds the opposite entry to the books. It moves no money and changes no order or payout. Why? (5 characters or more)'); if (reason === null) return;
    void go(async () => { await api(`/admin/journal/${encodeURIComponent(e.id)}/reverse`, { method: 'POST', body: { reason: reason.trim() } }); list.reload(); return 'Reversed'; }); };
  const fill = async () => { if (!await sure('Add entries for older payments that are missing from the books? What is there already is not added twice.')) return;
    void go(async () => { const r = await api<Record<string, number>>('/admin/journal/backfill', { method: 'POST' }); list.reload(); return `Added ${Object.values(r).reduce((a, n) => a + n, 0)} entries`; }); };
  const last = list.data?.items[list.data.items.length - 1];
  return <Card title="Books (journal)" extra={<div className="row">
    <button className="btn sm ghost" disabled={busy} onClick={() => go(async () => { setBal(await api<Balance>('/admin/journal/trial-balance')); return ''; })}>Balance</button>
    <button className="btn sm ghost" disabled={busy} onClick={() => go(async () => { setIssues((await api<{ issues: { detail: string }[] }>('/admin/journal/integrity')).issues); return ''; })}>Check the books</button>
    {can ? <button className="btn sm ghost" disabled={busy} onClick={fill}>Add missing entries</button> : null}</div>}>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    {issues ? issues.length ? <div className="errbox" role="status">{issues.slice(0, 50).map((x, i) => <div key={i}>{x.detail}</div>)}</div> : <p className="small" role="status">The books are right.</p> : null}
    {bal ? <table><thead><tr><th>Account</th><th className="num">Debit</th><th className="num">Credit</th></tr></thead><tbody>{bal.rows.map(b => <tr key={b.account}><td>{word(b.account)} <small className="muted">{codeWord(b.type)}</small></td><td className="num">{money(b.debit)}</td><td className="num">{money(b.credit)}</td></tr>)}
      <tr><td><b>Total</b> <Pill tone={bal.balanced ? 'mint' : 'red'}>{bal.balanced ? 'balanced' : 'NOT balanced'}</Pill></td><td className="num">{money(bal.totalDebit)}</td><td className="num">{money(bal.totalCredit)}</td></tr></tbody></table> : null}
    <div className="row mt"><select aria-label="Account" value={account} onChange={e => { setAccount(e.target.value); setAt([]); }}><option value="">Every account</option>{(accounts.data ?? []).map(a => <option key={a.account} value={a.account}>{word(a.account)}</option>)}</select>
      <select aria-label="Search by" value={by} onChange={e => { setBy(e.target.value as 'ref' | 'party'); setAt([]); }}><option value="ref">Order, refund or payout id</option><option value="party">Person id</option></select>
      <input aria-label="Id" placeholder="Whole id" value={q} maxLength={80} onChange={e => { setQ(e.target.value); setAt([]); }} /></div>
    <Gate rs={[list]}>{() => <>{list.data!.items.length ? <table className="mt"><thead><tr><th>Entry</th><th>Lines</th><th className="num">Debit</th><th className="num">Credit</th><th /></tr></thead><tbody>{list.data!.items.map(e => <tr key={e.id}>
      <td><b>{word(e.kind)}</b> {e.testMode ? <Pill tone="amber">test</Pill> : null}<br /><small className="muted">{when(e.at)} · {e.by}{e.ref ? ` · ${e.ref}` : ''}{e.memo ? ` · ${e.memo}` : ''}</small></td>
      <td className="small">{e.lines.map((l, i) => <div key={i}>{word(l.account)}{l.party ? ` · ${l.party}` : ''}</div>)}</td>
      <td className="num small">{e.lines.map((l, i) => <div key={i}>{money(l.debit, e.currency) || ' '}</div>)}</td><td className="num small">{e.lines.map((l, i) => <div key={i}>{money(l.credit, e.currency) || ' '}</div>)}</td>
      <td className="r">{can && !e.reversesId ? <button className="btn sm ghost" disabled={busy} onClick={() => reverse(e)}>Reverse</button> : null}</td></tr>)}</tbody></table> : <p className="muted">No entries found.</p>}
      <div className="row mt">{at.length ? <button className="btn sm ghost" onClick={() => setAt(at.slice(0, -1))}>Newer</button> : null}
        {list.data!.next && last ? <button className="btn sm ghost" onClick={() => setAt([...at, `before=${last.at}&beforeId=${encodeURIComponent(last.id)}`])}>Older</button> : null}</div></>}</Gate>
  </Card>;
}
