/* R26 · Ads Manager pricing: the ad lines of the ONE price book (section "ads") plus the switch that lets the Ads Manager use them.
   Edits are price-book drafts, published by a second person (server maker-checker). The switch (ads policy usePriceBook) is OFF by
   default; while it is OFF the Ads Manager keeps its own policy values (CPM rate, minimum budget) and no bid minimum applies.
   The amounts are placeholders until the owner sets the real figures; the page says so. */
import { useCallback, useEffect, useState } from 'react';
import { api, ApiError, ApprovalPending } from '../api';
import { KIT } from '../App';
import type { PriceRow } from './WorkPricing';
import { AdPlacePrices } from './OwnerPricing';
import { AdPriceAdjust } from './AdPriceAdjust';
import { AdInstalls, AdZoneRules } from './AdZoneRules';
import { HUSH_PLACES, withPlace } from '../hushAds';

type Book = { version: number; items: PriceRow[]; drafts: number };
type Window = { clickDays: number; viewDays: number };
const NEW_GOALS = ['discovery', 'enquiries', 'creator_promo', 'subscriptions', 'sales', 'conversions', 'products', 'app_engagement', 'store_visits', 'local', 'word_link'];   // server ads_goals.NEW_GOALS
type Policy = { windows?: Record<string, Window>; goalsOff?: string[]; goalsOn?: string[]; placements?: string[]; usePriceBook?: boolean; cpmRate: number; minBudget: number; fromPriceBook?: Record<string, string> };
const rs = (p: number) => `₹${(p / 100).toLocaleString('en-IN')}`;
/** The lines the Ads Manager reads when the switch is ON (same codes as the server's PRICE_BOOK_KEYS / BID_MIN_CODES). */
const USED: Record<string, string> = {
  'ads.cpm_per_1000_valid_impressions': 'Campaign CPM rate', 'ads.minimum_campaign_budget': 'Minimum campaign budget',
  'ads.cpc_per_valid_click': 'Lowest CPC bid', 'ads.cpv_per_qualified_view': 'Lowest CPV bid',
};

/* the same keys as OBJECTIVES in backend/app/ads_goals.py */
const GOALS: [string, string][] = [['reach', 'Reach'], ['engagement', 'Engagement'], ['profile_visits', 'Profile visits'], ['clicks', 'Website clicks'], ['video_views', 'Video views'], ['leads', 'Leads'],
  ['followers', 'Followers'], ['app_installs', 'App installs'], ['events', 'Events'], ['word_link', 'Comment a word (switch commentLinkAds)'],
  ['discovery', 'Product discovery'], ['enquiries', 'Business enquiries'], ['creator_promo', 'Creator promotion'], ['subscriptions', 'Subscriptions']];

