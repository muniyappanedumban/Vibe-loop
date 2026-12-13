// The card on a campaign's page for R177 (budgetModel.ts). A large raise waits for a second person at LoopVib: the server answers 202.
import { useState } from 'react';
import { api, rupees } from './api';
import { ask } from './ask';
import { Field, FormError, useAction, useLoad } from './ui';
import { canChangeBudget, newBudget } from './budgetModel';

export function BudgetChange({ c, done }: { c: { id: string; status: string; budget: number; spent: number }; done: () => void }) {
  const cfg = useLoad(() => api<{ features?: Record<string, unknown> }>('/app-config').catch(() => null), []);
  const [v, setV] = useState(''); const [why, setWhy] = useState(''); const [note, setNote] = useState(''); const a = useAction();
  if (!canChangeBudget(cfg.data?.features, c.status)) return null;
  const save = () => a.run(async () => { setNote('');
    const p = newBudget(v, why, c); if (typeof p === 'string') throw new Error(p);
    if (!await ask(`Change the budget from ${rupees(c.budget)} to ${rupees(p)}? The campaign keeps running.`, 'Change budget')) return;
    const r = await api<{ approvalRequired?: boolean }>(`/business/campaigns/${c.id}/budget`, { method: 'PUT', body: { budget: p, reason: why.trim() } });
    setV(''); setWhy(''); setNote(r.approvalRequired ? 'Sent. LoopVib checks a raise this large first; the budget stays as it is until then.' : 'The budget is changed.'); if (!r.approvalRequired) done(); });
  return (
    <form className="card" data-mscreen="BudgetChange" onSubmit={e => { e.preventDefault(); save(); }}>
      <h2>Change the budget</h2>
      <p className="muted small">Now {rupees(c.budget)}, {rupees(c.spent)} spent. Only the business owner can raise it.</p>
      <div className="grid2"><Field label="New total budget (₹)"><input inputMode="decimal" value={v} onChange={e => setV(e.target.value)} required /></Field>
        <Field label="Why?"><input value={why} onChange={e => setWhy(e.target.value)} maxLength={300} required /></Field></div>
      <FormError err={a.err} />{note && !a.err && <p className="small" role="status">{note}</p>}
      <button className="btn" disabled={a.busy}>{a.busy ? 'Saving…' : 'Change budget'}</button>
    </form>
  );
}
