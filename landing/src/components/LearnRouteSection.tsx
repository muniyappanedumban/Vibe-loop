// R186 Learn Route on the public site (features.learnRouteLanding with the master learnRoute, both OFF). Shows only the category
// names staff published; the server decides, so an OFF switch or an older server draws nothing. No listing, link or person is shown here.
import { useEffect, useState } from 'react';
import { config } from '../config';

type Cat = { id: string; name: string };
export const cleanCats = (d: unknown): Cat[] => { const items = (d as { items?: unknown } | null)?.items;
  return Array.isArray(items) ? items.filter((c): c is Cat => !!c && typeof (c as Cat).id === 'string' && typeof (c as Cat).name === 'string' && !!(c as Cat).name.trim()).slice(0, 60) : []; };

export function LearnRouteSection() {
  const [cats, setCats] = useState<Cat[]>([]);
  useEffect(() => { if (!config.apiBaseUrl) return; const ctrl = new AbortController();
    fetch(config.apiBaseUrl + '/public/learn-route/categories', { credentials: 'omit', signal: ctrl.signal, headers: { Accept: 'application/json' } })
      .then(r => r.ok ? r.json() : null).then(d => setCats(cleanCats(d))).catch(() => undefined);
    return () => ctrl.abort(); }, []);
  if (!cats.length) return null;
  return <section className="section section--alt" aria-labelledby="learnroute-title">
    <div className="container">
      <div className="section-head">
        <h2 id="learnroute-title">Learn Route</h2>
        <p>Find a place or a course to learn, checked by our team before it is shown. Open it in the VibeLoop app.</p>
      </div>
      <ul className="chip-row" aria-label="Learning categories">{cats.map(c => <li key={c.id}>{c.name}</li>)}</ul>
    </div>
  </section>;
}
