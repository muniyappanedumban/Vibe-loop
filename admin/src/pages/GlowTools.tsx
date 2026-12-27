/* Glow staff tools (tab vibeloop7, Glow gaps batch 4; API backend/app/glow_admin.py). Each card answers "not switched on" while its
   switch is OFF: creatorCosts (L1559), productExperiments (L1754). Trying a new order of the feed (rankingSimulator, L1543) stands next to its numbers in Feed & Search. */
import { useState } from 'react';
import { KIT, useMay } from '../App';
import { api, useApi } from '../api';
import { codeWord } from '../plainWords';
import { todayIST } from '../financeHome';

type Exp = { key: string; name: string; variants: string[]; percent: number; status: string; note?: string };
export function GlowTools() {
  const { Card, ApiErr } = KIT;
  const [msg, setMsg] = useState<string | null>(null);
  const month = todayIST().slice(0, 7); const [m, setM] = useState(month);
  const seeCosts = useMay()('finance.read'); const costs = useApi<any>(seeCosts ? `/admin/costs/creators?month=${m}` : null); const exps = useApi<{ items: Exp[] }>('/admin/experiments');
  const [e, setE] = useState({ key: '', name: '', variants: 'a,b', percent: '10' });
  const vs = e.variants.split(',').map(s => s.trim()).filter(Boolean), pc = Number(e.percent), good = /^[a-z0-9_-]{2,40}$/.test(e.key) && e.name.trim().length > 1 && vs.length > 1 && vs.length < 6 && Number.isInteger(pc) && pc > 0 && pc < 101;
  const save = async (body: any) => { setMsg(null); try { await api('/admin/experiments', { method: 'PUT', body }); exps.reload(); } catch (x: any) { setMsg(x?.message ?? 'Error'); } };
  return (
    <div className="grid">
      {msg ? <p className="small" role="status">{msg}</p> : null}
      {seeCosts ? <Card title="Usage per creator">
        <label className="small">Month <input className="cc" type="month" value={m} onChange={x => { if (x.target.value) setM(x.target.value); }} /></label>
        {costs.error ? <ApiErr msg={costs.error} off={costs.off} retry={costs.reload} /> : costs.data ? <>
          <p className="note">{costs.data.note}</p>
          <table className="small"><thead><tr><th>Creator</th><th>Stored MB</th><th>Share</th><th>Added MB</th><th>Drops</th><th>Video Drops</th></tr></thead><tbody>
            {!costs.data.items.length ? <tr><td colSpan={99} className="muted">No one has stored anything yet.</td></tr> : null}
            {costs.data.items.map((r: any) => <tr key={r.userId}><td>{r.handle ?? r.userId}</td><td>{(r.storedBytes / 1e6).toFixed(1)}</td><td>{(r.share * 100).toFixed(1)}%</td><td>{(r.addedBytes / 1e6).toFixed(1)}</td><td>{r.drops}</td><td>{r.videoDrops}</td></tr>)}
          </tbody></table></> : null}
      </Card> : null}
      <Card title="Product experiments">
        {exps.error ? <ApiErr msg={exps.error} off={exps.off} retry={exps.reload} /> : (exps.data?.items ?? []).map(x => <div className="row small" key={x.key}>
          <b>{x.key}</b> {x.name} · {x.variants.join(' / ')} · {x.percent}% · {codeWord(x.status)}
          {x.status === 'draft' ? <button className="btn" onClick={() => save({ ...x, status: 'running' })}>Start</button> : null}
          {x.status === 'running' ? <button className="btn" onClick={() => save({ ...x, status: 'stopped' })}>Stop</button> : null}
        </div>)}
        <div className="row small">
          <label>What is tried <input value={e.name} maxLength={80} placeholder="Bigger play button" onChange={x => setE({ ...e, name: x.target.value })} /></label>
          <label>Short name <input value={e.key} maxLength={40} placeholder="big-play" onChange={x => setE({ ...e, key: x.target.value.toLowerCase().replace(/\s+/g, '-') })} /></label>
          <label>Versions, 2 to 5, with a comma between <input value={e.variants} onChange={x => setE({ ...e, variants: x.target.value })} /></label>
          <label>People who take part, % <input inputMode="numeric" value={e.percent} onChange={x => setE({ ...e, percent: x.target.value })} size={3} /></label>
          <button className="btn" disabled={!good} onClick={() => save({ key: e.key, name: e.name.trim(), variants: vs, percent: pc, status: 'draft' })}>Add draft</button>
        </div>
      </Card>
    </div>);
}
