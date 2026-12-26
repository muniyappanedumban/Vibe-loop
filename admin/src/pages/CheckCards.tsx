/* Small staff cards whose server had no button (vibeloop4, 26 Dec), each on the page it belongs to:
   the state of the translation service (Translations), whether the app and the server read the switches alike (Settings health), one person's service credits (One person's billing),
   older Blink pictures to mend (System check), an approved check looked at again (Trust desk), a new short ID (Access), the people left out of a rollout to compare (Switch desk),
   the pictures somebody added to a report (Moderation), the messages of a match room (Match Vibes). Every address checks the rights and the reason again. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { sure } from '../Ask';
import { codeWord } from '../plainWords';
import { SwitchHere } from '../TurnOn';
import { Got } from './Figures';
import type { Rollout } from './RolloutCard';
import { useRun, why, With } from './SmallCards';

const num = (n: number) => n.toLocaleString('en-IN');
const rupees = (paise: number) => (paise / 100).toLocaleString('en-IN', { style: 'currency', currency: 'INR' });
const at = (ms: number) => new Date(ms).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });

/* ---- Translations page ---- */
type Service = { on: boolean; engine: boolean; languages: string[]; perDay: number; address: string; second?: { here: boolean; waits: string } };
export const TranslateService = () => <With perm="config.read"><TranslateCard /></With>;
function TranslateCard() {
  const { Card, Pill } = KIT; const r = useApi<Service>('/admin/translation');
  return <Card title="Translating messages and posts" extra={r.data ? <Pill tone={r.data.engine ? 'mint' : 'amber'}>{r.data.engine ? 'service is set up' : 'service isn’t set up'}</Pill> : null}><SwitchHere k="translation" />
    <Got r={r}>{d => <><p className="small">{d.languages.length} languages, at most {num(d.perDay)} texts a day for each person.</p>
      {d.engine ? null : <p className="note">Nobody can translate until the server knows its own translation service. Setting: <code>{d.address}</code></p>}
      <SwitchHere k="secondVoice" />{d.second ? <p className="small">{d.second.here ? 'The second reading voice is on the server, in English and Hindi. It is one free program; the usual voice takes over when it fails.' : `The second reading voice waits for: ${d.second.waits}. Until then people hear the usual voice.`}</p> : null}</>}</Got></Card>;
}

/* ---- Settings health page ---- */
type Agree = { version: number; cachedVersion: number | null; sameVersion: boolean; switches: number; disagree: string[]; ok: boolean; locked: string[] };
export const SwitchAgreement = () => <With perm="config.read"><AgreementCard /></With>;
function AgreementCard() {
  const { Card, Pill } = KIT; const r = useApi<Agree>('/admin/config/propagation');
  return <Card title="Do the app and the server read the switches alike?" extra={<button className="btn sm ghost" onClick={r.reload}>Check again</button>}><SwitchHere k="configPropagation" />
    {r.off ? null : <Got r={r}>{d => <><p><Pill tone={d.ok ? 'mint' : 'amber'}>{d.ok ? 'They agree' : 'Look closer'}</Pill> {num(d.switches)} switches compared, settings version {d.version}.</p>
      {d.sameVersion ? null : <p className="small">This server still works with version {d.cachedVersion ?? 'none'}. It takes the new one by itself within half a minute.</p>}
      {d.disagree.length ? <><h4>Read differently</h4><ul className="small">{d.disagree.map(k => <li key={k}><a href={`#/switchdesk?q=${encodeURIComponent(k)}`}>{k}</a></li>)}</ul></> : null}
      {d.locked.length ? <details><summary className="small">{d.locked.length} settings are locked on the server</summary><p className="small mono">{d.locked.join(', ')}</p></details> : null}</>}</Got>}</Card>;
}

