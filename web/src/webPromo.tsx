// One of our own promotions on the Ads Manager: on its Overview (place "adsmgr") and under the sign-in form (place "signin"). Both places are
// OFF until an admin switches them on; the server decides and answers nothing otherwise. No visitor id is sent and nothing is counted.
import { useEffect, useState } from 'react';
import { API_URL } from './api';
import { promosOf, type WebPromoItem } from './webPromoItem';

export function WebPromo({ place }: { place: 'adsmgr' | 'signin' }) {
  const [ps, setPs] = useState<WebPromoItem[]>([]);
  useEffect(() => { const c = new AbortController();
    fetch(`${API_URL}/public/promos/web?place=${place}`, { credentials: 'omit', signal: c.signal }).then(r => (r.ok ? r.json() : null)).then(d => setPs(place === 'signin' ? promosOf(d, API_URL).slice(0, 1) : promosOf(d, API_URL))).catch(() => undefined);
    return () => c.abort(); }, [place]);
  return <>{ps.map(p => <One key={p.label + p.title} p={p} hide={() => setPs(xs => xs.filter(x => x !== p))} />)}</>;
}
function One({ p, hide }: { p: WebPromoItem; hide: () => void }) {
  return <aside className="card webpromo" aria-label={p.label}>
    <div className="row"><span className="muted small">{p.label}</span><span className="grow" /><button type="button" className="btn btn--link" onClick={hide}>Hide</button></div>
    {p.image ? p.cta ? <a href={p.cta.url} target="_blank" rel="sponsored noopener noreferrer" aria-label={`${p.title}: ${p.cta.label} (opens a new tab)`}><img src={p.image} alt="" /></a> : <img src={p.image} alt="" /> : null}<h2>{p.title}</h2>{p.text ? <p>{p.text}</p> : null}{p.note ? <p><small>{p.note}</small></p> : null}
    {p.cta ? <p><a className="btn btn--primary" href={p.cta.url} target="_blank" rel="sponsored noopener noreferrer">{p.cta.label}</a></p> : null}</aside>;
}
