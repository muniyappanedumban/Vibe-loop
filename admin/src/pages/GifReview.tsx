/* GIF review (EM-12-017): people can offer their own uploaded GIFs to the shared pack; nothing appears for others until a
   moderator approves it here. GET /admin/gifs/pending, POST /admin/gifs/{id}/review {approve}. Needs the content permission. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi, API_URL } from '../api';
import { Calm, CalmSwitch } from '../calmView';
import { WorkLine, useUrgentFirst } from './WorkMeta';

type Gif = { id: string; url: string; tags: string[]; owner: string; at?: number };
export function GifReviewPage() {
  const { Gate, Card } = KIT; const first = useUrgentFirst('gifs');
  const r = useApi<Gif[]>('/admin/gifs/pending'); const [busy, setBusy] = useState(''); const [msg, setMsg] = useState<string | null>(null);
  const review = async (g: Gif, approve: boolean) => {
    setBusy(g.id); setMsg(null);
    try { await api(`/admin/gifs/${g.id}/review`, { method: 'POST', body: { approve } }); r.reload(); } catch (e: any) { setMsg(e?.message ?? 'Review failed'); } finally { setBusy(''); }
  };
  return <Card title="GIFs waiting for review" extra={<span className="muted small">Approve only GIFs that follow the community rules and that the person can share</span>}>
    <CalmSwitch />
    {msg && <p className="note">{msg}</p>}
    <Gate rs={[r]}>{() => r.data!.length === 0 ? <p className="muted">Nothing to review.</p> :
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12 }}>{first(r.data!, g => g.id).map(g => <div key={g.id} style={{ width: 160 }}>
        <Calm label="GIF"><img src={API_URL + g.url} alt={g.tags.join(' ') || 'GIF'} style={{ width: 160, height: 160, objectFit: 'cover', borderRadius: 10 }} /></Calm>
        <div className="muted small">{g.tags.join(', ') || 'no tags'}</div><WorkLine q="gifs" id={g.id} at={g.at} label={`the GIF ${g.tags.join(' ') || g.id}`} />
        <button className="btn sm ink" disabled={busy === g.id} onClick={() => review(g, true)}>Approve</button>{' '}
        <button className="btn sm ghost" disabled={busy === g.id} onClick={() => review(g, false)}>Reject</button>
      </div>)}</div>}</Gate>
  </Card>;
}
