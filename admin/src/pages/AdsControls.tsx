/* Ads controls (owner decision 28 Nov 2026): every ad surface on and off from admin, for Glow and Hush separately.
   Reads and writes /admin/ads/policy (routes_advertisers.put_policy, kept in the history, finance permission). Hush has a master
   switch plus one per place, all off by default; the server never serves an ad inside a chat, call, Vault, payment,
   security, support or sign-in screen whatever is set here, and only to known adults in Hush. */
import { Off } from '../TurnOn';
import { noted } from '../noted';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { ask, sure } from '../Ask';

type Policy = { placements: string[]; hushAds?: boolean; hushPlacements?: Record<string, boolean>; maxPerUserDay: number; maxPerSession: number; minSpacing: number; maxBudgetRs?: number; minDays?: number; requireVerified: boolean; defaultFreqCapPerDay?: number; about?: { closed: string[]; ask: boolean } };
/** The limits an admin can change here, with the server's own ranges (routes_advertisers POLICY_RANGES). */
export const LIMITS = [['maxPerUserDay', 'Ads one person sees in a day, all advertisers together', 0, 50], ['maxPerSession', 'Ads in one visit', 0, 20], ['minSpacing', 'Posts between two ads', 3, 50], ['maxBudgetRs', 'Largest budget of one campaign in rupees (0 = no limit)', 0, 10_000_000], ['minDays', 'Fewest days a campaign runs (0 = no limit)', 0, 90],
  ['defaultFreqCapPerDay', 'Times one person sees the same campaign in a day, unless the advertiser sets fewer', 1, 50]] as const;
type LimitKey = typeof LIMITS[number][0];
const GLOW = [['feed', 'Home feed'], ['explore', 'Explore'], ['flicks', 'Between Flicks'], ['blinks', 'Between Blinks'], ['search', 'Search results'], ['video_pre', 'Before a video (skippable)'], ['video_post', 'After a video']] as const;
const HUSH = [['hush_inbox', 'Chat list'], ['hush_moods', 'Between Moods'], ['hush_channels', 'Channels discovery'], ['hush_directory', 'Business directory']] as const;

/** What an ad may be about (server ad_kinds.WORDS). Money games are refused by law whatever is set here, so they have no switch. */
export const KINDS = [['retail', 'Shops and products'], ['food', 'Food'], ['beauty', 'Beauty and clothes'], ['education', 'Education'], ['fitness', 'Fitness'], ['travel', 'Travel'], ['entertainment', 'Entertainment'], ['tech', 'Phones and computers'], ['services', 'Services'], ['local', 'Local events and news'],
  ['jobs', 'Jobs'], ['property', 'Houses, land and rent'], ['loans', 'Loans and credit'], ['alcohol', 'Alcohol'], ['dating', 'Dating'], ['finance_risky', 'High-risk investments'], ['other', 'Other things']] as const;
const KIND_NOTE: Record<string, string> = { jobs: 'Never by age or gender.', property: 'Never by age or gender.', loans: 'Never by age or gender.', alcohol: 'Adults only.', dating: 'Adults only.', finance_risky: 'Adults only. Never by age or gender.' };

