/* R168 VibeGovern, the admin side of the ONE settings registry (backend/app/admin_settings_registry.py over settings_registry.py).
   GET /admin/settings-registry · PUT {rules, was, reason} (a privacy, safety or money row waits for a second person: 202)
   POST /admin/settings-registry/rollback/{version} · GET /admin/settings-registry/{id}/choices (counts only, small groups folded).
   R185: search across sections; free/paid access and a rollout % per setting; preview for a place (GET {id}/preview) or one person (GET {id}/people/{uid}/preview, logged). */
import { PersonBox } from './PersonBox';
import { SettingsCentre } from './SettingsCentre';
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

type Rule = { enabled?: boolean; default?: unknown; userOverride?: boolean; access?: 'any' | 'free' | 'paid'; rolloutPct?: number };
type Preview = { id: string; gate: string | null; location: { value: boolean; decidedBy: string; place: Record<string, unknown> } | null; person?: { value: unknown; may: boolean; why?: string } };
type Row = { id: string; section: string; name: string; kind: string; default: unknown; allowed: string[] | null; high: boolean; rule: Rule };
type Doc = { version: number; sections: { id: string; name: string }[]; rows: Row[]; versions: { version: number; at: number; by: string; reason: string }[] };
const PATH = '/admin/settings-registry';
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' });
const shown = (v: unknown) => (v === undefined ? 'normal' : v === null || v === '' ? 'not set' : v === true ? 'on' : v === false ? 'off' : String(v));

