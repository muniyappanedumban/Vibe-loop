/* ADMIN-6 Regional trends: what people in a state/country are viewing (hashtags, sounds, posts; only items seen by
   ≥3 people), plus curation — pin a hashtag (optionally per state, until a date) or block one.
   GET /admin/trends/regional (analytics.read), GET/PUT /admin/trends/curation (content perm; audited). */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type Item = { key: string; viewers: number | null; pinned?: boolean };
type Res = { viewers: number; tags: Item[]; sounds: Item[]; posts: { postId: string; viewers: number }[]; curated: Item[]; minViewers: number };
type Cur = { pinned: { tag: string; states?: string[]; until?: number }[]; blocked: string[] };

export function RegionalTrends() {
  const { Card, Pill } = KIT;
  const [state, setState] = useState('TN'); const [country, setCountry] = useState(''); const [hours, setHours] = useState(24); const [msg, setMsg] = useState<string | null>(null);
  const qs = new URLSearchParams({ hours: String(hours), ...(state.trim() && { state: state.trim().toUpperCase() }), ...(country.trim() && { country: country.trim().toUpperCase() }) });
  const r = useApi<Res>(`/admin/trends/regional?${qs}`);
  const cur = useApi<Cur>('/admin/trends/curation');
  const [ct, setCt] = useState(''); useEffect(() => { if (cur.data) setCt(JSON.stringify(cur.data, null, 2)); }, [cur.data]);
  const list = (xs: Item[] | undefined) => !xs?.length ? <p className="muted small">Nothing above the privacy floor yet.</p> :
    <ol>{xs.map(x => <li key={x.key}>{x.key.startsWith('snd') ? x.key : `#${x.key}`} {x.pinned ? <Pill tone="green">pinned</Pill> : <span className="small muted">· {x.viewers} people</span>}</li>)}</ol>;
  return (
    <div className="grid">
      <Card title="Region" extra={<div className="row">{[6, 24, 168].map(h => <button key={h} className={'btn sm ' + (hours === h ? 'prism' : 'ghost')} onClick={() => setHours(h)}>{h === 168 ? '7d' : `${h}h`}</button>)}</div>}>
        <div className="row"><input placeholder="State (TN)" value={state} onChange={e => setState(e.target.value)} /><input placeholder="Country (IN)" value={country} onChange={e => setCountry(e.target.value)} /></div>
        {r.data ? <p className="small muted">{r.data.viewers} people viewed posts in this window · items need ≥{r.data.minViewers} people</p> : <p className="muted">{r.error ?? 'Loading…'}</p>}
      </Card>
      <Card title="What users see (curated)">{list(r.data?.curated)}</Card>
      <Card title="Raw hashtags">{list(r.data?.tags)}</Card>
      <Card title="Sounds">{list(r.data?.sounds)}</Card>
      {cur.data ? <Card title="Curation (JSON)">
        {msg ? <p className="small">{msg}</p> : null}
        <p className="muted small">{'{"pinned": [{"tag": "pongal", "states": ["TN"], "until": 1767225600000}], "blocked": ["spam"]}'}</p>
        <textarea rows={8} style={{ width: '100%', fontFamily: 'monospace' }} value={ct} onChange={e => setCt(e.target.value)} />
        <div className="row mt"><button className="btn sm prism" onClick={async () => {
          let v: unknown; try { v = JSON.parse(ct); } catch { setMsg('Not valid JSON'); return; }
          try { await api('/admin/trends/curation', { method: 'PUT', body: v }); setMsg('Saved'); cur.reload(); r.reload(); } catch (e) { setMsg((e as Error).message); } }}>Save</button></div>
      </Card> : null}
    </div>
  );
}