export function AdsControls() {
  const { Card, Toggle, Pill } = KIT;
  const q = useApi<Policy>('/admin/ads/policy'); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  /** Hush changes need a reason (≥ 5 characters) for the audit log (server rule, vibeloop3 #487). */
  const askReason = async (what: string) => { const r = await ask(`Reason for changing ${what} (kept in the audit log)`); return r && r.trim().length >= 5 ? r.trim() : null; };
  const save = async (patch: Partial<Policy> & { reason?: string }, what: string) => {
    setBusy(true); setMsg(null);
    try { await api('/admin/ads/policy', { method: 'PUT', body: patch }); setMsg(`${what} saved`); q.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  const p = q.data; const [lim, setLim] = useState<Partial<Record<LimitKey, string>>>({});
  if (!p) return <Card title="Ad switches">{q.error ? <p className="small">Couldn't load the ad settings: {String(q.error)}</p> : <p className="small">Loading…</p>}</Card>;
  const limPatch: Partial<Record<LimitKey, number>> = {}; let limBad: string | null = null;
  for (const [k, label, lo, hi] of LIMITS) { const raw = lim[k]; if (raw === undefined || raw === '' || Number(raw) === p[k]) continue; const n = Number(raw);
    if (!Number.isInteger(n) || n < lo || n > hi) limBad = `${label}: a whole number from ${lo} to ${hi}.`; else limPatch[k] = n; }
  const glowOn = (k: string) => p.placements.includes(k);
  const hushOn = (k: string) => !!p.hushPlacements?.[k];
  return (
    <Card title="Ad switches" extra={<Pill tone={p.hushAds ? 'amber' : 'gray'}>{p.hushAds ? 'Hush ads on' : 'Hush ads off'}</Pill>}>
      {msg ? <p className="small" role="status">{msg}</p> : null}
      <h4>Glow</h4>
      {GLOW.map(([k, label]) => <div key={k} className="frow"><div className="grow"><b>{label}</b></div>
        <Toggle disabled={busy} label={`Glow ${label}`} on={glowOn(k)} onClick={() => {
          const next = glowOn(k) ? p.placements.filter(x => x !== k) : [...p.placements, k];
          if (!next.length) { setMsg('Keep at least one Glow place on, or use the master ads switch in Money switches to stop all ads.'); return; }
          save({ placements: next }, `Glow ${label}`);
        }} /></div>)}
      <p className="small muted">Off works at once, also for ads that run there now. A campaign that has only this place, and paid one price for its whole time, may need money back: Ads desk, Refund.</p>
      <h4 className="mt">Hush</h4>
      <div className="frow"><div className="grow"><b>All Hush ads</b><small>Master switch. When off, no Hush place shows ads whatever is set below.</small></div>
        <Toggle danger disabled={busy} label="All Hush ads" on={!!p.hushAds} onClick={async () => {
          if (!p.hushAds && !await sure('Turn on Hush ads? They go live for known adults on the Hush places switched on below. Only do this after the Hush ads safety sign-off.')) return;
          const reason = await askReason('the Hush master switch'); if (!reason) { setMsg('Not changed: a reason of at least 5 characters is needed.'); return; }
          save({ hushAds: !p.hushAds, reason }, 'Hush master switch');
        }} /></div>
      {HUSH.map(([k, label]) => <div key={k} className="frow"><div className="grow"><b>{label}</b>{!p.hushAds ? <small>Shows nothing while “All Hush ads” is off.</small> : null}</div>
        <Toggle disabled={busy} label={`Hush ${label}`} on={hushOn(k)} onClick={async () => {
          const reason = await noted(`Hush ${label}`);
          save({ hushPlacements: { [k]: !hushOn(k) }, reason }, `Hush ${label}`);
        }} /></div>)}
      <p className="small mt">Never inside a chat, call, Vault, payment, security, support or sign-in screen. Hush ads go only to people known to be adults and never use what they write, who they talk to or their contacts. Every change is kept in the history.</p>
      {p.about ? <><h4 className="mt">What ads may be about</h4>
        <div className="frow"><div className="grow"><b>Every ad says what it is about</b><small>Off: only an ad that chooses an age or a gender has to say it.</small></div>
          <Toggle disabled={busy} label="Every ad says what it is about" on={p.about.ask} onClick={() => save({ about: { ask: !p.about!.ask } as Policy['about'] }, 'Every ad says what it is about')} /></div>
        {KINDS.map(([k, label]) => { const open = !p.about!.closed.includes(k); return <div key={k} className="frow"><div className="grow"><b>{label}</b>{KIND_NOTE[k] ? <small>{KIND_NOTE[k]}</small> : null}</div>
          <Toggle disabled={busy} label={`Ads about ${label}`} on={open} onClick={async () => {
            if (open && !await sure(`Close ads about “${label}”? Ads of this kind that run now stop being shown at once, and their businesses are told. Nothing is deleted.`)) return;
            save({ about: { closed: open ? [...p.about!.closed, k] : p.about!.closed.filter(x => x !== k) } as Policy['about'] }, `Ads about ${label}`);
          }} /></div>; })}
        <p className="small muted">An ad that names no kind counts as what the business is. An ad that paid one price for its whole time may need money back: Ads desk, Refund. Betting and money games are never allowed.</p></> : null}
      <h4 className="mt">Limits</h4>
      {LIMITS.map(([k, label, lo, hi]) => <div key={k} className="frow"><div className="grow"><b>{label}</b><small>{lo} to {hi}{p[k] === undefined ? ' · not set here: the app default applies' : ''}</small></div>
        <input type="number" aria-label={label} min={lo} max={hi} style={{ width: 90 }} disabled={busy} value={lim[k] ?? (p[k] === undefined ? '' : String(p[k]))} onChange={e => setLim({ ...lim, [k]: e.target.value })} /></div>)}
      <div className="frow"><div className="grow"><small>{p.requireVerified ? 'Verified advertisers only.' : 'Any advertiser.'}{limBad ? ` ${limBad}` : ''}</small></div>
        <button className="btn sm prism" disabled={busy || !Object.keys(limPatch).length || !!limBad} onClick={async () => { await save(limPatch, 'Limits'); setLim({}); }}>Save limits</button></div>
      <ReachLimits />
    </Card>
  );
}

/** ads_reach limits (owner 19 Dec): the four switches themselves are in Feature controls; these are only their sizes and days. */
const REACH = [['minList', 'Smallest customer list a business sees a count for', 20, 100000], ['minSeed', 'Smallest list that can find similar people', 50, 100000],
  ['keepDays', 'Days a customer list is kept, then deleted', 1, 180], ['retargetDays', 'Most days back for showing ads again to visitors', 1, 90], ['maxHashes', 'Most customers in one list', 100, 1000000]] as const;
function ReachLimits() {
  const q = useApi<Record<string, number>>('/admin/ads-reach'); const [v, setV] = useState<Record<string, string>>({}); const [msg, setMsg] = useState<string | null>(null);
  if (!q.data) return q.error ? <Off r={q} /> : <p className="muted" role="status">Loading…</p>;
  const val = (k: string) => v[k] ?? String(q.data![k]);
  return <>
    <h4 className="mt">Customer lists, similar people, showing again</h4>
    {REACH.map(([k, label, lo, hi]) => <div key={k} className="frow"><div className="grow"><b>{label}</b><small>{lo} to {hi}</small></div>
      <input type="number" aria-label={label} min={lo} max={hi} style={{ width: 110 }} value={val(k)} onChange={e => setV({ ...v, [k]: e.target.value })} /></div>)}
    <div className="frow"><div className="grow"><small>{msg ?? 'Kept in the audit log.'}</small></div>
      <button className="btn sm prism" disabled={!Object.keys(v).length} onClick={async () => {
        try { await api('/admin/ads-reach', { method: 'PUT', body: Object.fromEntries(REACH.map(([k]) => [k, Number(val(k))])) }); setV({}); setMsg('Saved'); q.reload?.(); } catch (e) { setMsg((e as Error).message); } }}>Save</button></div>
  </>;
}
