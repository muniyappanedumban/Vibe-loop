import { useCallback, useEffect, useState, type ReactNode } from 'react';
import { ApiError } from './api';

/** Loads data with loading / error / retry states. `reload` re-runs the loader. */
export function useLoad<T>(fn: () => Promise<T>, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const run = useCallback(fn, deps);
  const reload = useCallback(() => {
    setLoading(true); setError(null);
    run().then(d => setData(d)).catch(e => setError(e instanceof ApiError ? e : new ApiError(String(e), 0))).finally(() => setLoading(false));
  }, [run]);
  useEffect(() => { reload(); }, [reload]);
  return { data, error, loading, reload, setData };
}

export function Loading({ label = 'Loading…', rows = 0 }: { label?: string; rows?: number }) {
  if (rows > 0) return <div className="skel" role="status" aria-live="polite" aria-label={label}><span className="skel__row skel__row--wide" aria-hidden="true" />{Array.from({ length: rows }, (_, i) => <span key={i} className="skel__row" aria-hidden="true" />)}</div>;
  return <div className="state" role="status" aria-live="polite"><span className="spin" aria-hidden="true" />{label}</div>;
}
export function ErrorBox({ error, retry }: { error: ApiError | Error; retry?: () => void }) {
  const status = (error as ApiError).status;
  const text = status === 403 ? `You don’t have access to this. ${error.message}` : error.message;
  return <div className="state state--err" role="alert"><p>{text}</p>{retry && <button className="btn" onClick={retry}>Try again</button>}</div>;
}
export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return <div className="state state--empty"><h3>{title}</h3>{children}</div>;
}
/** Renders loading / error / content for a useLoad result. */
export function Gate<T>({ q, children }: { q: { data: T | null; error: ApiError | null; loading: boolean; reload: () => void }; children: (d: T) => ReactNode }) {
  if (q.error) return <ErrorBox error={q.error} retry={q.reload} />;
  if (q.loading && q.data == null) return <Loading rows={5} />;      // the shape of the list or dashboard, not a lone spinner
  return q.data == null ? null : <>{children(q.data)}</>;
}

/** Runs an action with busy + error state; returns true on success. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const run = useCallback(async (f: () => Promise<unknown>) => {
    setBusy(true); setErr(null);
    try { await f(); return true; } catch (e) { setErr(e instanceof Error ? e.message : String(e)); return false; } finally { setBusy(false); }
  }, []);
  return { busy, err, run, setErr };
}
export const FormError = ({ err }: { err: string | null }) => err ? <p className="form-err" role="alert">{err}</p> : null;

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return <label className="field"><span className="field__label">{label}</span>{children}{hint && <span className="field__hint">{hint}</span>}</label>;
}

const STATUS_TONE: Record<string, string> = { draft: 'muted', pending: 'warn', changes: 'warn', rejected: 'bad', approved: 'ok', active: 'ok', paused: 'warn',
  completed: 'muted', cancelled: 'muted', verified: 'ok', unverified: 'warn', suspended: 'bad' };
const STATUS_TEXT: Record<string, string> = { pending: 'In review', changes: 'Changes requested', approved: 'Approved · scheduled', active: 'Running' };
export const Status = ({ s }: { s: string }) => <span className={`pill pill--${STATUS_TONE[s] ?? 'muted'}`}>{STATUS_TEXT[s] ?? s.replace(/_/g, ' ')}</span>;

export function Stat({ label, value, note }: { label: string; value: ReactNode; note?: string }) {
  return <div className="stat"><span className="stat__label">{label}</span><span className="stat__value">{value}</span>{note && <span className="stat__note">{note}</span>}</div>;
}
