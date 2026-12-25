// Ads Manager by plan on the website (owner 17 Dec; features.adsManagerPlan, OFF). The same plan as in the app: whoever has it there has it here. The server decides.
import { api } from './api';
import { needsPlan, sayOpen, type AdsPlan } from './adsPlanModel';
import { go } from './router';
import { ErrorBox, FormError, Loading, notThere, useAction, useLoad } from './ui';

export const useAdsPlan = (on: boolean) => useLoad<AdsPlan | null>(() => on ? api<AdsPlan>('/business/ads-plan').catch(notThere) : Promise.resolve(null), [on]);

export function AdsPlanPage({ q, pay }: { q: ReturnType<typeof useAdsPlan>; pay: boolean }) {
  const buy = useAction(); const p = q.data;
  const open = (url: string) => { const w = window.open(url, '_blank'); if (!w) { window.location.assign(url); return; } w.opener = null; };
  const take = (planId: string) => buy.run(async () => {
    const r = await api<{ orderId: string; payUrl: string | null }>('/money/subscribe', { method: 'POST', body: { planId } });
    if (r.payUrl) open(r.payUrl); q.reload();
  });
  if (q.loading && !p) return <Loading rows={3} label="Loading your plan" />;
  if (q.error && !p) return <section className="page narrow"><h1>Ads Manager plan</h1><ErrorBox error={q.error} retry={q.reload} /></section>;      // not read is not the same as "no plan needed"
  if (!p || !p.on) return <section className="page narrow"><h1>Ads Manager plan</h1><p>No plan is needed right now. All your tools are open.</p></section>;
  if (p.open) return <section className="page narrow"><h1>Ads Manager plan</h1><div className="card" role="status"><h2>Your tools are open</h2><p>{sayOpen(p)}</p>
    {p.pausedAds ? <p>Your paused ads wait for you. Open each one and start it again.</p> : null}<button className="btn btn--primary" onClick={() => go('/create')}>Make a campaign</button></div></section>;
  return <section className="page narrow"><h1>Ads Manager plan</h1><p className="muted">One plan for the app and the website.</p>
    <div className="card"><ul><li>Make and change campaigns</li><li>Pictures, test ads and measuring</li><li>Use the same sign-in in the app</li></ul>{pay ? <p className="muted small">This pays for the tools only. The money for your ads stays in your ad wallet.</p> : null}{p.pausedAds ? <p className="small">Paused ads: {p.pausedAds}</p> : null}</div>
    {!p.owner ? <div className="card"><p>The owner of this business takes the plan. Then it is open for the whole team.</p></div>
      : p.waiting?.payUrl ? <div className="card"><h2>Your payment isn’t finished</h2><p className="muted small">If you have paid, it opens by itself when the bank confirms it. You never pay twice.</p>
        <div className="row"><button className="btn btn--primary" onClick={() => open(p.waiting!.payUrl!)}>Go on with the payment</button><button className="btn" onClick={q.reload}>Look again</button></div></div>
      : !pay ? <div className="card"><p>There is nothing to choose here right now. Your campaigns stay as they are.</p></div>
      : <>{p.replaces ? <p className="card">You can have one plan at a time. This one takes the place of {p.replaces}.</p> : null}
        {p.plans.map(o => <div key={o.id} className="card"><h2>{o.name}</h2><p><b>{o.price.display}</b> / {o.period}</p>{o.price.gstIncluded ? <p className="muted small">GST inside: ₹{(o.price.gstIncluded / 100).toFixed(2)} ({o.price.gstPercent}%)</p> : null}
          {o.perks.length ? <ul>{o.perks.map(x => <li key={x}>{x}</li>)}</ul> : null}<button className="btn btn--primary" disabled={buy.busy} onClick={() => take(o.id)}>{buy.busy ? 'Opening…' : `Pay ${o.price.display}`}</button></div>)}</>}
    <FormError err={buy.err} />
    <p className="small"><a href="#/campaigns">Your campaigns, results and bills</a> are always open, and so are pausing and stopping.</p></section>;
}
export { needsPlan };
