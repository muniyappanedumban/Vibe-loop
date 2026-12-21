import { useEffect, useState } from 'react';
import { config } from '../config';

/** vl4 22 Dec: the landing home's website ad place (web_landing; backend next_ads.py). Shown only while the admin has webAds and this
 * slot on: otherwise the server answers {ad: null} and nothing is drawn. Marked Sponsored; one view and one tap are counted, never charged. */
type Ad = { id: string; slot: string; label: string; title: string; body: string; cta: string; url: string; mediaUrl: string; token: string };
export function SiteAd() {
  const base = config.apiBaseUrl; const [ad, setAd] = useState<Ad | null>(null);
  const ev = (a: Ad, type: 'impression' | 'click') => fetch(`${base}/ads/web/${a.slot}/${encodeURIComponent(a.id)}/event`, { method: 'POST', credentials: 'omit', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ type, token: a.token }) }).catch(() => undefined);
  useEffect(() => { if (!base) return; let alive = true;
    fetch(`${base}/ads/web/web_landing`, { credentials: 'omit' }).then(r => (r.ok ? r.json() : null)).then(d => { if (alive && d?.ad) { setAd(d.ad); void ev(d.ad, 'impression'); } }).catch(() => undefined);
    return () => { alive = false; }; }, [base]);
  if (!ad) return null;
  const safe = /^https:\/\//.test(ad.url) ? ad.url : undefined;
  return (
    <section className="section site-ad" aria-label="Sponsored">
      <div className="container">
        <p className="muted">{ad.label}</p>
        <h3>{ad.title}</h3>
        {ad.body ? <p>{ad.body}</p> : null}
        {safe ? <a href={safe} rel="sponsored noopener" target="_blank" onClick={() => void ev(ad, 'click')}>{ad.cta || 'Open'}</a> : null}
      </div>
    </section>
  );
}
