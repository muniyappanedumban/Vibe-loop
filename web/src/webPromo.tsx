// One of our own promotions on the Ads Manager: on its Overview (place "adsmgr") and under the sign-in form (place "signin"). Both places are
// OFF until an admin switches them on; the server decides and answers nothing otherwise. No visitor id is sent and nothing is counted.
import { useEffect, useState } from 'react';
import { API_URL } from './api';
import { promoOf, type WebPromoItem } from './webPromoItem';

export function WebPromo({ place }: { place: 'adsmgr' | 'signin' }) {
  const [p, setP] = useState<WebPromoItem | null>(null);
  useEffect(() => { const c = new AbortController();
    fetch(`${API_URL}/public/promos/web?place=${place}`, { credentials: 'omit', signal: c.signal }).then(r => (r.ok ? r.json() : null)).then(d => setP(promoOf(d, API_URL))).catch(() => undefined);
    return () => c.abort(); }, [place]);
  if (!p) return null;
  return <aside className="card webpromo" aria-label={p.label}>
    <div className="row"><span className="muted small">{p.label}</span><span className="grow" /><button type="button" className="btn btn--link" onClick={() => setP(null)}>Hide</button></div>
    {p.image ? <img src={p.image} alt="" /> : null}<h2>{p.title}</h2>{p.text ? <p>{p.text}</p> : null}{p.note ? <p><small>{p.note}</small></p> : null}
    {p.cta ? <p><a className="btn btn--primary" href={p.cta.url} target="_blank" rel="noopener noreferrer">{p.cta.label}</a></p> : null}</aside>;
}
