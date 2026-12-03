/* R132 screen 39: Realmark plan prices, plan x length x app, over the one price book (section "trust"). A price here is a draft; publishing needs a second person (Work Pricing). */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import type { PriceRow } from './WorkPricing';

const PLANS = ['spark', 'flame', 'blaze', 'nova'], MONTHS = [1, 3, 6, 12], APPS: [string, string][] = [['glow', 'Glow'], ['hush', 'Hush'], ['both', 'Glow and Hush']];
const rs = (p?: number) => (p ? `₹${(p / 100).toLocaleString('en-IN')}` : 'not set');

export function SealPrices() {
  const { Card, Pill } = KIT;
  const [rows, setRows] = useState<PriceRow[] | null>(null); const [app, setApp] = useState('both'); const [edit, setEdit] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(async () => { try { setRows((await api<{ items: PriceRow[] }>('/admin/prices')).items.filter(i => i.section === 'trust')); } catch (e) { setMsg((e as Error).message); } }, []);
  useEffect(() => { load(); }, [load]);
  const save = async (code: string) => { setBusy(true); setMsg(null);
    try { await api(`/admin/prices/${encodeURIComponent(code)}`, { method: 'PUT', body: { price: Math.round(Number(edit[code]) * 100) } }); setEdit(e => ({ ...e, [code]: '' })); await load(); setMsg('Draft saved. A second person publishes it on Work Pricing.'); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const cell = (code: string) => { const i = rows?.find(r => r.code === code); if (!i) return '-'; const v = edit[code] ?? '';
    return <>{rs(i.price)} {i.active ? <Pill tone="mint">on sale</Pill> : null}{i.draft?.price != null ? <div className="small muted">draft {rs(i.draft.price)}</div> : null}
      <div className="row"><input aria-label={`New price for ${i.name} in rupees`} inputMode="decimal" style={{ width: 70 }} value={v} onChange={e => setEdit({ ...edit, [code]: e.target.value })} />
        <button className="btn sm ghost" disabled={busy || !(Number(v) >= 1)} onClick={() => save(code)}>Save</button></div></>; };
  const others = (rows ?? []).filter(r => !r.code.startsWith('trust.realmark.'));
  return <Card title="Seal prices">
    {msg ? <p className="small" role="status">{msg}</p> : null}
    {rows && !rows.length ? <p className="muted small">These prices aren't on this server yet.</p> : <>
      <select aria-label="Price for" value={app} onChange={e => setApp(e.target.value)}>{APPS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
      <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Plan</th>{MONTHS.map(m => <th key={m}>{m === 1 ? '1 month' : `${m} months`}</th>)}</tr></thead>
        <tbody>{PLANS.map(p => <tr key={p}><td>{p[0].toUpperCase() + p.slice(1)}</td>{MONTHS.map(m => <td key={m}>{cell(`trust.realmark.${p}.${m}m.${app}`)}</td>)}</tr>)}</tbody></table></div>
      <table className="tbl"><tbody>{others.map(r => <tr key={r.code}><td>{r.name}</td><td>{cell(r.code)}</td></tr>)}</tbody></table></>}
  </Card>;
}
