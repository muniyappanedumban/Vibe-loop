/* Glow staff tools (tab vibeloop7, Glow gaps batch 4; API backend/app/glow_admin.py). Each card answers "not switched on" while its
   switch is OFF: rankingSimulator (L1543), creatorCosts (L1559), productExperiments (L1754). Nothing here saves ranking weights. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type Exp = { key: string; name: string; variants: string[]; percent: number; status: string; note?: string };
const WEIGHTS = ['recency', 'relationship', 'interaction', 'engagement', 'completion', 'category', 'search', 'language', 'location', 'satisfaction'];

export function GlowTools() {
  const { Card, ApiErr } = KIT;
  const [w, setW] = useState<Record<string, string>>({}); const [sim, setSim] = useState<any>(null); const [msg, setMsg] = useState<string | null>(null);
  const month = new Date().toISOString().slice(0, 7); const [m, setM] = useState(month);
  const costs = useApi<any>(`/admin/costs/creators?month=${m}`); const exps = useApi<{ items: Exp[] }>('/admin/experiments');
  const [e, setE] = useState({ key: '', name: '', variants: 'a,b', percent: '10' });
  const run = async () => { setMsg(null); try { const weights = Object.fromEntries(Object.entries(w).filter(([, v]) => v !== '').map(([k, v]) => [k, Number(v)])); setSim(await api('/admin/ranking/simulate', { method: 'POST', body: { weights } })); } catch (x: any) { setMsg(x?.message ?? 'Error'); } };
  const save = async (body: any) => { setMsg(null); try { await api('/admin/experiments', { method: 'PUT', body }); exps.reload(); } catch (x: any) { setMsg(x?.message ?? 'Error'); } };
  return (
    <div className="grid">
      {msg ? <p className="small" role="status">{msg}</p> : null}
      <Card title="Simulate a ranking change">
        <p className="note">Shows how the For You top of up to 20 recently active people would change. Nothing is saved; use Ranking to publish.</p>
        <div className="row">{WEIGHTS.map(k => <label key={k} className="small">{k} <input className="cc" aria-label={k} value={w[k] ?? ''} onChange={x => setW({ ...w, [k]: x.target.value })} size={4} /></label>)}</div>
        <button className="btn" onClick={run}>Simulate</button>
        {sim ? <p className="small">People: {sim.people} · share of the top kept: {sim.keptShare ?? '-'} · places changed: {sim.placesChanged} · authors {sim.authorsNow} to {sim.authorsAfter}</p> : null}
      </Card>
      <Card title="Usage per creator">
        <label className="small">Month <input className="cc" aria-label="month" value={m} onChange={x => setM(x.target.value)} size={8} /></label>
        {costs.error ? <ApiErr msg={costs.error} off={costs.off} retry={costs.reload} /> : costs.data ? <>
          <p className="note">{costs.data.note}</p>
          <table className="small"><thead><tr><th>Creator</th><th>Stored MB</th><th>Share</th><th>Added MB</th><th>Drops</th><th>Video Drops</th></tr></thead><tbody>
            {costs.data.items.map((r: any) => <tr key={r.userId}><td>{r.handle ?? r.userId}</td><td>{(r.storedBytes / 1e6).toFixed(1)}</td><td>{(r.share * 100).toFixed(1)}%</td><td>{(r.addedBytes / 1e6).toFixed(1)}</td><td>{r.drops}</td><td>{r.videoDrops}</td></tr>)}
          </tbody></table></> : null}
      </Card>
      <Card title="Product experiments">
        {exps.error ? <ApiErr msg={exps.error} off={exps.off} retry={exps.reload} /> : (exps.data?.items ?? []).map(x => <div className="row small" key={x.key}>
          <b>{x.key}</b> {x.name} · {x.variants.join(' / ')} · {x.percent}% · {x.status}
          {x.status === 'draft' ? <button className="btn" onClick={() => save({ ...x, status: 'running' })}>Start</button> : null}
          {x.status === 'running' ? <button className="btn" onClick={() => save({ ...x, status: 'stopped' })}>Stop</button> : null}
        </div>)}
        <div className="row small">
          <input className="cc" aria-label="key" placeholder="key" value={e.key} onChange={x => setE({ ...e, key: x.target.value })} />
          <input className="cc" aria-label="name" placeholder="name" value={e.name} onChange={x => setE({ ...e, name: x.target.value })} />
          <input className="cc" aria-label="variants" placeholder="a,b" value={e.variants} onChange={x => setE({ ...e, variants: x.target.value })} />
          <input className="cc" aria-label="percent" value={e.percent} onChange={x => setE({ ...e, percent: x.target.value })} size={3} />
          <button className="btn" onClick={() => save({ key: e.key, name: e.name, variants: e.variants.split(',').map(s => s.trim()).filter(Boolean), percent: Number(e.percent), status: 'draft' })}>Add draft</button>
        </div>
      </Card>
    </div>);
}