export function SettingsRegistry() {
  const { Card } = KIT;
  const [d, setD] = useState<Doc | null>(null); const [rules, setRules] = useState<Record<string, Rule>>({}); const [sec, setSec] = useState('');
  const [reason, setReason] = useState(''); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const [q, setQ] = useState(''); const [pv, setPv] = useState({ id: '', state: '', district: '', pin: '', uid: '' }); const [preview, setPreview] = useState<Preview | null>(null);
  const [counts, setCounts] = useState<{ id: string; counts: Record<string, number> | null; why?: string } | null>(null);
  const load = useCallback(async () => {
    try { const x = await api<Doc>(PATH); setD(x); setRules(Object.fromEntries(x.rows.filter(r => Object.keys(r.rule).length).map(r => [r.id, r.rule]))); setSec(s => s || x.sections[0]?.id || ''); }
    catch (e) { setMsg((e as Error).message); }
  }, []);
  useEffect(() => { load(); }, [load]);
  if (!d) return <Card title="All user settings">{msg || 'Loading…'}</Card>;

  const set = (id: string, k: keyof Rule, v: unknown) => setRules(r => { const x = { ...(r[id] ?? {}), [k]: v }; if (v === undefined) delete x[k]; const out = { ...r, [id]: x }; if (!Object.keys(x).length) delete out[id]; return out; });
  const changed = JSON.stringify(rules) !== JSON.stringify(Object.fromEntries(d.rows.filter(r => Object.keys(r.rule).length).map(r => [r.id, r.rule])));
  const run = async (f: () => Promise<{ approvalRequired?: boolean; version?: number }>) => {
    setBusy(true); setMsg('');
    try { const r = await f(); setMsg(r?.approvalRequired ? 'Sent for approval: a privacy, safety or money setting needs a second person.' : `Saved as version ${r?.version}.`); setReason(''); await load(); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  const save = () => run(() => api(PATH, { method: 'PUT', body: { rules, was: d.version, reason: reason.trim() } }));
  const back = (v: number) => run(() => api(`${PATH}/rollback/${v}`, { method: 'POST', body: { was: d.version, reason: reason.trim() } }));
  const showPreview = async () => {
    const qs = new URLSearchParams({ state: pv.state.trim(), district: pv.district.trim(), pin: pv.pin.trim() }).toString();
    const id = encodeURIComponent(pv.id); const who = pv.uid.trim();
    try { setPreview(await api<Preview>(who ? `${PATH}/${id}/people/${encodeURIComponent(who)}/preview?${qs}` : `${PATH}/${id}/preview?${qs}`)); setMsg(''); }
    catch (e) { setPreview(null); setMsg((e as Error).message); }
  };
  const needle = q.trim().toLowerCase();
  const words = needle.split(/\s+/).filter(Boolean); const starts = (r: Row) => words.every(w => r.name.toLowerCase().split(/[^a-z0-9]+/).some(x => x.startsWith(w))) ? 0 : 1;
  const visible = d.rows.filter(r => (needle ? words.every(w => `${r.name} ${r.id}`.toLowerCase().includes(w)) : r.section === sec));
  if (needle) visible.sort((a, b) => starts(a) - starts(b));      // a word of the name first, then matches inside words
  const look = async (id: string) => { try { setCounts(await api(`${PATH}/${encodeURIComponent(id)}/choices`)); } catch (e) { setMsg((e as Error).message); } };
  const tri = (id: string, k: 'enabled' | 'userOverride', label: string) => {
    const v = rules[id]?.[k];
    return <select aria-label={label} disabled={busy} value={v === undefined ? '' : String(v)} onChange={e => set(id, k, e.target.value === '' ? undefined : e.target.value === 'true')}>
      <option value="">Normal</option><option value="true">Yes</option><option value="false">No</option></select>;
  };

  return <>
    <SettingsCentre />
    <Card title="All user settings">
      <p className="note">Every setting people see in the app: whether it is shown, what it starts as, and whether people may change it. You can only take away here, never add. A privacy, safety or money setting waits for a second person. Saved {d.version} times.</p>
      <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
        <input type="search" aria-label="Search every setting" placeholder="Search every setting" value={q} onChange={e => setQ(e.target.value)} />
        <select aria-label="Section" value={sec} disabled={!!needle} onChange={e => setSec(e.target.value)}>{d.sections.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}</select>
        {needle ? <span className="small muted">{visible.length} found in all sections</span> : null}
      </div>
      <table className="stack"><thead><tr><th>Setting</th><th>Normally</th><th>Shown to people</th><th>Starts as</th><th>People may change</th><th>Who</th><th>Share of people (%)</th><th>How many chose what</th></tr></thead><tbody>
        {visible.map(r => <tr key={r.id}>
          <td>{r.name}{r.high ? <span className="small muted"> · needs a second person</span> : null}</td>
          <td data-l="Normally">{shown(r.default)}</td>
          <td data-l="Shown to people">{tri(r.id, 'enabled', `${r.name}: offered`)}</td>
          <td data-l="Starts as">{r.kind === 'bool' || r.allowed
            ? <select aria-label={`${r.name}: default`} disabled={busy} value={rules[r.id]?.default === undefined ? '' : String(rules[r.id]?.default)}
                onChange={e => set(r.id, 'default', e.target.value === '' ? undefined : r.kind === 'bool' ? e.target.value === 'true' : e.target.value)}>
                <option value="">Normal</option>{(r.kind === 'bool' ? ['true', 'false'] : r.allowed ?? []).map(o => <option key={o} value={o}>{r.kind === 'bool' ? (o === 'true' ? 'On' : 'Off') : o}</option>)}</select>
            : <span className="small muted">normal</span>}</td>
          <td data-l="People may change">{tri(r.id, 'userOverride', `${r.name}: people may change`)}</td>
          <td data-l="Who"><select aria-label={`${r.name}: who`} disabled={busy} value={rules[r.id]?.access ?? ''} onChange={e => set(r.id, 'access', e.target.value || undefined)}>
            <option value="">Everyone</option><option value="free">Free plan only</option><option value="paid">Paid plan only</option></select></td>
          <td data-l="Share of people (%)"><input type="number" min={0} max={100} step={1} style={{ width: 70 }} aria-label={`${r.name}: rollout percent`} disabled={busy} placeholder="100"
            value={rules[r.id]?.rolloutPct ?? ''} onChange={e => set(r.id, 'rolloutPct', e.target.value === '' ? undefined : Math.max(0, Math.min(100, Math.round(Number(e.target.value)))))} /></td>
          <td data-l="How many chose what"><button className="btn sm ghost" onClick={() => look(r.id)}>Count</button></td>
        </tr>)}
      </tbody></table>
      {counts ? <p className="small">{counts.counts ? Object.entries(counts.counts).map(([k, n]) => `${k}: ${n.toLocaleString('en-IN')}`).join(' · ') : counts.why} <span className="muted">(counts only, rounded; small groups folded)</span></p> : null}
      <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
        <input aria-label="Reason for this change" placeholder="Reason (kept in the history)" value={reason} maxLength={300} onChange={e => setReason(e.target.value)} />
        <button className="btn sm" disabled={busy || !changed || reason.trim().length < 5} onClick={save}>Save</button>
        <button className="btn sm ghost" disabled={busy} onClick={load}>Load again (drops my edits)</button>
      </div>
      {msg ? <p className="small" role="status">{msg}</p> : null}
    </Card>
    <Card title="Preview a setting">
      <p className="note">What one setting comes to for a place, or for one person. A person's preview is a private read and is logged with your name.</p>
      <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
        <select aria-label="Setting to preview" value={pv.id} onChange={e => setPv({ ...pv, id: e.target.value })}><option value="">Choose a setting</option>{d.rows.map(r => <option key={r.id} value={r.id}>{r.name}</option>)}</select>
        <input aria-label="State code" placeholder="State (KA)" maxLength={2} value={pv.state} onChange={e => setPv({ ...pv, state: e.target.value.toUpperCase() })} />
        <input aria-label="District id" placeholder="District (KA:bengaluru-urban)" value={pv.district} onChange={e => setPv({ ...pv, district: e.target.value })} />
        <input aria-label="PIN code" placeholder="PIN" inputMode="numeric" maxLength={6} value={pv.pin} onChange={e => setPv({ ...pv, pin: e.target.value.replace(/\D/g, '') })} />
        <PersonBox aria-label="Person id (optional)" placeholder="Name, @name or ID (optional)" value={pv.uid} onChange={e => setPv({ ...pv, uid: e.target.value })} />
        <button className="btn sm" disabled={!pv.id} onClick={showPreview}>Preview</button>
      </div>
      {preview ? <ul className="small">
        <li>Rule here: {preview.location ? `${preview.location.value ? 'on' : 'off'} (decided by ${preview.location.decidedBy})` : 'this setting has no place rule'}</li>
        {preview.person ? <li>For this person: {shown(preview.person.value)}{preview.person.may ? ', they may change it' : `, they may not change it (${preview.person.why})`}</li> : null}
      </ul> : null}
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
