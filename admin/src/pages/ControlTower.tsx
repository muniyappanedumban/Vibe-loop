/* R170 VibeReach ControlTower (vibeloop3): one page over the advertising modules that already exist — GET /admin/controltower.
   The switches of the ads part are turned on and off here; every other setting is changed on its own page (campaign review, price book, zones, inventory, the product registry), so there is
   one place for every rule. House (our own products) and external (businesses) are always shown apart; house is never revenue. */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { ADS_GROUPS } from '../adsGroups';
import { actionWords, detailWords } from '../plainWords';
import { Off, SwitchRow, type Look } from '../TurnOn';

type Pool = { campaigns: number; byStatus?: Record<string, number>; impressions?: number; clicks?: number; spent?: number };
type Tower = {
  switches: { adPools: boolean; adZones: boolean; globalStop: boolean };
  HouseCampaigns: Pool; ExternalCampaigns: Pool; FreeCampaigns?: Pool;
  ZoneControl: { zones: { id: string; name: string; on: boolean }[] };
  InventoryControl: Record<string, string>;
  CampaignReview: { waiting: number };
  PaidAccessControl: { cpmRate?: number; minBudget?: number; priceSource: string };
  BudgetControl: { maxPerUserDay?: number; zoneDailyCaps: Record<string, number> };
  RevenueControl: { externalSpent: number };
  ProductRegistry: { products: Record<string, { houseCampaigns: number }> };
  AuditCenter: { recent: { at: number; actor: string; action: string; detail: string }[] };
};
const rupees = (p?: number) => p == null ? '—' : `₹${(p / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
const n = (x?: number) => (x ?? 0).toLocaleString('en-IN');
const POOL: Record<string, string> = { external: 'Businesses only', house: 'Our products only', mixed: 'Both (approved by two people)' };

/** Every switch of the ads part, by what it is about (owner's ads text of 26 Dec, section 11). One list; prices, places and checks stay on their own pages. GET /admin/turn-on?keys= */
function AllAdSwitches() {
  const { Card, Pill } = KIT; const r = useApi<{ items: Look[] }>(`/admin/turn-on?keys=${ADS_GROUPS.flatMap(g => g.keys).join(',')}`); const [q, setQ] = useState('');
  if (r.error) return <Card title="All ad switches"><Off r={r} /></Card>;
  if (!r.data) return <Card title="All ad switches"><p className="loading">Loading…</p></Card>;
  const by = new Map(r.data.items.map(x => [x.key, x])), find = q.trim().toLowerCase(); const fits = (x: Look) => !find || `${x.name} ${x.purpose ?? ''} ${x.key}`.toLowerCase().includes(find);
  const groups = ADS_GROUPS.map(g => ({ ...g, all: g.keys.flatMap(k => by.get(k) ?? []) })).map(g => ({ ...g, rows: g.all.filter(fits) })).filter(g => g.rows.length);
  return <Card title="All ad switches" extra={<input type="search" aria-label="Find an ad switch" placeholder="Find an ad switch" value={q} onChange={e => setQ(e.target.value)} />}>
    <p className="muted">Ads are optional for everyone. A switch works for the app, the website and the server together. To switch a part for one person, one state or one plan, open <a className="link" href="#/switchdesk">Switch desk</a>.</p>
    {groups.map(g => <details key={g.id + (find ? 'f' : '')} open={!!find || undefined}><summary style={{ padding: '6px 0' }}><b>{g.name}</b> <Pill tone={g.all.some(x => x.on) ? 'mint' : 'gray'}>{g.all.filter(x => x.on).length} of {g.all.length} on</Pill><small className="muted"> {g.says}</small></summary>
      {g.rows.map(x => <SwitchRow key={x.key} d={x} reload={r.reload} />)}
      <p className="small">Settings: {g.pages.map(([k, name], i) => <span key={k}>{i ? ' · ' : ''}<a className="link" href={`#/${k}`}>{name}</a></span>)}</p></details>)}
    {!groups.length ? <p className="empty">No ad switch has these words.</p> : null}</Card>;
}

