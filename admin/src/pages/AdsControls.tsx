/* Ads controls (owner decision 28 Nov 2026): every ad surface on and off from admin, for Glow and Hush separately.
   Reads and writes /admin/ads/policy (routes_advertisers.put_policy, audited, finance permission). Hush has a master
   switch plus one per place, all off by default; the server never serves an ad inside a chat, call, Vault, payment,
   security, support or sign-in screen whatever is set here, and only to known adults in Hush. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { ask, sure } from '../Ask';

type Policy = { placements: string[]; hushAds?: boolean; hushPlacements?: Record<string, boolean>; maxPerUserDay: number; maxPerSession: number; minSpacing: number; requireVerified: boolean };
const GLOW = [['feed', 'Home feed'], ['explore', 'Explore'], ['flicks', 'Between Flicks'], ['blinks', 'Between Blinks']] as const;
const HUSH = [['hush_inbox', 'Chat list'], ['hush_moods', 'Between Moods'], ['hush_channels', 'Channels discovery'], ['hush_directory', 'Business directory']] as const;

export function AdsControls() {
  const { Card, Toggle, Pill } = KIT;
  const q = useApi<Policy>('/admin/ads/policy'); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  /** Hush changes need a reason (≥ 5 characters) for the audit log (server rule, vibeloop3 #487). */
  const askReason = async (what: string) => { const r = await ask(`Reason for changing ${what} (kept in the audit log)`); return r && r.trim().length >= 5 ? r.trim() : null; };
  const save = async (patch: Partial<Policy> & { reason?: string }, what: string) => {
    setBusy(true); setMsg(null);
    try { await api('/admin/ads/policy', { method: 'PUT', body: patch }); setMsg(`${what} saved`); q.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };
  const p = q.data;
  if (!p) return <Card title="Ad switches">{q.error ? <p className="small">Couldn't load the ad settings: {String(q.error)}</p> : <p className="small">Loading…</p>}</Card>;
  const glowOn = (k: string) => p.placements.includes(k);
  const hushOn = (k: string) => !!p.hushPlacements?.[k];
  return (
    <Card title="Ad switches" extra={<Pill tone={p.hushAds ? 'amber' : 'gray'}>{p.hushAds ? 'Hush ads on' : 'Hush ads off'}</Pill>}>
      {msg ? <p className="small" role="status">{msg}</p> : null}
      <h4>Glow</h4>
      {GLOW.map(([k, label]) => <div key={k} className="frow"><div className="grow"><b>{label}</b><small>{k}</small></div>
        <Toggle disabled={busy} label={`Glow ${label}`} on={glowOn(k)} onClick={() => {
          const next = glowOn(k) ? p.placements.filter(x => x !== k) : [...p.placements, k];
          if (!next.length) { setMsg('Keep at least one Glow place on, or use the master ads switch in Money switches to stop all ads.'); return; }
          save({ placements: next }, `Glow ${label}`);
        }} /></div>)}
      <h4 className="mt">Hush</h4>
      <div className="frow"><div className="grow"><b>All Hush ads</b><small>Master switch. When off, no Hush place shows ads whatever is set below.</small></div>
        <Toggle danger disabled={busy} label="All Hush ads" on={!!p.hushAds} onClick={async () => {
          if (!p.hushAds && !await sure('Turn on Hush ads? They go live for known adults on the Hush places switched on below. Only do this after the Hush ads safety sign-off.')) return;
          const reason = await askReason('the Hush master switch'); if (!reason) { setMsg('Not changed: a reason of at least 5 characters is needed.'); return; }
          save({ hushAds: !p.hushAds, reason }, 'Hush master switch');
        }} /></div>
      {HUSH.map(([k, label]) => <div key={k} className="frow"><div className="grow"><b>{label}</b><small>{k}{!p.hushAds ? ' · inactive while the master switch is off' : ''}</small></div>
        <Toggle disabled={busy} label={`Hush ${label}`} on={hushOn(k)} onClick={async () => {
          const reason = await askReason(`Hush ${label}`); if (!reason) { setMsg('Not changed: a reason of at least 5 characters is needed.'); return; }
          save({ hushPlacements: { [k]: !hushOn(k) }, reason }, `Hush ${label}`);
        }} /></div>)}
      <p className="small mt">Never inside a chat, call, Vault, payment, security, support or sign-in screen. Hush ads go only to people known to be adults and never use what they write, who they talk to or their contacts. Every change is in the audit log.</p>
      <h4 className="mt">Limits</h4>
      <p className="small">At most {p.maxPerUserDay} ads per person per day · {p.maxPerSession} per session · at least {p.minSpacing} items between ads · {p.requireVerified ? 'verified advertisers only' : 'any advertiser'}.</p>
    </Card>
  );
}