/* ---- One person's billing ---- */
type Credits = { available: number; reserved: number; frozen: boolean; freezeReason: string | null; max: number; entries: { id: number; kind: string; available: number; reserved: number; note: string; at: number }[] };
const KIND: Record<string, string> = { adjust: 'Corrected by staff', reserve: 'Held for a purchase', capture: 'Paid', settle: 'A dispute was closed', spend: 'Paid', release: 'Given back', restore: 'Given back', topup: 'Bought', refund: 'Refunded' };
export const PersonCredits = ({ id }: { id: string }) => <With perm="finance.read"><CreditsCard id={id} /></With>;
function CreditsCard({ id }: { id: string }) {
  const { Card, Pill } = KIT; const base = `/admin/service-credits/${encodeURIComponent(id)}`; const r = useApi<Credits>(base); const { busy, run, said } = useRun(r.reload);
  const [f, setF] = useState({ amount: '', reason: '' }); const [key, setKey] = useState(() => crypto.randomUUID()); const set = (x: Partial<typeof f>) => { setF({ ...f, ...x }); setKey(crypto.randomUUID()); };      // one key for each exact change: pressing twice never corrects twice
  const n = Number(f.amount); const paise = Math.round(n * 100); const good = f.amount.trim() !== '' && Number.isFinite(n) && paise !== 0 && f.reason.trim().length >= 3;
  const hold = (on: boolean) => run(async () => { const reason = await why(on ? 'Why are the credits stopped?' : 'Why may they be used again?'); if (!reason) return; await api(`${base}/${on ? 'freeze' : 'unfreeze'}`, { method: 'POST', body: { reason } }); return on ? 'The credits can’t be used now' : 'The credits can be used again'; });
  return <Card title="Service credits">{said}<p className="note">Paid in advance for our own services. They can’t be sent to somebody else or paid out.</p>
    <Got r={r}>{d => <><p><b>{rupees(d.available)}</b> to use{d.reserved ? `, ${rupees(d.reserved)} held for a purchase` : ''}. {d.frozen ? <Pill tone="red">stopped{d.freezeReason ? `: ${d.freezeReason}` : ''}</Pill> : null}</p>
      <With perm="finance.write"><div className="row" style={{ flexWrap: 'wrap' }}><input aria-label="Rupees to add, or to take with a minus" placeholder="₹, for example 50 or -50" inputMode="decimal" style={{ width: 170 }} value={f.amount} onChange={e => set({ amount: e.target.value })} /><input aria-label="Reason for the correction" placeholder="Why" maxLength={200} value={f.reason} onChange={e => set({ reason: e.target.value })} />
        <button className="btn sm" disabled={busy || !good} onClick={() => run(async () => { await api(`${base}/adjust`, { method: 'POST', body: { amount: paise, reason: f.reason.trim(), key } }); set({ amount: '', reason: '' }); return 'Saved successfully.'; })}>Correct</button>
        <button className="btn sm ghost" disabled={busy} onClick={() => hold(!d.frozen)}>{d.frozen ? 'Allow again' : 'Stop the credits'}</button></div></With>
      {d.entries.length ? <details className="mt"><summary className="small">The last {d.entries.length} changes</summary><table className="tbl"><thead><tr><th>When</th><th>What</th><th>To use</th><th>Held</th><th>Why</th></tr></thead><tbody>{d.entries.map(e => <tr key={e.id}><td>{at(e.at)}</td><td>{KIND[e.kind] ?? codeWord(e.kind)}</td><td>{rupees(e.available)}</td><td>{rupees(e.reserved)}</td><td className="small">{e.note}</td></tr>)}</tbody></table></details> : <p className="small muted">Nothing bought or used yet.</p>}</>}</Got></Card>;
}

