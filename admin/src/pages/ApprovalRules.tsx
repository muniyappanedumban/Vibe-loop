/* What needs a second person (GET/PUT /admin/approvals/settings). Loosening it waits for a second person itself: the server decides. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { sure } from '../Ask';
import { Got } from './Figures';
import { useRun } from './SmallCards';

type Rules = Record<string, boolean | number>;
const TICKS: [string, string, string][] = [
  ['commissionRules', 'Commission rules', 'every change'], ['taxSettings', 'Tax settings', 'GSTIN, rate and state'], ['feeSwitches', 'Platform fee and money switches', 'the fee, payouts, publishing and AI generation'],
  ['publicPosts', 'What reaches many people', 'announcements, house ads, promos and brand drops; safety notices never wait'],
];
const SUMS: [string, string][] = [['adjustmentAbove', 'Ledger corrections above'], ['refundAbove', 'Refunds from'], ['payoutAbove', 'Payouts from']];

export function ApprovalRules() {
  const { Card, Toggle } = KIT; const r = useApi<Rules>('/admin/approvals/settings'); const me = useApi<{ perms: string[] }>('/admin/me/permissions'); const can = !!me.data?.perms.includes('finance.write');
  const [f, setF] = useState<Record<string, string>>({}); const { busy, run, said } = useRun(() => { setF({}); r.reload(); });
  const put = (body: Rules) => run(async () => { await api('/admin/approvals/settings', { method: 'PUT', body }); return 'Saved successfully.'; });
  const main = async (on: boolean) => { if (await sure(on ? 'Turn approvals on? You need a second person with the Finance permission: nobody can approve their own request, the owner too.' : 'Turn approvals off? A second person has to agree.')) void put({ enabled: on }); };
  const row = (k: string, title: string, note: string, d: Rules, tap: () => void) => <div key={k} className="frow"><span className="grow"><b>{title}</b><span className="small muted" style={{ display: 'block' }}>{note}</span></span><Toggle label={title} on={!!d[k]} disabled={busy || !can} onClick={tap} /></div>;
  const bad = Object.values(f).some(v => v.trim() === '' || !(Number(v) >= 0));
  return <Card title="What needs a second person">{said}<Got r={r}>{d => <>
    {row('enabled', 'Approvals', 'Off: only what always needs a second person waits, such as price changes.', d, () => main(!d.enabled))}
    {row('everyMoneyMove', 'Every refund and balance change', 'Refunds, corrections, points and competition rewards given by hand, whatever the amount. Works while approvals are off.', d, () => put({ everyMoneyMove: !d.everyMoneyMove }))}
    {d.enabled ? <>{TICKS.map(([k, t, n]) => row(k, t, n, d, () => put({ [k]: !d[k] })))}
      <p className="note">Always, while approvals are on: free extra days on a plan, weaker earning, payout or fraud checks, and closing a payment dispute without the bank’s decision.</p>
      <table className="stack"><tbody>{SUMS.map(([k, l]) => <tr key={k}><td><label htmlFor={`ap-${k}`}>{l} (₹)</label></td><td className="r"><input id={`ap-${k}`} type="number" min={0} step="any" style={{ width: 130 }} disabled={!can} value={f[k] ?? String(Number(d[k]) / 100)} onChange={e => setF({ ...f, [k]: e.target.value })} /></td></tr>)}
        <tr><td><label htmlFor="ap-h">A request ends after (hours)</label></td><td className="r"><input id="ap-h" type="number" min={1} max={720} style={{ width: 130 }} disabled={!can} value={f.expiryHours ?? String(d.expiryHours)} onChange={e => setF({ ...f, expiryHours: e.target.value })} /></td></tr></tbody></table>
      {can ? <button className="btn sm mt" disabled={busy || bad || !Object.keys(f).length} onClick={() => put(Object.fromEntries(Object.entries(f).map(([k, v]) => [k, k === 'expiryHours' ? Math.round(Number(v)) : Math.round(Number(v) * 100)])))}>Save</button> : null}</> : null}
  </>}</Got></Card>;
}