export function AdsPricing() {
  const { Card, Pill, Toggle } = KIT;
  const [book, setBook] = useState<Book | null>(null); const [pol, setPol] = useState<Policy | null>(null);
  const [err, setErr] = useState<string | null>(null); const [missing, setMissing] = useState(false);
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [edit, setEdit] = useState<Record<string, string>>({});
  const load = useCallback(async () => {
    try { setBook(await api<Book>('/admin/prices')); setPol(await api<Policy>('/admin/ads/policy')); setErr(null); }
    catch (e) { if (e instanceof ApiError && (e.status === 404 || e.status === 405)) setMissing(true); else setErr((e as Error).message); }
  }, []);
  useEffect(() => { load(); }, [load]);
  const run = async (f: () => Promise<unknown>, ok: string) => {
    setBusy(true); setMsg(null);
    try { await f(); setMsg(ok); await load(); }
    catch (e) { setMsg((e as Error).message); if (e instanceof ApprovalPending) await load(); } finally { setBusy(false); }
  };

  const hushPlace = (place: string, want: boolean) => run(async () => {
    const next = withPlace((await api<Policy>('/admin/ads/policy')).placements ?? [], place, want);   // read again: another admin's change stays
    if (!next) throw new Error('At least one place must stay on');
    await api('/admin/ads/policy', { method: 'PUT', body: { placements: next } });
  }, 'Saved successfully.');

  const goal = (key: string, offer: boolean) => run(async () => {
    const pol = await api<Policy>('/admin/ads/policy');   // read again: another admin's change stays
    if (NEW_GOALS.includes(key)) {      // the R169 goals are offered each by name (policy goalsOn), never by a goalsOff list
      const on = (pol.goalsOn ?? []).filter(x => x !== key);
      await api('/admin/ads/policy', { method: 'PUT', body: { goalsOn: offer ? [...on, key] : on } }); return;
    }
    const off = (pol.goalsOff ?? []).filter(x => !NEW_GOALS.includes(x));
    await api('/admin/ads/policy', { method: 'PUT', body: { goalsOff: offer ? off.filter(x => x !== key) : [...off.filter(x => x !== key), key] } });
  }, 'Saved successfully.');

  const credit = (goal: string, w: Partial<Window>) => run(async () => {
    const now = (await api<Policy>('/admin/ads/policy')).windows ?? {};   // read again: another admin's change stays
    await api('/admin/ads/policy', { method: 'PUT', body: { windows: { ...now, [goal]: { ...(now[goal] ?? { clickDays: 7, viewDays: 1 }), ...w } } } });
  }, 'Saved successfully.');

  if (missing) return <Card title="Ads pricing"><p className="muted">The price book isn't on this server yet, so there is nothing to edit.</p></Card>;
  if (!book || !pol) return <Card title="Ads pricing"><p className="muted">{err ?? 'Loading…'}</p></Card>;
  const rows = book.items.filter(i => i.section === 'ads');
  const on = !!pol.usePriceBook;
  return (
    <div className="grid">
      <Card title="Ads Manager uses the price book" extra={<Pill tone={on ? 'mint' : 'amber'}>{on ? 'ON' : 'OFF'}</Pill>}>
        <p className="muted">OFF: the Ads Manager keeps its own CPM rate ({rs(pol.cpmRate)} per 1,000) and minimum budget ({rs(pol.minBudget)}), and no bid minimum applies.
          ON: each live line marked "used" below replaces that value. These amounts are placeholders until the owner sets the real figures.</p>
        <button className="btn sm prism" disabled={busy} onClick={() => run(() => api('/admin/ads/policy', { method: 'PUT', body: { usePriceBook: !on } }), on ? 'Switched OFF' : 'Switched ON')}>
          Turn {on ? 'OFF' : 'ON'}</button>
        {msg ? <p className="muted">{msg}</p> : null}
      </Card>
      <Card title="Ads in Hush">
        <p className="muted">Paid business ads only, and never inside chats, calls or the Vault. Nothing shows while ads are off for the first release, whatever is set here. Before you turn the first one on, check that the website's "no ads in private chats" text is still true.</p>
        {HUSH_PLACES.map(([k, l]) => { const is = !!pol.placements?.includes(k); return <div key={k} className="frow"><div className="grow">{l}</div>
          <Toggle label={`Ads in Hush: ${l}`} on={is} disabled={busy} onClick={() => hushPlace(k, !is)} /></div>; })}
      </Card>
      <Card title="Goals advertisers can pick">
        <p className="muted">A goal that is off can't be picked for a new campaign. Campaigns that were approved keep running.</p>
        {GOALS.map(([k, l]) => { const is = !pol.goalsOff?.includes(k); return <div key={k} className="frow"><div className="grow">{l}</div>
          <Toggle label={`Goal: ${l}`} on={is} disabled={busy} onClick={() => goal(k, !is)} /></div>; })}
      </Card>
      <Card title="How long an ad gets the credit">
        <p className="muted">A purchase, sign-up or install counts for an ad clicked or seen within this time. Pay-per-install and pay-per-download charges use it too. It applies to new events only.</p>
        {GOALS.map(([g, l]) => { const w = pol.windows?.[g] ?? { clickDays: 7, viewDays: 1 }; return <div key={g} className="frow"><div className="grow">{l}</div>
          <select aria-label={`${l}: days after a click`} value={w.clickDays} disabled={busy} onChange={e => credit(g, { clickDays: Number(e.target.value) })}>{[1, 2, 3, 4, 5, 6, 7].map(d => <option key={d} value={d}>{d === 1 ? '1 day' : `${d} days`} after a click</option>)}</select>
          <Toggle label={`${l}: also 1 day after only seeing it`} on={w.viewDays === 1} disabled={busy} onClick={() => credit(g, { viewDays: w.viewDays ? 0 : 1 })} /></div>; })}
      </Card>
      <Card title={`Ad rate card · price book v${book.version}`}>
        {rows.length === 0 ? <p className="muted">No ad lines in the price book.</p> : (
          <table className="tbl"><thead><tr><th>Line</th><th>Price</th><th>Live</th><th>Used by Ads Manager</th><th>Draft</th></tr></thead>
            <tbody>{rows.map(i => <tr key={i.code}>
              <td>{i.name}</td><td>{rs(i.price)}</td>
              <td>{i.active ? <Pill tone="mint">live</Pill> : <Pill tone="muted">off</Pill>}</td>
              <td>{USED[i.code] ? (on && i.active ? USED[i.code] : <span className="muted">{USED[i.code]} (not in use)</span>) : '—'}</td>
              <td>{i.draft ? <span className="muted">draft {i.draft.price != null ? rs(i.draft.price) : ''} awaiting publish</span> : (
                <span className="row">
                  <input aria-label={`New price for ${i.name} in rupees`} inputMode="decimal" style={{ width: 80 }} value={edit[i.code] ?? ''} onChange={e => setEdit({ ...edit, [i.code]: e.target.value })} />
                  <button className="btn sm ghost" disabled={busy || !(Number(edit[i.code]) >= 0) || edit[i.code] == null || edit[i.code] === ''}
                    onClick={() => run(() => api(`/admin/prices/${encodeURIComponent(i.code)}`, { method: 'PUT', body: { price: Math.round(Number(edit[i.code]) * 100) } }), 'Draft saved. Publish it on Work Pricing; a second person approves')}>Save draft</button>
                </span>)}</td>
            </tr>)}</tbody></table>)}
        <p className="muted">Drafts go live only when published and approved by a second person. The server refuses amounts the owner hasn't approved.</p>
      </Card>
      <AdPlacePrices />
      <AdPriceAdjust />
      <AdZoneRules />
      <AdInstalls />
    </div>
  );
}
