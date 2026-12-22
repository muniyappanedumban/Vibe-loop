import { useEffect, useState } from 'react';
import { config } from '../config';

/** vl9 21 Dec: the home page's door to the public video pages (/_site/watch, same look). Shown only while the admin has
 * the public video pages on: the server answers 404 while they are off, and then nothing is drawn. No API address (a copy without one, CI): not asked at all. */
const TOPICS = ['Music', 'Comedy', 'Food', 'Travel', 'Sports', 'Tech', 'Movies', 'Education'];
export function WatchStrip() {
  const base = `${config.apiBaseUrl}/_site`; const [open, setOpen] = useState(false);
  useEffect(() => { if (!config.apiBaseUrl) return; let alive = true; fetch(`${base}/watch`).then(r => alive && setOpen(r.ok)).catch(() => undefined); return () => { alive = false; }; }, [base]);
  if (!open) return null;
  return (
    <section className="section watch-strip" aria-labelledby="watch-title">
      <div className="container">
        <h2 id="watch-title">Watch on LoopVib</h2>
        <p className="muted">Public videos from people across India. Open one to play it, no account needed.</p>
        <nav className="watch-strip__chips" aria-label="Video topics">
          <a href={`${base}/watch`}>All</a>
          <a href={`${base}/trending`}>Trending</a>
          {TOPICS.map(t => <a key={t} href={`${base}/c/${encodeURIComponent(t)}`}>{t}</a>)}
        </nav>
      </div>
    </section>
  );
}
