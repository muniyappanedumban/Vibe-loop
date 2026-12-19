/* R132 screen 65 (R129): certificates per profession. People see only their own profession's rows. Each certificate is Needed, Optional or Off;
   GST and Udyam can never be Needed. A profession is switched off, never deleted. Server: vibeloop8 /admin/trust/rules (read trust_docs, write config). */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, ApprovalPending } from '../api';
import { ITEMS, itemName, levelsFor, mergeEdit, professionId, type Level, type Profession, type Professions } from '../professionRules';

const read = async () => (await api<{ professions?: Professions }>('/admin/trust/rules')).professions ?? {};
const LEVEL: Record<Level, string> = { needed: 'Needed', optional: 'Optional', off: 'Off' };

export function ProfessionCertificates() {
  const { Card, Pill, Toggle } = KIT;
  const [all, setAll] = useState<Professions | null>(null); const [edit, setEdit] = useState<Professions>({});
  const [msg, setMsg] = useState<string | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [name, setName] = useState('');
  const load = useCallback(async () => { try { setAll(await read()); setErr(null); } catch (e) { setErr((e as Error).message); } }, []);
  useEffect(() => { load(); }, [load]);
  const drop = (id: string) => setEdit(({ [id]: _, ...rest }) => rest);
  const save = async (id: string) => { setBusy(true); setMsg(null);
    try { const m = mergeEdit(await read(), all ?? {}, id, edit[id]);
      if (!m.professions) { drop(id); await load(); setMsg('Someone else changed this profession meanwhile. It is reloaded: make your change again.'); return; }
      let waits = false; try { await api('/admin/trust/rules', { method: 'PUT', body: { professions: m.professions } }); } catch (e) { if (!(e instanceof ApprovalPending)) throw e; waits = true; }
      drop(id); await load(); setMsg(waits ? 'Saved. What is now Needed waits for a second person on Approvals.' : 'Saved successfully.');
    } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const add = () => { const id = professionId(name); if (!id) { setMsg('Use a name that starts with a letter and has at least 2 characters'); return; }
    if (all?.[id] || edit[id]) { setMsg('That profession is already in the list'); return; }
    setEdit({ ...edit, [id]: { label: name.trim().slice(0, 60), enabled: false, items: {} } }); setName(''); setMsg(null); };
  if (err) return <Card title="Certificates by profession"><p className="small">{err}</p><p className="muted small">Trust & Seals may be off, or you may not have the Trust documents permission.</p><button className="btn sm" onClick={load}>Try again</button></Card>;
  if (!all) return <p className="loading">Loading…</p>;
  const rows = Object.entries({ ...all, ...edit });
  return <div className="grid">
    {msg ? <p className="small" role="status">{msg}</p> : null}
    <Card title="Certificates by profession">
      <p className="muted small">People see only the rows of the profession they chose. GST and Udyam can never be Needed. A new profession starts off. When something becomes Needed, people of that profession are told, and it counts 7 days later.</p>
      <div className="row"><input aria-label="New profession" placeholder="New profession, e.g. Doctor" maxLength={60} value={name} onChange={e => setName(e.target.value)} /><button className="btn sm" disabled={!name.trim()} onClick={add}>Add profession</button></div>
      {!rows.length ? <p className="muted small">No professions yet.</p> : null}
    </Card>
    {rows.map(([id, p]) => { const dirty = id in edit; const set = (n: Partial<Profession>) => setEdit({ ...edit, [id]: { ...p, ...n } });
      return <Card key={id} title={p.label} extra={<div className="row">{dirty ? <Pill tone="amber">not saved</Pill> : null}<Toggle label={`${p.label} on`} on={p.enabled} onClick={() => set({ enabled: !p.enabled })} /></div>}>
        <table className="tbl"><thead><tr><th>Certificate or document</th><th>Rule</th></tr></thead><tbody>
          {Object.entries(p.items).map(([k, v]) => <tr key={k}><td>{itemName(k)}{v === 'needed' && (p.from?.[k] ?? 0) > Date.now() ? <div className="small muted">Needed from {new Date(p.from![k]).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'long' })}</div> : null}</td><td><select aria-label={`${p.label}: ${itemName(k)}`} value={v} onChange={e => set({ items: { ...p.items, [k]: e.target.value as Level } })}>
            {levelsFor(k).map(l => <option key={l} value={l}>{LEVEL[l]}</option>)}</select></td></tr>)}
          {!Object.keys(p.items).length ? <tr><td colSpan={2} className="muted small">Nothing is asked for yet.</td></tr> : null}
        </tbody></table>
        <div className="row"><select aria-label={`Add a certificate for ${p.label}`} value="" onChange={e => e.target.value && set({ items: { ...p.items, [e.target.value]: 'optional' } })}><option value="">Add a certificate…</option>
          {ITEMS.filter(([k]) => !(k in p.items)).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
          <button className="btn sm prism" disabled={!dirty || busy} onClick={() => save(id)}>Save</button>{dirty ? <button className="btn sm ghost" disabled={busy} onClick={() => drop(id)}>Undo</button> : null}</div>
      </Card>; })}
  </div>;
}