/* ---- System check page ---- */
export const BlinkFrames = () => <With perm="moderation.read"><FramesCard /></With>;
function FramesCard() {
  const { Card } = KIT; const r = useApi<{ count: number }>('/admin/blinks/revault-frames'); const { busy, run, said } = useRun(r.reload);
  const go = () => run(async () => { if (!await sure('Move these older pictures to the closed storage? What people see stays the same.')) return; const x = await api<{ mended: number }>('/admin/blinks/revault-frames', { method: 'POST' }); return `${num(x.mended)} pictures moved`; });
  return <Card title="Older pictures of private Blinks">{said}<p className="note">Pictures of a private chain that were saved before the closed storage existed. Up to 200 at a time.</p><SwitchHere k="chainFrameRepair" />
    <Got r={r}>{d => (d.count ? <div className="row"><span>{num(d.count)} still to move.</span><With perm="moderation.write"><button className="btn sm" disabled={busy} onClick={go}>Move them</button></With></div> : <p className="small">None are left.</p>)}</Got></Card>;
}

/* ---- Trust desk: one mark ---- */
export function CheckAgain({ check, then }: { check: string; then: () => void }) {
  const { busy, run, said } = useRun(then);
  return <><button className="btn sm ghost" disabled={busy} onClick={() => run(async () => { const reason = await why('Why is this check looked at again? The mark stays until the new decision.', 10); if (!reason) return; await api(`/admin/trust/checks/${encodeURIComponent(check)}/reverify`, { method: 'POST', body: { reason } }); return 'It waits in the list of checks again'; })}>Check again</button>{said}</>;
}

/* ---- Access page: a new short ID ---- */
export const NewShortId = () => <With perm="users.write"><NewIdRow /></With>;
function NewIdRow() {
  const { busy, run, said } = useRun(); const [id, setId] = useState('');
  const go = () => run(async () => { const reason = await why('Which word does the ID read as? The old ID is never used again.', 10); if (!reason) return; const x = await api<{ waitsForSecond?: boolean; shortId?: string }>(`/admin/users/${encodeURIComponent(id.trim())}/short-id/reissue`, { method: 'POST', body: { reason } }); return x.waitsForSecond ? 'Asked. A second admin presses the same button to confirm it.' : `The new ID is ${x.shortId}`; });
  return <>{said}<div className="row mt"><input aria-label="Person’s number, for a new short ID" placeholder="Person’s number" maxLength={40} value={id} onChange={e => setId(e.target.value)} /><button className="btn sm ghost" disabled={busy || !id.trim()} onClick={go}>Give a new ID</button><span className="small muted">Only for an ID that reads as a bad word. Two admins do it.</span></div></>;
}

/* ---- Switch desk: a group kept without the feature, to compare ---- */
type Side = { people: number | null; avgActiveDays: number | null }; type Compared = { days: number; holdout: number; sampled: number; groups: Record<'holdout' | 'rollout' | 'neither', Side>; note: string };
const SIDE: [keyof Compared['groups'], string][] = [['rollout', 'Have the feature'], ['holdout', 'Kept without it'], ['neither', 'Not reached yet']];
export function RolloutCompare({ k, r, off, reason, run }: { k: string; r: Rollout | null; off: boolean; reason: string; run: (f: () => Promise<unknown>, done: string) => Promise<unknown> }) {
  const [look, setLook] = useState(false); const d = useApi<Compared>(look ? `/admin/features/experiments/${encodeURIComponent(k)}?days=14` : null); const [h, setH] = useState(String(r?.pending?.holdout ?? r?.holdout ?? 0));
  if (!r?.state || r.state === 'archived') return null;
  const n = Number(h); const good = h.trim() !== '' && Number.isInteger(n) && n >= 0 && n <= 50; const key = encodeURIComponent(k);
  return <div className="mt"><h4>Does it help?</h4><p className="small">A part of the people never gets the feature, even at 100%, so that both groups can be compared. {r.holdout ? `Kept without it now: ${r.holdout}%.` : 'Nobody is kept without it now.'}</p>
    {r.state !== 'review' ? <div className="row"><label className="small">Keep without it (%, 0 to 50) <input type="number" min={0} max={50} value={h} onChange={e => setH(e.target.value)} /></label>
      <button className="btn sm ghost" disabled={off || !good || n === (r.holdout ?? 0)} onClick={() => run(async () => { await api(`/admin/features/experiments/${key}/holdout`, { method: 'PUT', body: { holdout: n, reason } }); await api(`/admin/features/rollouts/${key}/submit`, { method: 'POST', body: { reason } }); }, 'Waits for a second member of staff')}>Ask for this group</button></div> : null}
    <With perm="analytics.read">{look ? <Got r={d}>{x => <><table className="tbl"><thead><tr><th>Last {x.days} days</th><th className="num">People</th><th className="num">Days in the app, on average</th></tr></thead><tbody>{SIDE.map(([g, l]) => <tr key={g}><td>{l}</td><td className="num">{x.groups[g].people === null ? 'fewer than 50' : num(x.groups[g].people!)}</td><td className="num">{x.groups[g].avgActiveDays ?? 'too few to say'}</td></tr>)}</tbody></table><p className="small muted">{x.note}</p></>}</Got>
      : <button className="btn sm ghost" onClick={() => setLook(true)}>Compare the groups</button>}</With></div>;
}

