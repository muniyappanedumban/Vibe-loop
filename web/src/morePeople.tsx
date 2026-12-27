// More people on the Ads Manager plan (planSeatSteps, OFF): the number and its price before buying. The same server call and the same payment as the plan itself.
import { useEffect, useState, type ReactNode } from 'react';
import { api } from './api';
import { fits, isMore, isSeatQuote, span, within, type SeatQuote } from './planSeats';
import { Field, FormError } from './ui';

/** children: how the plan is bought without more people, as before. */
export function MorePeople({ planId, more, busy, buy, children }: { planId: string; more: unknown; busy: boolean; buy: (x: { seats: number; amount: number }) => Promise<unknown>; children: ReactNode }) {
  const [open, setOpen] = useState(false), [n, setN] = useState(0), [q, setQ] = useState<SeatQuote | null>(null), [err, setErr] = useState<string | null>(null), [turn, setTurn] = useState(0); const can = isMore(more);
  useEffect(() => {
    if (!can || !n) return; let live = true; setErr(null);
    const t = setTimeout(() => { api<unknown>(`/money/plans/${encodeURIComponent(planId)}/seats?extra=${n}`).then(r => { if (live && isSeatQuote(r)) setQ(r); else if (live) setErr("That didn't work. Try again."); }, e => { if (live) setErr(e instanceof Error ? e.message : String(e)); }); }, 300);
    return () => { live = false; clearTimeout(t); };
  }, [can, n, planId, turn]);
  if (!can) return <>{children}</>;
  const now = fits(q, n) ? q : null;
  return <>{open && n > 0 ? null : children}
    {!open ? <button className="btn" onClick={() => setOpen(true)}>Add more people</button> : <div className="mt"><h3>More people on this plan</h3>
      {more.included ? <p className="muted small">In the plan already: {more.included}</p> : null}
      <ul>{more.steps.map(s => <li key={s.from}>{span(s)}: {s.price.display} for each</li>)}</ul>
      {more.steps.length > 1 ? <p className="muted small">{more.kind === 'volume' ? 'The price of the step you reach counts for all of them.' : 'Each price counts for the people inside its step.'}</p> : null}
      <Field label={`How many more people, up to ${more.most}`}><input inputMode="numeric" maxLength={3} value={n ? String(n) : ''} placeholder="0" onChange={e => setN(within(Number(e.target.value.replace(/\D/g, '')), more.most))} /></Field>
      {n ? <p role="status">{now ? `${n} more ${n === 1 ? 'person' : 'people'}: ${now.seats.display}` : err ? '' : 'Counting the price…'}</p> : null}
      <FormError err={err} />
      <div className="row">{n ? <button className="btn btn--primary" disabled={busy || !now} onClick={() => { if (now) void buy({ seats: n, amount: now.amount }).then(() => setTurn(x => x + 1)); }}>{busy ? 'Opening…' : now ? `Pay ${now.display}` : 'Pay'}</button> : null}
        {err ? <button className="btn" onClick={() => setTurn(x => x + 1)}>Try again</button> : null}
        <button className="btn" onClick={() => { setN(0); setErr(null); setOpen(false); }}>Without more people</button></div></div>}</>;
}
