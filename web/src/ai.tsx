// R71: Ads Manager AI section (web). Suggestions come from VibeLoop's own models on the server; shown with their reason; never applied automatically.
import { useState } from 'react';
import { api, type Campaign } from './api';
import { Empty, ErrorBox, Loading, useLoad } from './ui';
import { KIND_LABEL, shown, sureness, type Suggestions } from './aiModel';

export function AiInsights() {
  const list = useLoad(() => api<Campaign[]>('/business/campaigns'), []);
  const [id, setId] = useState<string>('');
  const cid = id || list.data?.[0]?.id || '';
  return (
    <section className="page">
      <h1>AI insights</h1>
      <p className="muted">Suggestions from VibeLoop's own models, with the reason for each. Nothing changes in your campaign unless you change it.</p>
      {list.error ? <ErrorBox error={list.error} retry={list.reload} /> : list.loading ? <Loading rows={2} label="Loading campaigns" />
        : !list.data?.length ? <Empty title="No campaigns yet">Create a campaign and suggestions appear here once it has data.</Empty>
        : <>
          <label className="field"><span className="field__label">Campaign</span><select value={cid} onChange={e => setId(e.target.value)}>{list.data.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
          {cid ? <ForCampaign id={cid} /> : null}
        </>}
    </section>
  );
}

function ForCampaign({ id }: { id: string }) {
  const q = useLoad(() => api<Suggestions>(`/business/campaigns/${encodeURIComponent(id)}/suggestions`), [id]);
  if (q.error) return <ErrorBox error={q.error} retry={q.reload} />;
  if (q.loading) return <Loading rows={3} label="Loading suggestions" />;
  const items = shown(q.data);
  if (!items.length) return <Empty title="Nothing to suggest right now">Suggestions appear when there's enough data to say something useful.</Empty>;
  return (
    <ul className="list ai">{items.map((s, i) => { const sure = sureness(s.confidence); return (
      <li key={i} className="card">
        <p className="muted small">{KIND_LABEL[s.kind] ?? 'Suggestion'}{sure ? ` · ${sure}` : ''}</p>
        <h2>{s.title}</h2>
        {s.value != null && s.value !== '' ? <p><b>{String(s.value)}</b></p> : null}
        <p>{s.explain}</p>
        {s.model ? <p className="muted small">From VibeLoop's {s.model.name} model, version {String(s.model.version)}.</p> : null}
      </li>); })}</ul>
  );
}
