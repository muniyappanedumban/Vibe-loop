/* Figures of our own other apps on the Finance Centre (backend/app/brand_figures.py; switch brandFigures, OFF, right finance.write). Typed by staff or loaded from a file; nothing is read from those apps.
   What nobody wrote shows as a dash, never as 0. A file is checked first and written only with a second press. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { ask } from '../Ask';
import { toPaise } from '../enterpriseDesk';
import { rupees, todayIST } from '../financeHome';

type Head = { brands: Record<string, string>; money: Record<string, string>; counts: Record<string, string> };
type Months = { words: string; items: { month: string; values: Record<string, { n: number; by: string; at: number }> }[] };
/** What was typed, as the server wants it: only what is new; an emptied box takes the number out; undefined = a box can't be read. */
export function toSend(typed: Record<string, string>, now: Record<string, { n: number }>, money: string[]): Record<string, number | null> | undefined {
  const out: Record<string, number | null> = {};
  for (const [k, raw] of Object.entries(typed)) { const t = raw.trim();
    if (!t) { if (now[k]) out[k] = null; continue; }
    const n = money.includes(k) ? toPaise(t) : /^\d{1,12}$/.test(t) ? Number(t) : null; if (n === null) return undefined;
    if (now[k]?.n !== n) out[k] = n; }
  return out;
}
const why = async () => { const r = (await ask('Why? (kept in the audit log)'))?.trim(); return r && r.length >= 3 ? r.slice(0, 300) : null; };

export function BrandFigures() {
  const { Card } = KIT; const p = useApi<{ role: string; perms: string[] }>('/admin/me/permissions').data; const may = !!p?.perms.includes('finance.write'); const h = useApi<Head>(may ? '/admin/brand-figures' : null); const [brand, setBrand] = useState('');
  if (!may) return null; const title = 'Figures of our other apps';
  if (h.error) return <Card title={title}><p className="muted small">{/not available|not found/i.test(h.error) ? `Off. Turn on “${title}” in Switches.` : h.error}</p></Card>;
  if (!h.data) return <Card title={title}><p className="muted">Loading…</p></Card>; const keys = Object.keys(h.data.brands); const b = brand || keys[0];
  return <Card title={title} extra={keys.length ? <select aria-label="App" value={b} onChange={e => setBrand(e.target.value)}>{keys.map(k => <option key={k} value={k}>{h.data!.brands[k]}</option>)}</select> : null}>{b ? <App key={b} b={b} h={h.data} owner={p?.role === 'owner'} /> : <p className="muted">No app is open to you. The owner can add you.</p>}</Card>;
}

