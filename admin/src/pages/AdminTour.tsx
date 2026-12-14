/* Guided tour (R67 row 65): a small box that walks a new staff member through the main pages. Started from the dashboard; it only
   opens pages (the page's own permission still applies) and changes nothing. */
import { useEffect, useState } from 'react';
import { TOUR, START, clamp, step, label, markSeen } from '../adminTour';

export function AdminTour() {
  const [i, setI] = useState<number | null>(null);
  useEffect(() => { const go = () => setI(0); addEventListener(START, go); return () => removeEventListener(START, go); }, []);
  useEffect(() => { if (i !== null) location.hash = '#/' + TOUR[i].page; }, [i]);
  useEffect(() => { if (i === null) return; const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') { markSeen(); setI(null); } }; addEventListener('keydown', esc); return () => removeEventListener('keydown', esc); }, [i]);
  const at = clamp(i); if (at === null) return null;
  const s = TOUR[at]; const end = () => { markSeen(); setI(null); };
  return <div className="tourbox" role="dialog" aria-label="Guided tour">
    <small>{label(at)}</small><b>{s.title}</b><p>{s.text}</p>
    <div className="row">
      <button className="btn sm ghost" onClick={end}>End tour</button>
      <button className="btn sm" disabled={at === 0} onClick={() => setI(step(at, -1))}>Back</button>
      {at === TOUR.length - 1 ? <button className="btn sm prism" onClick={end}>Finish</button> : <button className="btn sm prism" onClick={() => setI(step(at, 1))}>Next</button>}
    </div>
  </div>;
}
export const startTour = () => dispatchEvent(new Event(START));
