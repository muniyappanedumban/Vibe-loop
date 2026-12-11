/* R168 VibeGovern, the admin side of the ONE settings registry (backend/app/admin_settings_registry.py over settings_registry.py).
   GET /admin/settings-registry · PUT {rules, was, reason} (a privacy, safety or money row waits for a second person: 202)
   POST /admin/settings-registry/rollback/{version} · GET /admin/settings-registry/{id}/choices (counts only, small groups folded). */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

type Rule = { enabled?: boolean; default?: unknown; userOverride?: boolean };
type Row = { id: string; section: string; name: string; kind: string; default: unknown; allowed: string[] | null; high: boolean; rule: Rule };
type Doc = { version: number; sections: { id: string; name: string }[]; rows: Row[]; versions: { version: number; at: number; by: string; reason: string }[] };
const PATH = '/admin/settings-registry';
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' });
const shown = (v: unknown) => (v === undefined ? 'as built' : v === true ? 'on' : v === false ? 'off' : String(v));

export function SettingsRegistry() {
  const { Card } = KIT;
  const [d, setD] = useState<Doc | null>(null); const [rules, setRules] = useState<Record<string, Rule>>({}); const [sec, setSec] = useState('');
  const [reason, setReason] = useState(''); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const [counts, setCounts] = useState<{ id: string; counts: Record<string, number> | null; why?: string } | null>(null);
  const load = useCallback(async () => {
    try { const x = await api<Doc>(PATH); setD(x); setRules(Object.fromEntries(x.rows.filter(r => Object.keys(r.rule).length).map(r => [r.id, r.rule]))); setSec(s => s || x.sections[0]?.id || ''); }
    catch (e) { setMsg((e as Error).message); }
  }, []);
  useEffect(() => { load(); }, [load]);
  if (!d) return <Card title="Settings registry">{msg || 'Loading…'}</Card>;

  const set = (id: string, k: keyof Rule, v: unknown) => setRules(r => { const x = { ...(r[id] ?? {}), [k]: v }; if (v === undefined) delete x[k]; const out = { ...r, [id]: x }; if (!Object.keys(x).length) delete out[id]; return out; });
  const changed = JSON.stringify(rules) !== JSON.stringify(Object.fromEntries(d.rows.filter(r => Object.keys(r.rule).length).map(r => [r.id, r.rule])));
  const run = async (f: () => Promise<{ approvalRequired?: boolean; version?: number }>) => {
    setBusy(true); setMsg('');
    try { const r = await f(); setMsg(r?.approvalRequired ? 'Sent for approval: a privacy, safety or money setting needs a second person.' : `Saved as version ${r?.version}.`); setReason(''); await load(); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  const save = () => run(() => api(PATH, { method: 'PUT', body: { rules, was: d.version, reason: reason.trim() } }));
  const back = (v: number) => run(() => api(`${PATH}/rollback/${v}`, { method: 'POST', body: { was: d.version, reason: reason.trim() } }));
  const look = async (id: string) => { try { setCounts(await api(`${PATH}/${encodeURIComponent(id)}/choices`)); } catch (e) { setMsg((e as Error).message); } };
  const tri = (id: string, k: 'enabled' | 'userOverride', label: string) => {
    const v = rules[id]?.[k];
    return <select aria-label={label} disabled={busy} value={v === undefined ? '' : String(v)} onChange={e => set(id, k, e.target.value === '' ? undefined : e.target.value === 'true')}>
      <option value="">As built</option><option value="true">Yes</option><option value="false">No</option></select>;
  };

  return <>
    <Card title="Settings registry">
      <p className="note">Every user setting in one place: whether it is offered, its default, and whether people may change it. Rules only narrow what is built; a privacy, safety or money setting waits for a second person. Version {d.version}.</p>
      <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
        <select aria-label="Section" value={sec} onChange={e => setSec(e.target.value)}>{d.sections.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}</select>
      </div>
      <table className="stack"><thead><tr><th>Setting</th><th>Built as</th><th>Offered</th><th>Default</th><th>People may change</th><th>Counts</th></tr></thead><tbody>
        {d.rows.filter(r => r.section === sec).map(r => <tr key={r.id}>
          <td>{r.name}{r.high ? <span className="small muted"> · needs a second person</span> : null}</td>
          <td data-l="Built as">{shown(r.default)}</td>
          <td data-l="Offered">{tri(r.id, 'enabled', `${r.name}: offered`)}</td>
          <td data-l="Default">{r.kind === 'bool' || r.allowed
            ? <select aria-label={`${r.name}: default`} disabled={busy} value={rules[r.id]?.default === undefined ? '' : String(rules[r.id]?.default)}
                onChange={e => set(r.id, 'default', e.target.value === '' ? undefined : r.kind === 'bool' ? e.target.value === 'true' : e.target.value)}>
                <option value="">As built</option>{(r.kind === 'bool' ? ['true', 'false'] : r.allowed ?? []).map(o => <option key={o} value={o}>{r.kind === 'bool' ? (o === 'true' ? 'On' : 'Off') : o}</option>)}</select>
            : <span className="small muted">as built</span>}</td>
          <td data-l="People may change">{tri(r.id, 'userOverride', `${r.name}: people may change`)}</td>
          <td data-l="Counts"><button className="btn sm ghost" onClick={() => look(r.id)}>Counts</button></td>
        </tr>)}
      </tbody></table>
      {counts ? <p className="small">{counts.counts ? Object.entries(counts.counts).map(([k, n]) => `${k}: ${n.toLocaleString('en-IN')}`).join(' · ') : counts.why} <span className="muted">(counts only, rounded; small groups folded)</span></p> : null}
      <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
        <input aria-label="Reason for this change" placeholder="Reason (kept in the log)" value={reason} maxLength={300} onChange={e => setReason(e.target.value)} />
        <button className="btn sm" disabled={busy || !changed || reason.trim().length < 5} onClick={save}>Save</button>
        <button className="btn sm ghost" disabled={busy} onClick={load}>Load again (drops my edits)</button>
      </div>
      {msg ? <p className="small" role="status">{msg}</p> : null}
    </Card>
    <Card title="Earlier versions">
      {d.versions.length ? <table className="stack"><thead><tr><th>Version</th><th>When</th><th>By</th><th>Reason</th><th /></tr></thead><tbody>
        {[...d.versions].reverse().map(v => <tr key={v.version}><td>{v.version}</td><td data-l="When">{when(v.at)}</td><td data-l="By">{v.by}</td><td data-l="Reason">{v.reason}</td>
          <td><button className="btn sm ghost" disabled={busy || v.version === d.version || reason.trim().length < 5} onClick={() => back(v.version)}>Go back to this</button></td></tr>)}
      </tbody></table> : <p className="note">No changes yet.</p>}
      <p className="small muted">Going back needs a reason too (the box above), and waits for a second person when it changes a privacy, safety or money setting.</p>
    </Card>
  </>;
}