function App({ b, h, owner }: { b: string; h: Head; owner: boolean }) {
  const r = useApi<Months>(`/admin/brand-figures?brand=${b}&months=12`); const names = { ...h.money, ...h.counts }, money = Object.keys(h.money); const last = todayIST().slice(0, 7);
  const [month, setMonth] = useState(last), [typed, setTyped] = useState<Record<string, string>>({}), [msg, setMsg] = useState(''), [busy, setBusy] = useState(false), [file, setFile] = useState<{ csv: string; months: Record<string, string[]> } | null>(null);
  const now = r.data?.items.find(x => x.month === month)?.values ?? {}; const send = toSend(typed, now, money); const show = (k: string, n: number) => (money.includes(k) ? rupees(n) : n.toLocaleString('en-IN'));
  const run = async (fn: () => Promise<unknown>, done: string) => { setBusy(true); try { await fn(); setMsg(done); r.reload(); return true; } catch (e) { setMsg((e as Error).message); return false; } finally { setBusy(false); } };
  const save = async () => { const reason = await why(); if (reason && await run(() => api('/admin/brand-figures', { method: 'PUT', body: { brand: b, month, values: send, reason } }), 'Saved successfully.')) setTyped({}); };
  const check = async (f?: File) => { setFile(null); if (!f) return; const csv = await f.text(); await run(async () => setFile({ csv, months: (await api<{ months: Record<string, string[]> }>('/admin/brand-figures/load', { method: 'POST', body: { brand: b, csv, reason: 'check only', check: true } })).months }), 'Read, not written yet'); };
  const write = async () => { const reason = await why(); if (reason && await run(() => api('/admin/brand-figures/load', { method: 'POST', body: { brand: b, csv: file!.csv, reason, check: false } }), 'Written')) setFile(null); };
  return <div className="grid"><p className="muted small">{r.data?.words ?? ''}</p>{msg ? <p className="small" role="status">{msg}</p> : null}
    <div className="row wrap"><label className="small">Month <input type="month" max={last} value={month} onChange={e => { setMonth(e.target.value); setTyped({}); }} /></label>{Object.entries(names).map(([k, n]) => <label key={k} className="small">{n}{money.includes(k) ? ', ₹' : ''} <input inputMode="decimal" style={{ width: 130 }} value={typed[k] ?? (now[k] ? String(money.includes(k) ? now[k].n / 100 : now[k].n) : '')} onChange={e => setTyped({ ...typed, [k]: e.target.value })} /></label>)}
      <button className="btn sm prism" disabled={busy || !month || !send || !Object.keys(send).length} onClick={save}>Save the month</button></div>
    {send === undefined ? <p className="small" role="alert">One number can’t be read. Use 1200 or 1200.50; counts are whole numbers.</p> : null}
    <div className="row wrap"><label className="small">Load a file <input type="file" accept=".csv,text/csv" disabled={busy} onChange={e => { void check(e.target.files?.[0]); e.target.value = ''; }} /></label><a className="btn sm ghost" download={`${b}.csv`} href={`data:text/csv,${encodeURIComponent(['month', ...Object.keys(names)].join(',') + '\n')}`}>An empty file to fill in</a><span className="muted small">In the file, money is in paise: ₹1 is 100.</span></div>
    {file ? <div className="note"><p className="small">This would be written:</p>{Object.entries(file.months).map(([m, ks]) => <p key={m} className="small"><b>{m}</b>: {ks.map(k => names[k] ?? k).join(', ') || 'nothing'}</p>)}<div className="row"><button className="btn sm prism" disabled={busy} onClick={write}>Write these months</button><button className="btn sm ghost" onClick={() => setFile(null)}>Don’t write</button></div></div> : null}
    {r.error ? <p className="muted">{r.error}</p> : !r.data ? <p className="muted">Loading…</p> : !r.data.items.length ? <p className="muted">Nothing is written yet.</p> : <div style={{ overflowX: 'auto' }}><table><thead><tr><th>Month</th>{Object.entries(names).map(([k, n]) => <th key={k} className="r">{n}</th>)}</tr></thead><tbody>{r.data.items.map(x => <tr key={x.month}><td style={{ whiteSpace: 'nowrap' }}>{x.month}</td>{Object.keys(names).map(k => <td key={k} className="r num" title={x.values[k] ? `${x.values[k].by}, ${new Date(x.values[k].at).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata' })}` : undefined}>{x.values[k] ? show(k, x.values[k].n) : '–'}</td>)}</tr>)}</tbody></table></div>}
    {owner ? <Who b={b} /> : null}</div>;
}

function Who({ b }: { b: string }) {
  const r = useApi<{ handles: string[] }>(`/admin/brand-figures/people?brand=${b}`); const [t, setT] = useState<string | null>(null), [msg, setMsg] = useState(''); const was = r.data?.handles.join(', ') ?? '';
  const save = async () => { const reason = await why(); if (!reason) return; try { await api('/admin/brand-figures/people', { method: 'PUT', body: { brand: b, handles: (t ?? was).split(',').map(x => x.trim()).filter(Boolean), reason } }); setMsg('Saved successfully.'); setT(null); r.reload(); } catch (e) { setMsg((e as Error).message); } };
  return <div className="row wrap"><label className="small">Staff who may see and write this app <input placeholder="@ID, with commas" value={t ?? was} onChange={e => setT(e.target.value)} /></label><button className="btn sm ghost" disabled={!r.data || t === null || t === was} onClick={save}>Save</button>{msg ? <span className="small" role="status">{msg}</span> : null}</div>;
}
