/* R132 screens 16 and 38 and the R123 rules editor: which seals exist and where they show, plan lengths, and what each activity needs.
   Server: trust.py PUT /admin/trust/rules (needs config). Seals on ads: the ad's business shows them (trust.ad_seals). Screen 16's activities show only when the server sends them. */
import { useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { ITEMS, NOT_ASKED_YET, PURPOSES, SEALS, levels, needsText, withRule, type Activity, type Level, type Rules, type Seal, type Sides } from '../trustRules';

const LEVEL_TEXT: Record<Level, string> = { off: 'Not asked', optional: 'Optional', needed: 'Needed' };
type Cfg = { rules?: Rules; seals?: Record<string, Seal>; lengths?: Record<string, boolean>; activityList?: Activity[]; activities?: Record<string, Sides> };

export function TrustRules({ cfg, busy, save }: { cfg: Cfg; busy: boolean; save: (body: () => Promise<object>) => void }) {
  const { Card, Toggle } = KIT; const [who, setWho] = useState('business');
  const rule = (item: string, side: 'glow' | 'hush', l: Level) => save(async () => ({ rules: withRule((await api<Cfg>('/admin/trust/rules')).rules ?? {}, who, item, side, l) }));   // read again: another admin's change stays
  return <>
    <Card title="Seal types">
      <table className="tbl stack"><thead><tr><th>Seal</th><th>For</th><th>On</th><th>Glow</th><th>Hush</th><th>Ads</th><th>Two people approve</th></tr></thead><tbody>
        {SEALS.map(([t, name, f]) => { const s = cfg.seals?.[t]; return <tr key={t}><td>{name}</td><td>{f}</td>{(['enabled', 'glow', 'hush', 'ads', 'two'] as const).map(k => <td key={k} data-l={{ enabled: 'On', glow: 'Glow', hush: 'Hush', ads: 'Ads', two: 'Two people approve' }[k]}>
          <Toggle label={`${name}: ${k === 'enabled' ? 'on' : k === 'two' ? 'two people approve' : k}`} on={!!s?.[k]} disabled={busy} onClick={() => save(async () => ({ seals: { [t]: { [k]: !s?.[k] } } }))} /></td>)}</tr>; })}</tbody></table>
      <p className="small">Plan lengths people can choose</p>
      <div className="row">{['1', '3', '6', '12'].map(m => <span key={m} className="row"><span className="small">{m === '1' ? '1 month' : `${m} months`}</span>
        <Toggle label={`Plan length ${m} months`} on={!!cfg.lengths?.[m]} disabled={busy} onClick={() => save(async () => ({ lengths: { [m]: !cfg.lengths?.[m] } }))} /></span>)}</div>
    </Card>
    {cfg.activityList?.length ? <Card title="Checks per activity">
      <p className="muted small">What people must prove before they can start each activity. Everything starts as "Not asked". "Needed" in Glow or Hush asks everyone who starts this activity. Needed applies when someone starts something new: a payout, product, job, event, membership or kind of advertiser. What people already have on VibeLoop stays as it is.</p>
      <table className="tbl stack"><thead><tr><th>Activity</th><th>What proves it</th><th>Glow</th><th>Hush</th></tr></thead><tbody>
        {cfg.activityList.map(a => <tr key={a.id}><td>{a.name}{NOT_ASKED_YET.includes(a.id) ? <div className="muted small">Saved, but not asked anywhere yet</div> : null}</td>
          <td>{a.blocked ? 'Not allowed' : needsText(a.needs)}</td>{(['glow', 'hush'] as const).map(side => <td key={side} data-l={side === 'glow' ? 'Glow' : 'Hush'}>
          <select aria-label={`${a.name} in ${side}`} disabled={busy || a.blocked} value={cfg.activities?.[a.id]?.[side] ?? 'off'} onChange={e => save(async () => ({ activities: { [a.id]: { [side]: e.target.value } } }))}>
            {(['off', 'optional', 'needed'] as const).map(x => <option key={x} value={x}>{LEVEL_TEXT[x]}</option>)}</select></td>)}</tr>)}</tbody></table>
    </Card> : null}
    <Card title="Checks per kind of account">
      <p className="muted small">"Just me" never needs anything. GST, Udyam and anything paid can never be needed.</p>
      <select aria-label="Kind of account" value={who} onChange={e => setWho(e.target.value)}>{PURPOSES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
      <table className="tbl stack"><thead><tr><th>Document or check</th><th>Glow</th><th>Hush</th></tr></thead><tbody>
        {ITEMS.map(([i, l]) => <tr key={i}><td>{l}</td>{(['glow', 'hush'] as const).map(side => <td key={side} data-l={side === 'glow' ? 'Glow' : 'Hush'}>
          <select aria-label={`${l} in ${side}`} disabled={busy} value={cfg.rules?.[who]?.[i]?.[side] ?? 'off'} onChange={e => rule(i, side, e.target.value as Level)}>
            {levels(who, i).map(x => <option key={x} value={x}>{LEVEL_TEXT[x]}</option>)}</select></td>)}</tr>)}</tbody></table>
    </Card>
  </>;
}
