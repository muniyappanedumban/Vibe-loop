/* Spark Boost desk (#97): settings (on/off, price per 1,000, caps), award a free boost to a Drop or Blink (with a reason,
   always labelled "Boosted"), and list/stop boosts. Marketing permission. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';

type Settings = { enabled: boolean; maxMultiplier: number; maxPerPage: number; cpm: number; minBudget: number; maxDays: number; maxAwardImpressions: number };
type Boost = { id: string; targetKind: string; targetId: string; kind: string; status: string; multiplier: number; budget: number; spent: number; maxImpressions: number | null;
  paid: { impressions: number; reach: number }; organic: { reach: number }; startsAt: number; endsAt: number; reason: string };
type Many = { group: string; budget: number; each: number; at: number; by: string; spent: number; active: number; boosts: Boost[] };
const inr = (p?: number) => `₹${((p ?? 0) / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
const day = (t?: number) => (t ? new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata',  day: 'numeric', month: 'short' }) : '—');

export function BoostsDesk() {
  const { Card, Pill, Toggle } = KIT;
  const st = useApi<Settings>('/admin/boosts/settings'); const list = useApi<{ boosts: Boost[] }>('/admin/boosts'); const many = useApi<{ items: Many[] }>('/admin/boosts/many');
  const [s, setS] = useState<Settings | null>(null); useEffect(() => { if (st.data) setS(st.data); }, [st.data]);
  const [aw, setAw] = useState({ targetKind: 'post', targetId: '', impressions: 1000, days: 3, multiplier: 1.25, reason: '' });
  const [stopWhy, setStopWhy] = useState<Record<string, string>>({}); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<unknown>, ok: string) => { setBusy(true); setMsg(null); try { await fn(); setMsg(ok); st.reload(); list.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const num = (k: keyof Settings, label: string, scale = 1) => s ? <label className="lbl">{label}<input type="number" value={(s[k] as number) / scale} onChange={e => setS({ ...s, [k]: Number(e.target.value) * scale })} /></label> : null;
  return (
    <div className="grid">
      <Card title="Spark Boost settings" extra={s ? <Toggle label="Spark Boost on" on={s.enabled} onClick={() => setS({ ...s, enabled: !s.enabled })} /> : null}>
        {msg ? <p className="small">{msg}</p> : null}
        {!s ? <p className="muted">{st.error ?? 'Loading…'}</p> : (<>
          <div className="grid" style={{ gridTemplateColumns: 'repeat(auto-fill,minmax(200px,1fr))', gap: 12 }}>
            {num('cpm', 'Price per 1,000 boosted views (₹)', 100)}{num('minBudget', 'Minimum budget (₹)', 100)}{num('maxDays', 'Longest boost (days)')}
            {num('maxMultiplier', 'Max extra reach (×)')}{num('maxPerPage', 'Boosted items per feed page')}{num('maxAwardImpressions', 'Max awarded views')}
          </div>
          <button className="btn prism mt" disabled={busy} onClick={() => run(() => api('/admin/boosts/settings', { method: 'PUT', body: s }), 'Saved successfully.')}>Save settings</button>
          <p className="muted small">Every boosted item is labelled “Boosted” in the app, and members can hide boosts in their Feed Dial.</p>
        </>)}
      </Card>
      <Card title="Award a boost">
        <div className="row" style={{ gap: 8, flexWrap: 'wrap', alignItems: 'flex-end' }}>
          <label className="lbl">Type<select value={aw.targetKind} onChange={e => setAw({ ...aw, targetKind: e.target.value })}><option value="post">Drop</option><option value="blink">Blink</option></select></label>
          <label className="lbl">ID<input value={aw.targetId} onChange={e => setAw({ ...aw, targetId: e.target.value.trim() })} placeholder="p_… / s_…" /></label>
          <label className="lbl">Views<input type="number" value={aw.impressions} onChange={e => setAw({ ...aw, impressions: Number(e.target.value) })} /></label>
          <label className="lbl">Days<input type="number" value={aw.days} onChange={e => setAw({ ...aw, days: Number(e.target.value) })} /></label>
          <label className="lbl">Reach ×<input type="number" step="0.05" value={aw.multiplier} onChange={e => setAw({ ...aw, multiplier: Number(e.target.value) })} /></label>
          <label className="lbl">Reason (shown to the creator)<input value={aw.reason} onChange={e => setAw({ ...aw, reason: e.target.value })} placeholder="Creator spotlight" /></label>
          <button className="btn prism" disabled={busy || !aw.targetId || aw.reason.trim().length < 3} onClick={() => run(() => api('/admin/boosts/award', { method: 'POST', body: aw }), 'Boost awarded')}>Award</button>
        </div>
      </Card>
      <Card title="Boosts">
        {list.error ? <Off r={list} /> : !list.data?.boosts.length ? <p className="muted">No boosts yet.</p> : (
          <table className="mt"><thead><tr><th>Target</th><th>Kind</th><th>Paid views · reach</th><th>Organic reach</th><th>Window</th><th>Status</th><th /></tr></thead>
            <tbody>{list.data.boosts.map(b => (
              <tr key={b.id}>
                <td><code>{b.targetKind}:{b.targetId}</code></td>
                <td>{b.kind === 'awarded' ? <Pill tone="violet">awarded</Pill> : <span>{inr(b.spent)} / {inr(b.budget)}</span>}{b.reason ? <div className="small muted">{b.reason}</div> : null}</td>
                <td>{b.paid.impressions} · {b.paid.reach}</td><td>{b.organic.reach}</td>
                <td className="small">{day(b.startsAt)}–{day(b.endsAt)} · {b.multiplier}×</td>
                <td><Pill tone={b.status === 'active' ? 'green' : 'gray'}>{b.status}</Pill></td>
                <td>{b.status === 'active' ? <div className="row" style={{ gap: 6 }}><input aria-label="Reason to stop" placeholder="Reason" value={stopWhy[b.id] ?? ''} onChange={e => setStopWhy(x => ({ ...x, [b.id]: e.target.value }))} />
                  <button className="btn sm ghost" disabled={busy || (stopWhy[b.id] ?? '').trim().length < 3} onClick={() => run(() => api(`/admin/boosts/${b.id}/stop`, { method: 'POST', body: { reason: stopWhy[b.id] } }), 'Boost stopped')}>Stop</button></div> : null}</td>
              </tr>))}</tbody></table>)}
      </Card>
      <Card title="Boosted together">
        <p className="small muted">One budget split evenly over several of a person's own posts, with one receipt (the "Boost several posts at once" switch). Each post is still its own boost in the list above.</p>
        {many.error ? <Off r={many} /> : !many.data?.items.length ? <p className="muted">Nobody has boosted several posts at once yet.</p> : (
          <table className="mt"><thead><tr><th>Group</th><th>Posts</th><th>Spent / budget</th><th>Each</th><th>Active</th><th>Bought</th></tr></thead>
            <tbody>{many.data.items.map(g => (
              <tr key={g.group}><td><code>{g.group}</code></td><td>{g.boosts.length}</td><td>{inr(g.spent)} / {inr(g.budget)}</td><td>{inr(g.each)}</td>
                <td><Pill tone={g.active ? 'green' : 'gray'}>{g.active} of {g.boosts.length}</Pill></td><td className="small">{day(g.at)}</td></tr>))}</tbody></table>)}
      </Card>
    </div>
  );
}