/* ---- Moderation: what the person added to the report ---- */
export function ReportShots({ id }: { id: string }) {
  const { CaseFile } = KIT; const r = useApi<{ files: string[] }>(`/admin/reports/${encodeURIComponent(id)}/shots`);
  return r.data?.files.length ? <div><small className="muted">Added by the person who reported it:</small>{r.data.files.map((f, i) => <CaseFile key={f} url={`/admin/case-files/report/${encodeURIComponent(id)}/${f}`} label={`picture ${i + 1} of the report`} />)}</div> : null;
}

/* ---- Match Vibes: what is written in a room ---- */
type Line = { id: string; by: string; handle: string | null; text: string; at: number; keptOut: boolean };
export function MatchMessages({ matches }: { matches: { id?: string; home: string; away: string }[] }) {
  const [m, setM] = useState(''); const r = useApi<{ items: Line[] }>(m ? `/admin/match-vibes/${encodeURIComponent(m)}/messages` : null); const { busy, run, said } = useRun(r.reload); const base = `/admin/match-vibes/${encodeURIComponent(m)}`;
  const out = (x: Line) => run(async () => { if (!x.keptOut && !await sure(`Keep ${x.handle ?? 'this person'} out of this room?`)) return; await api(`${base}/ban`, { method: 'POST', body: { userId: x.by, on: !x.keptOut } }); return x.keptOut ? 'They can write here again' : 'Kept out of this room'; });
  return <div className="mt"><h4>What fans write</h4><div className="row"><select aria-label="Room to read" value={m} onChange={e => setM(e.target.value)}><option value="">Choose a match…</option>{matches.filter(x => x.id).map(x => <option key={x.id} value={x.id}>{`${x.home} vs ${x.away}`}</option>)}</select>{m ? <button className="btn sm ghost" onClick={r.reload}>Refresh</button> : null}</div>{said}
    {m ? <Got r={r}>{d => (d.items.length ? <table className="tbl stack"><tbody>{d.items.map(x => <tr key={x.id}><td><b>{x.handle ?? 'Deleted account'}</b> <span className="small muted">{at(x.at)}</span>{x.keptOut ? <> <KIT.Pill tone="red">kept out</KIT.Pill></> : null}<div>{x.text}</div></td>
      <td className="r"><With perm="content.write"><div className="row end"><button className="btn sm ghost" disabled={busy} onClick={() => run(async () => { await api(`${base}/messages/${encodeURIComponent(x.id)}`, { method: 'DELETE' }); return 'Taken out'; })}>Take it out</button><button className="btn sm danger" disabled={busy} onClick={() => out(x)}>{x.keptOut ? 'Let them in again' : 'Keep them out'}</button></div></With></td></tr>)}</tbody></table> : <p className="empty">Nobody wrote here yet.</p>)}</Got> : null}</div>;
}
