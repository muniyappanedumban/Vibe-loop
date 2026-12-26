/* UX 55: "Updated 2 min ago" and Refresh, on every card with numbers (Fresh) and once for the whole page beside its line (PageFresh). Nothing is read again by
   itself, so what a person is looking at never moves; typing that is not saved is asked about first. */
import { useEffect, useState, useSyncExternalStore } from 'react';
import { sure } from './Ask';
import { freshText } from './freshness';
import type { PageReads } from './pageReads';

const typing = () => !!document.querySelector('.livechanges, .savebar.dirty');
function Line({ at, loading, go, what }: { at: number | null; loading?: boolean; go: () => void; what: string }) {
  const [now, setNow] = useState(Date.now()); useEffect(() => { setNow(Date.now()); const t = setInterval(() => setNow(Date.now()), 30_000); return () => clearInterval(t); }, [at]);
  const press = async () => { if (typing() && !await sure('Something on this page is typed and not saved. Read it again anyway? What you typed can be lost.')) return; go(); };
  return <span className="fresh"><small className="muted" role="status">{loading ?? !at ? 'Loading…' : at ? freshText(at, now) : 'Not loaded'}</small><button type="button" className="btn sm ghost" disabled={loading} onClick={() => void press()} aria-label={what}>Refresh</button></span>;
}
/** r: what useApi gave for the numbers in this card. */
export const Fresh = ({ r }: { r: { at: number | null; loading?: boolean; reload: () => void } }) => <Line at={r.at} loading={r.loading} go={r.reload} what="Refresh these numbers" />;
export function PageFresh({ reads }: { reads: PageReads }) {
  const s = useSyncExternalStore(reads.on, reads.get);
  return s.n && (s.at || s.loading) ? <Line at={s.at} loading={s.loading} go={() => reads.reload()} what="Refresh this page" /> : null;
}
