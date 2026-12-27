/* FSI-2 Interests (config perm; every change audited server-side): the catalogue the apps show in onboarding and Feed
   Preferences. Categories + one level of subcategories, names per language, icon, order, onboarding default,
   location (states), Glow / Hush / both, merge, and the per-person limits. Backed by /admin/interests. */
import { sure } from '../Ask';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type Item = { id: string; module: string; parent: string | null; names: Record<string, string>; icon: string; order: number; active: boolean;
  default: boolean; states: string[]; mergedInto: string | null; users: number };
type Res = { items: Item[]; settings: { minOnboarding: number; maxPerUser: number }; langs: string[] };
const EMPTY = { en: '', ta: '', hi: '', parent: '', module: 'both', states: '', icon: '', order: 0, default: false };

export function Interests({ module }: { module: 'glow' | 'hush' }) {
  const { Card, Gate, Pill, Toggle } = KIT;
  const r = useApi<Res>('/admin/interests'); const [f, setF] = useState(EMPTY); const [msg, setMsg] = useState<string | null>(null);
  const go = async (fn: () => Promise<unknown>, ok: string) => { try { await fn(); setMsg(ok); r.reload(); } catch (e) { setMsg((e as Error).message); } };
  const body = (x: Item, patch: Partial<Item>) => ({ module: x.module, parent: x.parent, names: x.names, icon: x.icon, order: x.order, active: x.active, default: x.default, states: x.states, ...patch });
  return <Gate rs={[r]}>{() => { const d = r.data!; const live = d.items.filter(x => !x.mergedInto);
    const shown = live.filter(x => x.module === 'both' || x.module === module); const tops = live.filter(x => !x.parent);
    const rows = [...shown.filter(x => !x.parent).flatMap(t => [t, ...shown.filter(c => c.parent === t.id)]), ...shown.filter(c => c.parent && !tops.some(t => t.id === c.parent))];
    return <>
      {msg && <Card><p className="small" role="status">{msg}</p></Card>}
      <Card title="Limits">
        <div className="row"><label>Minimum to pick in onboarding <input type="number" min={0} max={30} defaultValue={d.settings.minOnboarding}
          onBlur={e => +e.target.value !== d.settings.minOnboarding && go(() => api('/admin/interests/settings', { method: 'PUT', body: { minOnboarding: +e.target.value } }), 'Saved successfully.')} /></label>
        <label>Maximum per person <input type="number" min={0} max={30} defaultValue={d.settings.maxPerUser}
          onBlur={e => +e.target.value !== d.settings.maxPerUser && go(() => api('/admin/interests/settings', { method: 'PUT', body: { maxPerUser: +e.target.value } }), 'Saved successfully.')} /></label></div>
      </Card>
      <Card title="New interest">
        <div className="row wrap">
          <input aria-label="English name" placeholder="English name" value={f.en} onChange={e => setF({ ...f, en: e.target.value })} />
          <input aria-label="தமிழ்" placeholder="தமிழ்" value={f.ta} onChange={e => setF({ ...f, ta: e.target.value })} />
          <input aria-label="हिन्दी" placeholder="हिन्दी" value={f.hi} onChange={e => setF({ ...f, hi: e.target.value })} />
          <select aria-label="Parent" value={f.parent} onChange={e => setF({ ...f, parent: e.target.value })}><option value="">Top-level category</option>
            {tops.map(t => <option key={t.id} value={t.id}>under {t.names.en}</option>)}</select>
          <select aria-label="Module" value={f.module} onChange={e => setF({ ...f, module: e.target.value })}><option value="both">Glow + Hush</option><option value="glow">Glow only</option><option value="hush">Hush only</option></select>
          <input aria-label="States (TN, KA…) — empty = everywhere" placeholder="States (TN, KA…) — empty = everywhere" value={f.states} onChange={e => setF({ ...f, states: e.target.value })} />
          <input aria-label="icon" placeholder="icon" value={f.icon} onChange={e => setF({ ...f, icon: e.target.value })} style={{ width: 90 }} />
          <label className="row"><input type="checkbox" checked={f.default} onChange={e => setF({ ...f, default: e.target.checked })} />Suggest in onboarding</label>
          <button className="btn prism" disabled={!f.en.trim()} onClick={() => go(() => api('/admin/interests', { method: 'POST', body: {
            names: Object.fromEntries(Object.entries({ en: f.en, ta: f.ta, hi: f.hi }).filter(([, v]) => v.trim())), parent: f.parent || null, module: f.module,
            states: f.states.split(/[\s,]+/).filter(Boolean), icon: f.icon, order: f.order, default: f.default } }).then(() => setF(EMPTY)), 'Added')}>Add</button>
        </div>
        <p className="note">Other languages ({d.langs.join(', ')}) can be added by editing; a missing name falls back to English.</p>
      </Card>
      <Card title={`Catalogue · ${module === 'glow' ? 'Glow' : 'Hush'}`}>
        <table className="tbl"><thead><tr><th>Interest</th><th>Where</th><th>People</th><th>On</th><th /></tr></thead><tbody>
          {rows.map(x => <tr key={x.id}>
            <td style={{ paddingLeft: x.parent ? 24 : undefined }}>{x.names.en} {x.default && <Pill tone="blue">onboarding</Pill>}
              <div className="muted small">{Object.entries(x.names).filter(([k]) => k !== 'en').map(([k, v]) => `${k}: ${v}`).join(' · ') || x.id}</div></td>
            <td>{x.module === 'both' ? 'Glow + Hush' : x.module}{x.states.length ? ` · ${x.states.join(', ')}` : ''}</td>
            <td>{x.users}</td>
            <td><Toggle on={x.active} label={`${x.names.en} on`} onClick={() => go(() => api(`/admin/interests/${x.id}`, { method: 'PUT', body: body(x, { active: !x.active }) }), 'Saved successfully.')} /></td>
            <td><select aria-label="Move under" value="" onChange={async e => { const into = e.target.value; if (into && await sure(`Merge “${x.names.en}” into “${into}”? People who picked it move over.`))
              go(() => api(`/admin/interests/${x.id}/merge`, { method: 'POST', body: { into } }), 'Merged'); }}>
              <option value="">Merge into…</option>{live.filter(o => o.id !== x.id && o.active).map(o => <option key={o.id} value={o.id}>{o.names.en}</option>)}</select></td>
          </tr>)}
        </tbody></table>
      </Card></>; }}</Gate>;
}
