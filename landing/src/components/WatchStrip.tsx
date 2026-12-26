import { useEffect, useState } from 'react';
import { appSwitches } from '../lib/assistant';

/** vl9 21 Dec: the home page's door to the public video pages (the website's own server hands /watch and the rest on to the API). Shown only
 * while the admin has them on, from the same switches the page already asked for. */
const TOPICS = ['Music', 'Comedy', 'Food', 'Travel', 'Sports', 'Tech', 'Movies', 'Education'];
export function WatchStrip() {
  const [open, setOpen] = useState(false);
  useEffect(() => { let alive = true; void appSwitches().then(s => { if (alive) setOpen(s?.['publicSite.discover'] === true); }); return () => { alive = false; }; }, []);
  if (!open) return null;
  return (
    <section className="section watch-strip" aria-labelledby="watch-title">
      <div className="container">
        <h2 id="watch-title">Watch on LoopVib</h2>
        <p className="muted">Public videos from people across India. Open one to play it, no account needed.</p>
        <nav className="watch-strip__chips" aria-label="Video topics">
          <a href="/watch">All</a>
          <a href="/trending">Trending</a>
          {TOPICS.map(t => <a key={t} href={`/c/${t}`}>{t}</a>)}
        </nav>
      </div>
    </section>
  );
}