export function ControlTower() {
  const { Card, Pill } = KIT;
  const [t, setT] = useState<Tower | null>(null); const [err, setErr] = useState<string | null>(null);
  const load = useCallback(async () => { try { setT(await api<Tower>('/admin/controltower')); setErr(null); } catch (e) { setErr((e as Error).message); } }, []);
  useEffect(() => { void load(); }, [load]);
  if (err) return <p className="small" role="alert">{err} <button className="btn sm" onClick={() => void load()}>Try again</button></p>;
  if (!t) return <p className="muted">Loading…</p>;
  const pool = (title: string, p: Pool, money: boolean) => <Card title={title}>
    <p>{n(p.campaigns)} campaigns · {n(p.impressions)} impressions · {n(p.clicks)} clicks{money ? ` · ${rupees(p.spent)} spent` : ' · never charged'}</p>
    {p.byStatus && Object.keys(p.byStatus).length ? <p className="muted small">{Object.entries(p.byStatus).map(([s, k]) => `${s} ${k}`).join(' · ')}</p> : null}
  </Card>;
  return <div className="grid">
    <AllAdSwitches />
    <Card title="Running now">
      <p><Pill tone={t.switches.adPools ? 'mint' : 'muted'}>House and external {t.switches.adPools ? 'on' : 'off'}</Pill>{' '}
        <Pill tone={t.switches.adZones ? 'mint' : 'muted'}>Zones {t.switches.adZones ? 'on' : 'off'}</Pill>{' '}
        <Pill tone={t.switches.globalStop ? 'amber' : 'muted'}>{t.switches.globalStop ? 'All ads stopped' : 'Ads not stopped'}</Pill></p>
      <p className="muted small">Each switch is changed in <a className="link" href="#/switches">All switches</a>; the global stop on the Reach stop page.</p>
    </Card>
    {pool('Our products (house)', t.HouseCampaigns, false)}
    {pool('Businesses (external)', t.ExternalCampaigns, true)}
    {t.FreeCampaigns ? pool('Free ads of people and businesses', t.FreeCampaigns, false) : null}
    <Card title="Review"><p>{n(t.CampaignReview.waiting)} campaigns waiting for review</p></Card>
    <Card title="Where each placement's ads come from">
      {Object.keys(t.InventoryControl).length ? <table className="tbl"><thead><tr><th>Placement</th><th>Serves</th></tr></thead>
        <tbody>{Object.entries(t.InventoryControl).map(([p, v]) => <tr key={p}><td>{p.replace(/_/g, ' ')}</td><td>{POOL[v] ?? v}</td></tr>)}</tbody></table>
        : <p className="muted">No placements.</p>}
    </Card>
    <Card title="Zones">
      {t.ZoneControl.zones.length ? <ul>{t.ZoneControl.zones.map(z => <li key={z.id}>{z.name} <span className="muted small">{z.id}</span> {z.on ? <Pill tone="mint">on</Pill> : <Pill tone="muted">off</Pill>}</li>)}</ul>
        : <p className="muted">No zones yet. A new zone is always saved off.</p>}
    </Card>
    <Card title="Prices and budgets">
      <p>{rupees(t.PaidAccessControl.cpmRate)} per 1,000 impressions · minimum budget {rupees(t.PaidAccessControl.minBudget)} · from the {t.PaidAccessControl.priceSource}</p>
      <p className="muted small">At most {n(t.BudgetControl.maxPerUserDay)} ads per person a day.{Object.keys(t.BudgetControl.zoneDailyCaps).length ? ` Zone caps: ${Object.entries(t.BudgetControl.zoneDailyCaps).map(([z, c]) => `${z} ${n(c)}`).join(', ')}.` : ''}</p>
      <p className="muted small">Spent by businesses so far: {rupees(t.RevenueControl.externalSpent)}. House campaigns are never counted as revenue.</p>
    </Card>
    <Card title="Recent changes">
      {t.AuditCenter.recent.length ? <table className="tbl"><thead><tr><th>When</th><th>Who</th><th>What</th></tr></thead><tbody>
        {t.AuditCenter.recent.map((r, i) => <tr key={i}><td>{new Date(r.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })}</td><td>{r.actor}</td><td title={`${r.action} ${r.detail}`}>{actionWords(r.action)} <span className="muted small">{detailWords(r.detail)}</span></td></tr>)}</tbody></table>
        : <p className="muted">Nothing changed yet.</p>}
    </Card>
  </div>;
}
