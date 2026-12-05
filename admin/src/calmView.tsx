/* L1530 moderator wellbeing (bg vibeloop8): "Calm viewing", each staff member's own choice, OFF by default, kept in this browser.
   While it is on, media under review (reports, held uploads, case files, GIF and ad review) shows blurred AND grey until it is clicked,
   one picture at a time. Off: exactly as before (held uploads and case files stay blurred-until-clicked as they always were). */
import { useEffect, useState, type CSSProperties, type ReactNode } from 'react';

const KEY = 'vl.admin.calmView', EVT = 'vl-calm-view';
const read = () => { try { return localStorage.getItem(KEY) === 'on'; } catch { return false; } };

/** Is calm viewing on for this staff member? Every screen that uses it follows a change at once. */
export function useCalm(): [boolean, (on: boolean) => void] {
  const [on, setOn] = useState(read);
  useEffect(() => { const f = () => setOn(read()); window.addEventListener(EVT, f); window.addEventListener('storage', f); return () => { window.removeEventListener(EVT, f); window.removeEventListener('storage', f); }; }, []);
  const set = (v: boolean) => { try { localStorage.setItem(KEY, v ? 'on' : 'off'); } catch { /* blocked: this page only */ } setOn(v); window.dispatchEvent(new Event(EVT)); };
  return [on, set];
}

/** The filter for media that is already blurred until clicked (held uploads, case files): grey too while calm viewing is on. */
export const heldFilter = (calm: boolean) => calm ? 'blur(14px) grayscale(1)' : 'blur(14px)';

/** Wraps one picture or video under review: blurred and grey until clicked while calm viewing is on; untouched while it is off. */
export function Calm({ children, label = 'media' }: { children: ReactNode; label?: string }) {
  const [calm] = useCalm(); const [shown, setShown] = useState(false);
  if (!calm || shown) return <>{children}</>;
  const style: CSSProperties = { filter: 'blur(14px) grayscale(1)', display: 'inline-block', cursor: 'pointer' };
  return <span role="button" tabIndex={0} aria-label={`Show the ${label}`} title="Click to show" style={style} onClick={() => setShown(true)}
    onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setShown(true); } }}><span style={{ pointerEvents: 'none' }}>{children}</span></span>;
}

/** The staff member's own switch, shown on the review screens. */
export function CalmSwitch() {
  const [on, set] = useCalm();
  return <label className="small row" style={{ gap: 6, alignItems: 'center' }}><input type="checkbox" checked={on} onChange={e => set(e.target.checked)} />Calm viewing (blur and grey until clicked)</label>;
}
