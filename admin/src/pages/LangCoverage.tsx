// §13 LANGUAGE_COVERAGE panel for Lingo: en-IN + 22 Eighth Schedule languages, honest coverage, native review sign-off.
import { useState } from 'react';
import { api, useApi } from '../api';

type Row = { code: string; name: string; native: string; script: string; rtl: boolean; enabled: boolean; default: boolean; translated: number; total: number; coverage: number; status: 'base' | 'none' | 'draft' | 'reviewed'; review: { reviewer: string; by: string; at: number } | null; staleReview: boolean };
type Res = { rows: Row[]; note: string; unlisted: string[] };

export default function LangCoverage() {
  const r = useApi<Res>('/admin/languages/coverage');
  const [msg, setMsg] = useState<string | null>(null);
  if (!r.data) return <small>{r.error ? String(r.error) : 'Loading language coverage…'}</small>;
  const review = (x: Row) => {
    const reviewer = window.prompt(`Native reviewer for ${x.name} (full name):`); if (!reviewer) return;
    if (!window.confirm(`Confirm ${reviewer} is a native ${x.name} speaker who checked all ${x.total} strings?`)) return;
    api(`/admin/languages/${x.code}/review`, { method: 'PUT', body: { reviewer, native: true } }).then(() => { setMsg(`${x.name} marked reviewed.`); r.reload(); }, e => setMsg((e as Error).message));
  };
  const revoke = (x: Row) => api(`/admin/languages/${x.code}/review`, { method: 'DELETE' }).then(() => { setMsg(`Review removed for ${x.name}.`); r.reload(); }, e => setMsg((e as Error).message));
  return <div className="card" data-setting="languages.coverage">
    <b>Language coverage</b> <code>GET /admin/languages/coverage</code>
    <small style={{ display: 'block' }}>{r.data.note} Enable or set the default language below. Every review is audited (lang.review).</small>
    {r.data.unlisted.length > 0 && <small style={{ display: 'block', color: 'var(--warn, #b45309)' }}>Enabled but not an Indian language: {r.data.unlisted.join(', ')}</small>}
    {msg && <small style={{ display: 'block' }}>{msg}</small>}
    <table className="tbl"><thead><tr><th>Language</th><th>Script</th><th>Enabled</th><th>Strings</th><th>Status</th><th /></tr></thead><tbody>
      {r.data.rows.map(x => <tr key={x.code} data-lang={x.code}>
        <td>{x.name} <span lang={x.code} dir={x.rtl ? 'rtl' : 'ltr'}>{x.native}</span> <code>{x.code}</code></td>
        <td>{x.script}</td>
        <td>{x.default ? 'Default' : x.enabled ? (x.coverage < 100 ? 'Yes — incomplete, falls back to English' : 'Yes') : 'No'}</td>
        <td>{x.translated}/{x.total} ({x.coverage}%)</td>
        <td>{x.status === 'reviewed' ? `Reviewed by ${x.review!.reviewer}` : x.status === 'draft' ? 'Draft — not reviewed' : x.status === 'base' ? 'Base' : 'Not started'}{x.staleReview && ' · earlier review is out of date'}</td>
        <td>{x.status === 'reviewed' ? <button className="btn sm" onClick={() => revoke(x)}>Remove review</button>
          : x.code !== 'en' && <button className="btn sm" disabled={x.coverage !== 100} title={x.coverage !== 100 ? 'Translate every string first' : ''} onClick={() => review(x)}>Mark native-reviewed</button>}</td>
      </tr>)}
    </tbody></table>
  </div>;
}
