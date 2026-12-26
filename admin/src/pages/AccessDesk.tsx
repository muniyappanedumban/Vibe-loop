/* R136 items 1-2 and R132 screen 57: who may use which feature, why someone can or can't, and wallet credits (not cash; larger changes wait for a
   second finance person). Server: vibeloop2's access.py (features.access_v2) and wallet.py (features.wallet), both OFF. */
import { PersonBox } from './PersonBox';
import { ask as question } from '../Ask';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { ShortIds, WalletFix } from './StaffTools';
import { PersonGroups, WalletGiven, WhoseNumber } from './SmallCards';
import { AccessRequests } from './AccessRequests';
import { PointsCard } from './PointsCard';
import { InviteAsks } from './ListDesks';
import { istToMs } from '../schedules';
import { EMPTY, MODELS, SUBJECTS, WHY, creditProblem, grantBody, hasUses, stateOf, timesWords, type Credit, type Grant } from '../accessGrants';
import { Off } from '../TurnOn';
import { FeatureCard } from './FeatureCard';
import { GroupPick, useGroupWords } from './GroupPick';

const day = (t: number | null) => (t ? new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' }) : 'no end');
const MODES: [string, string][] = [['both', 'Glow and Hush'], ['glow', 'Glow'], ['hush', 'Hush']];
const key = () => crypto.randomUUID();

export function AccessDesk() {
  const { Card, Pill } = KIT;
  const rules = useApi<{ items: Grant[] }>('/admin/access/grants'), items = rules.data?.items; const feats = (useApi<{ key: string }[]>('/admin/features/registry').data ?? []).map(x => x.key).sort(); const [f, setF] = useState(EMPTY); const [ends, setEnds] = useState(''); const [starts, setStarts] = useState('');
  const [ask, setAsk] = useState({ user: '', feature: '', mode: 'glow' }); const [said, setSaid] = useState<string | null>(null);
  const inWords = useGroupWords((items ?? []).filter(x => x.subject === 'group').map(x => x.subjectId)); const [c, setC] = useState<Credit>({ uid: '', kind: 'credit', amount: '', reason: '' }); const [idem, setIdem] = useState(key);
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const run = async (fn: () => Promise<void>) => { setBusy(true); setMsg(null); try { await fn(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const add = () => { const r = grantBody(f, istToMs(ends), Date.now(), istToMs(starts)); if (r.problem) { setMsg(r.problem); return; }
    run(async () => { await api('/admin/access/grants', { method: 'POST', body: r.body }); setF(EMPTY); setEnds(''); setStarts(''); rules.reload(); setMsg('Saved successfully.'); }); };
  const end = async (g: Grant) => { const why = (await question('Why does this end? (5 characters or more)') ?? '').trim(); if (why.length < 5) return;
    run(async () => { await api(`/admin/access/grants/${encodeURIComponent(g.id)}?reason=${encodeURIComponent(why)}`, { method: 'DELETE' }); rules.reload(); setMsg('Ended'); }); };
  const explain = () => run(async () => { setSaid(null); const r = await api<{ allowed: boolean; why: string }>(`/admin/access/explain?user=${encodeURIComponent(ask.user.trim())}&feature=${encodeURIComponent(ask.feature.trim())}&mode=${ask.mode}`);
    setSaid(`${r.allowed ? 'Yes' : 'No'}: ${WHY[r.why] ?? r.why}.`); });
  // One key per exact change: pressing again after a lost answer never adds twice; editing anything is a new change.
  const edit = (x: Partial<Credit>) => { setC({ ...c, ...x }); setIdem(key()); };
  const credit = () => { const p = creditProblem(c); if (p) { setMsg(p); return; }
    run(async () => { const r = await api<{ balance: number }>(`/admin/wallet/${encodeURIComponent(c.uid.trim())}/adjust`, { method: 'POST', body: { kind: c.kind, amount: Number(c.amount), reason: c.reason.trim(), idemKey: idem } });
      edit({ amount: '', reason: '' }); setMsg(`Saved. They now have ${r.balance} wallet credits.`); }); };
  const sel = (label: string, v: string, opts: [string, string][], set: (v: string) => void) => <select aria-label={label} value={v} onChange={e => set(e.target.value)}>{opts.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>;
  return <div className="grid">
    {msg ? <p className="small" role="status">{msg}</p> : null}
    {rules.error ? <Off r={rules} /> : null}
    <datalist id="access-features">{feats.map(x => <option key={x} value={x} />)}</datalist>
    <FeatureCard />
    <Card title="Can this person use it?">
      <div className="row"><PersonBox aria-label="Person id" placeholder="Name, @name or ID" value={ask.user} onChange={e => setAsk({ ...ask, user: e.target.value })} />
        <input aria-label="Feature to check" list="access-features" placeholder="Feature" value={ask.feature} onChange={e => setAsk({ ...ask, feature: e.target.value })} />
        {sel('App to check', ask.mode, MODES.slice(1), mode => setAsk({ ...ask, mode }))}<button className="btn sm" disabled={busy || !ask.user.trim() || !ask.feature.trim()} onClick={explain}>Check</button></div>
      {said ? <p role="status">{said}</p> : null}
    </Card>
    <Card title="Give or refuse access">
      <p className="muted small">A rule for one person beats a rule for a zone or group. The law, the safety rules and a feature that is switched off always win.</p>
      <div className="row">{sel('Who', f.subject, SUBJECTS, subject => setF({ ...f, subject, subjectId: '' }))}{f.subject === 'group' ? <GroupPick value={f.subjectId} set={subjectId => setF({ ...f, subjectId })} plain /> : <input aria-label="Their id" placeholder="Their id" value={f.subjectId} onChange={e => setF({ ...f, subjectId: e.target.value })} />}
        <input aria-label="Feature" list="access-features" placeholder="Feature" value={f.feature} onChange={e => setF({ ...f, feature: e.target.value })} />{sel('App', f.mode, MODES, mode => setF({ ...f, mode }))}{sel('Access', f.model, MODELS, model => setF({ ...f, model }))}</div>
      <div className="row">{f.model === 'partial' ? <input aria-label="Parts" placeholder="Parts, separated by commas" value={f.parts} onChange={e => setF({ ...f, parts: e.target.value })} /> : null}
        {f.model === 'paid' ? <input aria-label="Price code" placeholder="Price-book code" value={f.priceCode} onChange={e => setF({ ...f, priceCode: e.target.value })} /> : null}
        {hasUses(f) ? <input aria-label="How many times for each person" inputMode="numeric" placeholder="How many times each (empty = no limit)" value={f.uses} onChange={e => setF({ ...f, uses: e.target.value })} /> : null}
        <label className="small">Starts (empty = now) <input type="datetime-local" aria-label="Starts" value={starts} onChange={e => setStarts(e.target.value)} /></label>
        <label className="small">Ends (India time, optional) <input type="datetime-local" aria-label="Ends" value={ends} onChange={e => setEnds(e.target.value)} /></label>
        <input aria-label="Reason" placeholder="Why (kept in the audit log)" maxLength={300} value={f.reason} onChange={e => setF({ ...f, reason: e.target.value })} /><button className="btn sm" disabled={busy} onClick={add}>Save</button></div>
    </Card>
    <Card title={`Access rules · ${items?.length ?? '…'}`}><div style={{ overflowX: 'auto' }}><table className="tbl"><thead><tr><th>Who</th><th>Feature</th><th>App</th><th>Access</th><th>Until</th><th>Why</th><th /></tr></thead><tbody>
      {(items ?? []).map(g => { const s = stateOf(g, Date.now()); return <tr key={g.id}><td>{SUBJECTS.find(([k]) => k === g.subject)?.[1] ?? g.subject} {g.subject === 'group' ? inWords(g.subjectId) : <code>{g.subjectId}</code>}</td><td>{g.feature}</td><td>{g.mode}</td>
        <td>{MODELS.find(([k]) => k === g.model)?.[1] ?? g.model}{g.parts?.length ? `: ${g.parts.join(', ')}` : ''}{g.uses ? `, ${timesWords(g.uses)}` : ''} <Pill tone={s === 'active' ? 'mint' : 'gray'}>{s}</Pill></td><td>{day(g.endAt)}</td><td className="small">{g.reason}</td>
        <td>{s === 'active' || s === 'not started' ? <button className="btn sm ghost" disabled={busy} onClick={() => end(g)}>End</button> : null}</td></tr>; })}
      {items && !items.length ? <tr><td colSpan={7} className="muted small">No access rules.</td></tr> : null}</tbody></table></div>
    </Card>
    <PersonGroups />
    <WhoseNumber />
    <ShortIds />
    <AccessRequests />
    <PointsCard />
    <InviteAsks />
    <Card title="Wallet credits">
      <p className="muted small">Not cash: they can't be withdrawn or sent to anyone. Points are separate. Larger changes wait for a second finance person.</p>
      <div className="row"><PersonBox aria-label="Whose credits" placeholder="Name, @name or ID" value={c.uid} onChange={e => edit({ uid: e.target.value })} />{sel('Add or take', c.kind, [['credit', 'Add'], ['debit', 'Take away']], k => edit({ kind: k as Credit['kind'] }))}
        <input aria-label="Credits" inputMode="numeric" placeholder="Credits" value={c.amount} onChange={e => edit({ amount: e.target.value })} /><input aria-label="Reason for credits" placeholder="Why" maxLength={300} value={c.reason} onChange={e => edit({ reason: e.target.value })} />
        <button className="btn sm" disabled={busy} onClick={credit}>Save</button></div>
    </Card>
    <WalletFix />
    <WalletGiven />
  </div>;
}
