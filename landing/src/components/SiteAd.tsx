import { useEffect, useRef, useState } from 'react';
import { config } from '../config';
import { appSwitches } from '../lib/assistant';

/** vl4: the home page's ad place (web_landing; backend next_ads.py). Drawn only while the admin has website ads and this place on and an ad
 * for everybody is running. Marked Sponsored, with the business's name. One view (half of it in sight for a second) and one tap are counted, never charged. */
type Ad = { id: string; slot: string; title: string; body: string; cta: string; url: string; mediaUrl: string; token: string; sponsor?: string; tagline?: string; offer?: string; alt?: string; terms?: string };
const said = (a: Ad, type: 'impression' | 'click') => void fetch(`${config.apiBaseUrl}/ads/web/event`, { method: 'POST', credentials: 'omit', keepalive: true, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ slot: a.slot, id: a.id, type, token: a.token }) }).catch(() => undefined);

export function SiteAd() {
  const [ad, setAd] = useState<Ad | null>(null); const box = useRef<HTMLElement>(null);
  useEffect(() => {
    let alive = true;
    appSwitches().then(s => (s?.webAds === true ? fetch(`${config.apiBaseUrl}/ads/web/web_landing`, { credentials: 'omit' }).then(r => (r.ok ? r.json() : null)) : null))
      .then(d => { if (alive && d?.ad) setAd(d.ad); }).catch(() => undefined);
    return () => { alive = false; };
  }, []);
  useEffect(() => {
    const el = box.current; if (!ad || !el) return;
    if (!('IntersectionObserver' in window)) { said(ad, 'impression'); return; }
    let wait = 0;
    const io = new IntersectionObserver(e => { clearTimeout(wait); if (e[0].isIntersecting) wait = window.setTimeout(() => { io.disconnect(); said(ad, 'impression'); }, 1000); }, { threshold: 0.5 });
    io.observe(el); return () => { clearTimeout(wait); io.disconnect(); };
  }, [ad]);
  if (!ad) return null;
  const safe = /^https:\/\//.test(ad.url) ? ad.url : undefined;
  return (
    <section ref={box} className="section site-ad" aria-label="Sponsored">
      <div className="container">
        <p className="muted">Sponsored{ad.sponsor ? ` · ${ad.sponsor}` : ''}</p>
        {ad.mediaUrl.startsWith('/media/') ? <img src={`${ad.mediaUrl}?w=960`} alt={ad.alt ?? ''} loading="lazy" style={{ display: 'block', maxWidth: '100%', maxHeight: 320, objectFit: 'contain', borderRadius: 14, marginBottom: 12 }} /> : null}
        <h3>{ad.title}</h3>
        {ad.tagline ? <p>{ad.tagline}</p> : null}
        {ad.body ? <p>{ad.body}</p> : null}
        {ad.offer ? <p><b>{ad.offer}</b></p> : null}
        {safe ? <a href={safe} rel="sponsored noopener" target="_blank" onClick={() => said(ad, 'click')}>{ad.cta || 'Learn more'}</a> : null}
        {ad.terms ? <p className="muted">{ad.terms}</p> : null}
      </div>
    </section>
  );
}
