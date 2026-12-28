/* Campus Buzz (L997, features.campusBuzz OFF): the colleges people can find on Hoods. Each has e-mail domains: a person with an address on one
   joins the college's Town with a code sent there; others ask the Town's moderators. Adults only.
   Staff open each college's Town (POST /admin/campus/colleges/{id}/town): until then nobody can verify.
   GET/PUT /admin/campus/colleges. Needs content.read (view) / content.write (change); every save is kept in the history. */
import { useEffect, useState } from 'react';
import { InstitutionsCard } from './InstitutionsCard';
import { KIT } from '../App';
import { SwitchHere } from '../TurnOn';
import { api, useApi } from '../api';

type College = { id?: string; name: string; city: string; state: string; domains: string[]; town?: string };
type Row = College & { doms: string };
const EMPTY: Row = { name: '', city: '', state: '', domains: [], doms: '' };

export function CampusCollegesPage() {
  const { Gate, Card } = KIT;
  const r = useApi<{ items: College[] }>('/admin/campus/colleges');
  const [items, setItems] = useState<Row[]>([]); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { if (r.data) setItems(r.data.items.map(c => ({ ...c, doms: c.domains.join(', ') }))); }, [r.data]);
  const set = (i: number, k: keyof Row, v: string) => setItems(x => x.map((c, j) => (j === i ? { ...c, [k]: v } : c)));
  const save = async () => {
    const body = items.map(({ doms, town: _t, ...c }) => ({ ...c, domains: doms.split(/[\s,]+/).map(d => d.trim().replace(/^@/, '')).filter(Boolean) }));
    if (body.some(c => c.name.trim().length < 2 || !c.domains.length)) return setMsg('Each college needs a name and at least one e-mail domain');
    setBusy(true); setMsg(null);
    try { await api('/admin/campus/colleges', { method: 'PUT', body: { items: body } }); setMsg('Saved successfully.'); r.reload(); } catch (e: any) { setMsg(e?.message ?? 'Not saved'); } finally { setBusy(false); }
  };
  const openTown = async (id: string) => {      // the official Town: owned by you (the acting staff member); name moderators through the Town's roles
    setBusy(true); setMsg(null);
    try { await api(`/admin/campus/colleges/${id}/town`, { method: 'POST' }); setMsg('The campus Town is open'); r.reload(); } catch (e: any) { setMsg(e?.message ?? 'Not opened'); } finally { setBusy(false); }
  };
  return <><Card title="Campus colleges"> <SwitchHere k={'campusBuzz'} />
    <Gate rs={[r]}>{() => <>
      <table><thead><tr><th>College</th><th>City</th><th>State</th><th>E-mail domains</th><th>Town</th><th /></tr></thead><tbody>
        {!items.length ? <tr><td colSpan={99} className="muted">No colleges yet. Add one with the button below.</td></tr> : null}
        {items.map((c, i) => <tr key={c.id ?? `new${i}`}>
          <td><input aria-label="College name" value={c.name} maxLength={80} onChange={e => set(i, 'name', e.target.value)} /></td>
          <td><input aria-label="City" value={c.city} maxLength={60} onChange={e => set(i, 'city', e.target.value)} /></td>
          <td><input aria-label="State" value={c.state} maxLength={60} onChange={e => set(i, 'state', e.target.value)} /></td>
          <td><input aria-label="E-mail domains" value={c.doms} placeholder="college.ac.in" onChange={e => set(i, 'doms', e.target.value)} /></td>
          <td className="small muted">{c.town ?? (c.id ? <button className="btn sm" disabled={busy} onClick={() => openTown(c.id!)}>Open campus Town</button> : 'save first')}</td>
          <td><button className="btn sm ghost" onClick={() => setItems(x => x.filter((_, j) => j !== i))}>Remove</button></td>
        </tr>)}
      </tbody></table>
      <div className="row" style={{ gap: 8, marginTop: 8 }}>
        <button className="btn sm ghost" disabled={items.length >= 500} onClick={() => setItems(x => [...x, { ...EMPTY }])}>Add a college</button>
        <button className="btn ink" disabled={busy} onClick={save}>{busy ? 'Saving…' : 'Save'}</button>
      </div>
      {msg && <p className="note">{msg}</p>}
    </>}</Gate>
  </Card><InstitutionsCard changed={r.reload} /></>;
}
