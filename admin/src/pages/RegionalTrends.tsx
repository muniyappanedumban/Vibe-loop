/* ADMIN-6 Regional trends: what people in a state/country are viewing (hashtags, sounds, posts; only items seen by
   ≥3 people), plus curation — pin a hashtag (optionally per state, until a date) or block one.
   GET /admin/trends/regional (analytics.read), GET/PUT /admin/trends/curation (content perm; audited). */
import { useEffect, useState } from 'react';
import { KIT, useMay } from '../App';
import { api, useApi } from '../api';
import { addPin, addBlock, dayOf, type Cur } from '../trendCuration';

type Item = { key: string; viewers: number | null; pinned?: boolean };
type Res = { viewers: number; tags: Item[]; sounds: Item[]; posts: { postId: string; viewers: number }[]; curated: Item[]; minViewers: number };


export function RegionalTrends() {
  const { Card, Pill } = KIT;
  const [state, setState] = useState('TN'); const country = ''; /* India-only: no country filter */ const [hours, setHours] = useState(24); const [msg, setMsg] = useState<string | null>(null);
  const qs = new URLSearchParams({ hours: String(hours), ...(state.trim() && { state: state.trim().toUpperCase() }), ...(country.trim() && { country: country.trim().toUpperCase() }) });
  const r = useApi<Res>(`/admin/trends/regional?${qs}`);
  const cur = useApi<Cur>(useMay()('content.read') ? '/admin/trends/curation' : null);
  const [draft, setDraft] = useState<Cur | null>(null); useEffect(() => { if (cur.data) setDraft({ pinned: cur.data.pinned ?? [], blocked: cur.data.blocked ?? [] }); }, [cur.data]);
  const [tag, setTag] = useState(''); const [sts, setSts] = useState(''); const [day, setDay] = useState(''); const [blk, setBlk] = useState('');
  const dirty = !!draft && !!cur.data && JSON.stringify(draft) !== JSON.stringify({ pinned: cur.data.pinned ?? [], blocked: cur.data.blocked ?? [] });
  const put = (next: Cur | string, done: () => void) => { if (typeof next === 'string') setMsg(next); else { setDraft(next); setMsg(null); done(); } };
  const list = (xs: Item[] | undefined) => !xs?.length ? <p className="muted small">Nothing above the privacy floor yet.</p> :
    <ol>{xs.map(x => <li key={x.key}>{x.key.startsWith('snd') ? x.key : `#${x.key}`} {x.pinned ? <Pill tone="green">pinned</Pill> : <span className="small muted">· {x.viewers} people</span>}</li>)}</ol>;
  return (
    <div className="grid">
      <Card title="Region" extra={<div className="row">{[6, 24, 168].map(h => <button key={h} className={'btn sm ' + (hours === h ? 'prism' : 'ghost')} aria-pressed={hours === h} onClick={() => setHours(h)}>{h === 168 ? '7d' : `${h}h`}</button>)}</div>}>
        <div className="row"><input aria-label="State (TN)" placeholder="State (TN)" value={state} onChange={e => setState(e.target.value)} /></div>
        {r.data ? <p className="small muted">{r.data.viewers} people viewed posts in this window · items need ≥{r.data.minViewers} people</p> : <p className="muted">{r.error ?? 'Loading…'}</p>}
      </Card>
      <Card title="What users see (curated)">{list(r.data?.curated)}</Card>
      <Card title="Hashtags people viewed">{list(r.data?.tags)}</Card>
      <Card title="Sounds">{list(r.data?.sounds)}</Card>
      {draft ? <Card title="Pinned and blocked hashtags">
        {msg ? <p className="small" role="status">{msg}</p> : null}
        <h4>Pinned</h4>
        {draft.pinned.length === 0 ? <p className="muted small">No hashtag is pinned.</p> : <table><thead><tr><th>Hashtag</th><th>States</th><th>Until</th><th></th></tr></thead><tbody>
          {draft.pinned.map(p => <tr key={p.tag}><td>#{p.tag}</td><td>{p.states?.join(', ') || 'All of India'}</td><td>{dayOf(p.until) || 'No end date'}</td>
            <td><button className="btn sm ghost" onClick={() => setDraft({ ...draft, pinned: draft.pinned.filter(x => x.tag !== p.tag) })}>Remove</button></td></tr>)}</tbody></table>}
        <div className="row wrap mt">
          <input aria-label="Hashtag to pin" placeholder="Hashtag" value={tag} onChange={e => setTag(e.target.value)} />
          <input aria-label="States" placeholder="States (TN, KA) or empty for all" value={sts} onChange={e => setSts(e.target.value)} />
          <input aria-label="Pinned until" type="date" value={day} onChange={e => setDay(e.target.value)} />
          <button className="btn sm" onClick={() => put(addPin(draft, tag, sts, day), () => { setTag(''); setSts(''); setDay(''); })}>Pin</button>
        </div>
        <h4 className="mt">Blocked</h4>
        {draft.blocked.length === 0 ? <p className="muted small">No hashtag is blocked.</p> : <div className="row wrap">{draft.blocked.map(t =>
          <button key={t} className="btn sm ghost" aria-label={`Unblock ${t}`} onClick={() => setDraft({ ...draft, blocked: draft.blocked.filter(x => x !== t) })}>#{t} · Unblock</button>)}</div>}
        <div className="row wrap mt">
          <input aria-label="Hashtag to block" placeholder="Hashtag" value={blk} onChange={e => setBlk(e.target.value)} />
          <button className="btn sm" onClick={() => put(addBlock(draft, blk), () => setBlk(''))}>Block</button>
        </div>
        <div className="row mt"><button className="btn sm prism" disabled={!dirty} onClick={async () => {
          try { await api('/admin/trends/curation', { method: 'PUT', body: draft }); setMsg('Saved successfully.'); cur.reload(); r.reload(); } catch (e) { setMsg((e as Error).message); } }}>Save</button>
          {dirty ? <small className="muted">Not saved yet.</small> : null}</div>
      </Card> : null}
    </div>
  );
}
