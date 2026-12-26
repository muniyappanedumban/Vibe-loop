/* What share of each payment a creator keeps (routes_ledger.py, /admin/commission). A payment keeps the rule that priced it, so rules never start in the past. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { istToMs } from '../schedules';
import { codeWord } from '../plainWords';

type Rule = { id: string; scope: string; product: string; subjectId: string | null; creatorSharePct: number; platformSharePct: number; effectiveFrom: number; effectiveTo: number | null; active: boolean; note: string; createdBy: string };
const SCOPES = [['product', 'Everybody, one kind of payment'], ['global', 'Everybody, every payment'], ['creator', 'One creator'], ['campaign', 'One campaign']] as const;
const PRODUCTS = ['tip', 'membership', 'gift', 'digital', 'subscription', 'campaign', 'any'];
const when = (t: number | null) => (t ? new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : 'no end');
const NEW = { scope: 'product', product: 'tip', who: '', pct: '', from: '', to: '', note: '' };

export function Commission() {
  const { Card, Pill } = KIT; const [all, setAll] = useState(false); const r = useApi<Rule[]>(`/admin/commission/rules?active=${!all}`); const [f, setF] = useState(NEW); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const run = async (path: string, body: unknown, ok: string) => { setBusy(true); setMsg(''); try { await api(path, { method: 'POST', body }); setMsg(ok); return true; } catch (e) { setMsg((e as Error).message); return false; } finally { setBusy(false); r.reload(); } };
  const one = f.scope === 'creator' || f.scope === 'campaign'; const pct = Number(f.pct); const ok = f.pct.trim() !== '' && pct >= 0 && pct <= 100 && (!one || f.who.trim()) && (f.scope !== 'product' || f.product !== 'any');
  const add = async () => { if (await run('/admin/commission/rules', { scope: f.scope, product: f.scope === 'global' ? 'any' : f.product, subjectId: one ? f.who.trim() : null, creatorSharePct: pct, effectiveFrom: istToMs(f.from), effectiveTo: istToMs(f.to), note: f.note.trim() }, 'Saved successfully.')) setF(NEW); };
  return <div className="grid">
    <Card title="New rule"><p className="note">Without an end, the new rule replaces the old one from its start. With an end, it is a temporary rate. When approvals are on, it waits for a second person.</p>
      <div className="row" style={{ flexWrap: 'wrap' }}><select aria-label="For whom" value={f.scope} onChange={e => setF({ ...f, scope: e.target.value })}>{SCOPES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
        {f.scope !== 'global' ? <select aria-label="Kind of payment" value={f.product} onChange={e => setF({ ...f, product: e.target.value })}>{PRODUCTS.filter(p => p !== 'any' || one).map(p => <option key={p} value={p}>{codeWord(p)}</option>)}</select> : null}
        {one ? <input aria-label={`Id of the ${f.scope}`} placeholder={`Id of the ${f.scope}`} maxLength={40} value={f.who} onChange={e => setF({ ...f, who: e.target.value })} /> : null}
        <label className="small">Creator keeps (%) <input type="number" min={0} max={100} step="0.01" value={f.pct} onChange={e => setF({ ...f, pct: e.target.value })} /></label>
        <label className="small">From (India time) <input type="datetime-local" value={f.from} onChange={e => setF({ ...f, from: e.target.value })} /></label><label className="small">Until <input type="datetime-local" value={f.to} onChange={e => setF({ ...f, to: e.target.value })} /></label>
        <input aria-label="Note" placeholder="Note" maxLength={200} value={f.note} onChange={e => setF({ ...f, note: e.target.value })} /><button className="btn sm" disabled={busy || !ok} onClick={add}>Save rule</button></div>{msg ? <p className="small" role="status">{msg}</p> : null}</Card>
    <Card title="Rules" extra={<label className="small"><input type="checkbox" checked={all} onChange={e => setAll(e.target.checked)} /> Also ended and planned ones</label>}>
      {r.error ? <Off r={r} /> : !r.data ? <p className="muted">Loading…</p> : !r.data.length ? <><p className="muted">No rules yet.</p>{!all ? <button className="btn sm ghost" disabled={busy} onClick={() => run('/admin/commission/defaults', {}, 'Saved successfully.')}>Use the proposed launch rates</button> : null}</>
        : <div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>For</th><th>Creator keeps</th><th>LoopVib keeps</th><th>When</th><th>Note</th><th></th></tr></thead><tbody>{r.data.map(x => <tr key={x.id}><td>{codeWord(x.scope)} {x.product} {x.subjectId ? <code>{x.subjectId}</code> : null}</td><td>{x.creatorSharePct}%</td><td>{x.platformSharePct}%</td>
          <td>{when(x.effectiveFrom)} to {when(x.effectiveTo)} {x.active ? <Pill tone="mint">in use</Pill> : null}</td><td className="small">{x.note} ({x.createdBy})</td>
          <td>{x.active || x.effectiveFrom > Date.now() ? <button className="btn sm ghost" disabled={busy} onClick={() => run(`/admin/commission/rules/${encodeURIComponent(x.id)}/end`, undefined, 'Ended')}>End now</button> : null}</td></tr>)}</tbody></table></div>}</Card>
  </div>;
}
