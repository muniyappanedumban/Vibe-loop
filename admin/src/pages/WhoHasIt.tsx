/* UX 60: who has this switch: by place, by person, rollout %. Read only; changes stay in the cards below. */
import { useApi } from '../api';
import { KIT } from '../App';
import { whoLines, type Who } from '../whoHas';

export function WhoHasIt({ k }: { k: string }) {
  const { Card } = KIT; const w = useApi<Who>(`/admin/features/center/${encodeURIComponent(k)}/who`);
  return (
    <Card title="Who has it">
      {w.error ? <p className="muted small">{w.error}</p> : !w.data ? <p className="muted small">Loading…</p> : <>
        <ul className="wholist">{whoLines(w.data).map(l => <li key={l}>{l}</li>)}</ul>
        {w.data.names ? <details className="small"><summary>Names (first 30 of each)</summary>
          {w.data.names.on.length ? <p>On: {w.data.names.on.map(h => '@' + h).join(', ')}</p> : null}
          {w.data.names.off.length ? <p>Off: {w.data.names.off.map(h => '@' + h).join(', ')}</p> : null}
        </details> : null}
        <button className="btn sm ghost" onClick={w.reload} disabled={w.loading}>Refresh</button>
      </>}
    </Card>
  );
}
