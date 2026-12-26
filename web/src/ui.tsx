import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react';
import { latestOnly, once } from './loadGuard';
import { ApiError } from './api';
import { looksDown, remembered } from './statusModel';
/** Owner GO 15 Dec (features.notifyLook, OFF): the LoopVib logo on alerts. App.tsx sets it from /app-config. */
let alertLogo = false;
export const setAlertLogo = (on: boolean) => { alertLogo = on; };
export const AlertLogo = () => alertLogo ? <img src={`${import.meta.env.BASE_URL}favicon.png`} alt="LoopVib" width={18} height={18} style={{ borderRadius: 'var(--radius)', verticalAlign: 'middle', marginRight: 6 }} /> : null;

/** Loads data with loading / error / retry states. `reload` re-runs the loader. */
/** The server has no such part (off, or not for this account): null. Anything else is a real failure and is shown with Try again. */
export const notThere = (e: unknown): null => { if (e instanceof ApiError && (e.status === 403 || e.status === 404)) return null; throw e; };
export function useLoad<T>(fn: () => Promise<T>, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const run = useCallback(fn, deps);
  const guard = useRef(latestOnly()).current;
  const reload = useCallback(() => {
    const n = guard.next(); setLoading(true); setError(null);
    run().then(d => { if (guard.current(n)) setData(d); })
      .catch(e => { if (guard.current(n)) setError(e instanceof ApiError ? e : new ApiError(String(e), 0)); })
      .finally(() => { if (guard.current(n)) setLoading(false); });
  }, [run, guard]);
  // A new key (another campaign, another filter) never shows the previous key's data while it loads.
  useEffect(() => { setData(null); reload(); }, [reload]);
  useEffect(() => { guard.start(); return () => guard.stop(); }, [guard]);      // not a one-way stop: StrictMode remounts
  return { data, error, loading, reload, setData };
}

export function Loading({ label = 'Loading…', rows = 0 }: { label?: string; rows?: number }) {
  if (rows > 0) return <div className="skel" role="status" aria-live="polite" aria-label={label}><span className="skel__row skel__row--wide" aria-hidden="true" />{Array.from({ length: rows }, (_, i) => <span key={i} className="skel__row" aria-hidden="true" />)}</div>;
  return <div className="state" role="status" aria-live="polite"><span className="spin" aria-hidden="true" />{label}</div>;
}
export function ErrorBox({ error, retry }: { error: ApiError | Error; retry?: () => void }) {
  const status = (error as ApiError).status;
  const text = status === 403 ? `You don’t have access to this. ${error.message}` : error.message;
  const down = looksDown(status) && remembered(localStorage);      // statusPage (OFF): a busy or resting service says where to look
  return <div className="state state--err" role="alert"><p><AlertLogo />{text}</p>{retry && <button className="btn" onClick={retry}>Try again</button>}{down && <p><a href="#/status">See how LoopVib is doing</a></p>}</div>;
}
export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return <div className="state state--empty"><h3>{title}</h3>{children}</div>;
}
/** Renders loading / error / content for a useLoad result. */
export function Gate<T>({ q, children }: { q: { data: T | null; error: ApiError | null; loading: boolean; reload: () => void }; children: (d: T) => ReactNode }) {
  if (q.error) return <ErrorBox error={q.error} retry={q.reload} />;
  if (q.loading && q.data == null) return <Loading rows={5} />;      // the shape of the list or dashboard, not a lone spinner
  return q.data == null ? null : <div data-mscreen="Gate" style={{ display: 'contents' }}>{children(q.data)}</div>;
}

/** India's states for a picker. A list that did not come says so beside the picker and can be asked for again: an empty picker nobody can answer is a dead end. */
export const StatesMissing = ({ q }: { q: { error: ApiError | null; loading: boolean; reload: () => void } }) => q.error && !q.loading
  ? <span className="small" role="alert">The list of states did not come. <button type="button" className="btn btn--link" onClick={q.reload}>Try again</button></span> : null;

/** Runs an action with busy + error state; returns true on success. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const single = useRef(once()).current;      // a second press while the first runs is ignored, even before the button re-renders as disabled
  const run = useCallback(async (f: () => Promise<unknown>) => {
    const r = await single(async () => {
      setBusy(true); setErr(null);
      try { await f(); return true; } catch (e) { setErr(e instanceof Error ? e.message : String(e)); return false; } finally { setBusy(false); }
    });
    return r.ran ? r.value : false;
  }, [single]);
  return { busy, err, run, setErr };
}
export const FormError = ({ err }: { err: string | null }) => err ? <p className="form-err" role="alert"><AlertLogo />{err}</p> : null;

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return <label className="field"><span className="field__label">{label}</span>{children}{hint && <span className="field__hint">{hint}</span>}</label>;
}

const STATUS_TONE: Record<string, string> = { draft: 'muted', pending: 'warn', changes: 'warn', rejected: 'bad', approved: 'ok', scheduled: 'ok', on_hold: 'bad', active: 'ok', paused: 'warn',
  completed: 'muted', cancelled: 'muted', archived: 'muted', verified: 'ok', unverified: 'warn', suspended: 'bad' };
/** R169 §2: the owner's campaign status names (Draft, Submitted, Under review, Approved, Scheduled, Active, Paused, Rejected, Completed, Suspended,
 *  Cancelled), in sentence case. "Scheduled" is an approved campaign whose start is ahead (statusOf); held by staff reads Suspended. */
export const STATUS_TEXT: Record<string, string> = { draft: 'Draft', pending: 'Under review', changes: 'Changes requested', approved: 'Approved', scheduled: 'Scheduled',
  active: 'Active', paused: 'Paused', rejected: 'Rejected', completed: 'Completed', cancelled: 'Cancelled', on_hold: 'Suspended', archived: 'Completed' };
/** The status to show for a campaign: an approved one that hasn't started yet is Scheduled. */
export const statusOf = (c: { status: string; startAt?: number | null }, now = Date.now()) => c.status === 'approved' && c.startAt != null && c.startAt > now ? 'scheduled' : c.status;
export const Status = ({ s }: { s: string }) => <span className={`pill pill--${STATUS_TONE[s] ?? 'muted'}`}>{STATUS_TEXT[s] ?? s.replace(/_/g, ' ')}</span>;

export function Stat({ label, value, note }: { label: string; value: ReactNode; note?: string }) {
  return <div className="stat"><span className="stat__label">{label}</span><span className="stat__value">{value}</span>{note && <span className="stat__note">{note}</span>}</div>;
}

/** Copy a reference (campaign ID, invoice or ticket number) for support. Shows "Copied" briefly (R72 CopiedChip motions move it). */
export function CopyButton({ text, label = 'Copy' }: { text: string; label?: string }) {
  const [done, setDone] = useState(false);
  const copy = () => { navigator.clipboard?.writeText(text).then(() => { setDone(true); setTimeout(() => setDone(false), 1500); }).catch(() => undefined); };
  return <span className="copy"><button type="button" className="btn btn--link btn--sm" onClick={copy} aria-label={`${label}: ${text}`}>{label}</button>{done ? <span className="copied" role="status">Copied</span> : null}</span>;
}
