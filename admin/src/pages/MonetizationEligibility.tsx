/* Monetization eligibility (EM-13-115): the criteria a creator must meet before earning on Glow. Same for everyone,
   cannot be bought; 18+ is fixed. Every change needs a reason and is kept in the history. Data: /admin/monetization/eligibility. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';

type C = { enabled: boolean; minAccountDays: number; minFollowers: number; minPosts: number; maxCopyrightStrikes: number; requireVerifiedEmailOrPhone: boolean; minViews30?: number; adultOnly: boolean };
const NUMS: [keyof C, string][] = [['minAccountDays', 'Days on LoopVib, at least'], ['minFollowers', 'Followers, at least'], ['minPosts', 'Posts people can see, at least'], ['maxCopyrightStrikes', 'Posts removed for copyright, at most'], ['minViews30', 'Views in the last 30 days, at least (0 = not asked)']];

export function MonetizationEligibility() {
  const { Card, Pill } = KIT;
  const q = useApi<C>('/admin/monetization/eligibility');
  const [f, setF] = useState<C | null>(null); const [reason, setReason] = useState(''); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { if (q.data) setF(q.data); }, [q.data]);
  if (q.error) return <Card title="Who may earn"><Off r={q} /><button className="btn sm" onClick={q.reload}>Try again</button></Card>;
  if (!f) return <Card title="Who may earn"><p className="muted small" role="status">Loading…</p></Card>;
  const save = async () => {
    setBusy(true); setMsg(null);
    try { const { adultOnly: _a, ...body } = f; setF(await api<C>('/admin/monetization/eligibility', { method: 'PUT', body: { ...body, reason } })); setReason(''); setMsg('Saved — creators see the new criteria right away.'); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  return (
    <Card title="Who may earn" extra={<Pill tone="violet">18+ always required</Pill>}>
      <p className="muted small">Who may earn on Glow (Props, Kiosk, Backstage Pass, paid Loops). Creators see each rule and what they still miss. Before money is paid out we also check who they are.</p>
      <label className="row"><input type="checkbox" checked={f.enabled} onChange={e => setF({ ...f, enabled: e.target.checked })} /> Ask for all of this (not ticked: every adult whose account is in order may earn)</label>
      <div className="grid2">{NUMS.map(([k, l]) => <label key={k}><span className="small">{l}</span><input type="number" min={0} value={Number(f[k] ?? 0)} onChange={e => setF({ ...f, [k]: Math.max(0, Number(e.target.value) || 0) })} /></label>)}</div>
      <label className="row"><input type="checkbox" checked={f.requireVerifiedEmailOrPhone} onChange={e => setF({ ...f, requireVerifiedEmailOrPhone: e.target.checked })} /> They must have confirmed their e-mail or phone</label>
      <label><span className="small">Reason for this change (kept in the history)</span><input value={reason} onChange={e => setReason(e.target.value)} placeholder="e.g. launch criteria approved by owner" /></label>
      <div className="row"><button className="btn sm prism" disabled={busy || reason.trim().length < 3} onClick={save}>{busy ? 'Saving…' : 'Save criteria'}</button>{msg && <span className="small" role="status">{msg}</span>}</div>
    </Card>
  );
}
