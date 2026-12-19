/* R132 screen 58: what a membership may cost, for creators of one profession. GET /admin/trust/rules (the professions), GET/PUT /admin/prices/ranges/member.<profession>
   (a second person approves). Never wider than the limits for everybody. */
import { useState } from 'react';
import { KIT } from '../App';
import { With } from './SmallCards';
import { ApprovalPending, api, useApi } from '../api';
import { paise } from '../tierLimits';

type Range = { min: number; max: number };
export const ProfessionPrices = () => <With perm="trust_docs.read"><With perm="pricing.read"><Prices /></With></With>;      // the server asks for both
function Prices() {
  const { Card, Gate } = KIT; const prof = useApi<{ professions?: Record<string, { label: string; enabled: boolean }> }>('/admin/trust/rules'); const ranges = useApi<Record<string, Range>>('/admin/prices/ranges');
  const me = useApi<{ perms: string[] }>('/admin/me/permissions'); const can = !!me.data?.perms.includes('pricing.approve');
  const [edit, setEdit] = useState<{ id: string; low: string; high: string } | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const want = edit && paise(edit.low, edit.high);
  const save = async () => { if (!edit || !want) return; setBusy(true); setMsg('');
    try { await api(`/admin/prices/ranges/member.${edit.id}`, { method: 'PUT', body: { min: want.tierMin, max: want.tierMax, note: 'Membership price by profession' } }); setMsg('Saved successfully.'); setEdit(null); ranges.reload(); }
    catch (e) { if (e instanceof ApprovalPending) { setEdit(null); setMsg(`${e.message} Nothing has changed yet.`); } else setMsg(e instanceof Error ? e.message : String(e)); } finally { setBusy(false); } };
  return <Card title="Membership prices by profession"><p className="note">Without limits of its own, a profession has the limits for everybody.</p>{msg ? <p className="small" role="status">{msg}</p> : null}
    <Gate rs={[prof, ranges]}>{() => { const list = Object.entries(prof.data!.professions ?? {}); return !list.length ? <p className="empty">No professions yet. Add them under Trust.</p> : <table><thead><tr><th>Profession</th><th className="num">Lowest</th><th className="num">Highest</th><th /></tr></thead><tbody>
      {list.map(([id, p]) => { const r = ranges.data![`member.${id}`]; const on = edit?.id === id; const box = (k: 'low' | 'high', label: string) => <input aria-label={`${label} price in rupees for ${p.label}`} inputMode="decimal" style={{ width: 100 }} value={edit![k]} onChange={e => setEdit({ ...edit!, [k]: e.target.value })} />;
        return <tr key={id}><td>{p.label}{p.enabled ? '' : ' (off)'}</td><td className="num">{on ? box('low', 'Lowest') : r ? `₹${(r.min / 100).toLocaleString('en-IN')}` : 'As everybody'}</td><td className="num">{on ? box('high', 'Highest') : r ? `₹${(r.max / 100).toLocaleString('en-IN')}` : 'As everybody'}</td>
          <td className="r">{!can ? null : on ? <div className="row"><button className="btn sm" disabled={busy || !want} onClick={save}>Save</button><button className="btn sm ghost" onClick={() => setEdit(null)}>Back</button></div>
            : <button className="btn sm ghost" aria-label={`Change the limits for ${p.label}`} onClick={() => { setMsg(''); setEdit({ id, low: r ? String(r.min / 100) : '', high: r ? String(r.max / 100) : '' }); }}>Change</button>}</td></tr>; })}</tbody></table>; }}</Gate></Card>;
}
