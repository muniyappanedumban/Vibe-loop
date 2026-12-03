/* Switching a feature on for a part of the people first (feature_registry.py). A new share needs a second member of staff; pausing and going back need one.
   A rollout only narrows: the switch itself must be on too. */
import { useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';

export type Rollout = { state?: string; pct?: number; version?: number; pending?: { pct: number; reason: string }; lastKnownGood?: { pct: number }; history?: { pct: number }[] };

export function RolloutCard({ k, r, off, reason, run }: { k: string; r: Rollout | null; off: boolean; reason: string; run: (f: () => Promise<unknown>, done: string) => Promise<unknown> }) {
  const { Card } = KIT; const [pct, setPct] = useState(String(r?.pending?.pct ?? r?.pct ?? 10)); const st = r?.state; const n = Number(pct); const good = pct.trim() !== '' && Number.isInteger(n) && n >= 0 && n <= 100;
  const base = `/admin/features/rollouts/${encodeURIComponent(k)}`;
  const go = (action: string, done: string, more: object = {}) => run(() => api(`${base}/${action}`, { method: 'POST', body: { reason, ...more } }), done);
  const b = (label: string, action: string, done: string, more?: object) => <button className="btn sm ghost" disabled={off} onClick={() => go(action, done, more)}>{label}</button>;
  return <Card title="Part of the people first">
    <p className="muted">{st && st !== 'archived' ? `${st}: ${r?.version ? `${r.pct ?? 0}% of the people have it` : 'nothing published yet'}.` : 'No rollout: everybody follows the switch itself.'}{r?.pending ? ` Waiting: ${r.pending.pct}% (${r.pending.reason}).` : ''}</p>
    {st !== 'review' ? <div className="row"><label className="small">Share of the people (%) <input type="number" min={0} max={100} value={pct} onChange={e => setPct(e.target.value)} /></label>
      <button className="btn sm" disabled={off || !good} onClick={() => run(async () => { await api(base, { method: 'PUT', body: { pct: n, reason } }); await api(`${base}/submit`, { method: 'POST', body: { reason } }); }, 'Waits for a second member of staff')}>Ask for this share</button></div> : null}
    <div className="row mt">{st === 'review' ? <>{b('Approve as the second person', 'publish', 'Published')}{b('Withdraw', 'withdraw', 'Withdrawn')}</> : null}
      {st === 'published' ? b('Pause', 'pause', 'Paused: no new people get it') : null}{st === 'paused' ? b('Continue', 'resume', 'Continues') : null}
      {st === 'published' || st === 'paused' ? <>{b('This version works well', 'mark-good', 'Remembered')}{r?.history?.length ? b(`Back to ${r.history[0].pct}%`, 'rollback', 'Went back') : null}{r?.lastKnownGood ? b(`Back to the good version (${r.lastKnownGood.pct}%)`, 'rollback', 'Went back', { to: 'good' }) : null}</> : null}
      {st === 'published' || st === 'paused' || st === 'draft' ? b('End the rollout: everybody follows the switch', 'archive', 'Ended') : null}</div></Card>;
}
