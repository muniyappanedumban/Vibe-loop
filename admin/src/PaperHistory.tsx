/* Papers (owner 17 Dec, part C): the name of the person who decides, asked once, and every decision kept for good. Used on the identity, shop and payout desks.
   Server: backend/app/paper_log.py. Rows that exist keep the old name when somebody changes theirs. */
import { useState } from 'react';
import { KIT } from './App';
import { api, useApi } from './api';
import { ask, tell } from './Ask';

type Me = { name: string | null; handle: string; final: boolean };
type Row = { id: string; at: number; area: string; step: 'paper' | 'final' | 'opened'; personId: string; handle: string | null; kind: string; needed: boolean | null; decision: string; reason: string; remark: string; by: string; role: string; account: string };
const STEP = { paper: 'One paper', final: 'Final answer', opened: 'File opened' };
const SAID: Record<string, [string, string]> = { yes: ['Yes', 'mint'], 'first yes': ['First yes', 'amber'], no: ['No', 'coral'], again: ['Send again', 'amber'], unable: ['Could not check', 'amber'], blocked: ['Closed', 'coral'], paused: ['Paused', 'amber'], 'open again': ['Open again', 'mint'], opened: ['Opened', 'gray'] };
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
let known = '';

const write = async (now: string) => {
  const n = await ask('Your name, as your team knows it. It is kept with every decision you make about papers.', now); if (n === null || !n.trim()) return false;
  try { known = (await api<Me>('/admin/papers/me', { method: 'PUT', body: { name: n.trim() } })).name ?? ''; return true; } catch (e) { await tell((e as Error).message); return false; }
};
/** Before a decision: asks the name once. false: nothing was given, so nothing is decided. */
export async function named(): Promise<boolean> {
  if (known) return true;
  try { known = (await api<Me>('/admin/papers/me')).name ?? ''; } catch { return true; }      // the server then keeps the name of the account
  return known ? true : write('');
}

export function PaperHistory({ of = '', title = 'Decisions about papers' }: { of?: string; title?: string }) {
  const { Card, Pill } = KIT; const [step, setStep] = useState(''); const [after, setAfter] = useState(''); const [who, setWho] = useState(''); const [find, setFind] = useState('');
  const me = useApi<Me>('/admin/papers/me'); const r = useApi<{ items: Row[]; next: string | null }>(`/admin/papers/decisions?of=${encodeURIComponent(of || find)}&step=${step}&after=${after}`);
  return <Card title={title} extra={<select aria-label="Which decisions" value={step} onChange={e => { setAfter(''); setStep(e.target.value); }}><option value="">Everything</option><option value="paper">One paper</option><option value="final">Final answer</option><option value="opened">Files opened</option></select>}>
    <p className="small">You decide as <b>{me.data?.name ?? 'not set yet'}</b>. <button className="btn sm ghost" onClick={async () => { if (await write(me.data?.name ?? '')) me.reload(); }}>{me.data?.name ? 'Change my name' : 'Write my name'}</button> {me.data && !me.data.final ? <span className="muted">You check papers. The final yes is given by somebody with that right.</span> : null}</p>
    {of ? null : <div className="row mb"><input aria-label="Person, store or check" placeholder="@name, person id or store id" value={who} onChange={e => setWho(e.target.value)} /><button className="btn sm" disabled={who.trim() === find} onClick={() => { setAfter(''); setFind(who.trim()); }}>Show</button></div>}
    {r.error ? <p className="muted">{r.error}</p> : !r.data ? <p className="muted">Loading…</p> : !r.data.items.length ? <p className="muted">Nothing decided yet.</p> : <div style={{ overflowX: 'auto' }}><table className="tbl stack"><thead><tr><th>When</th><th>About</th><th>Paper</th><th>Answer</th><th>Why</th><th>By</th></tr></thead><tbody>
      {r.data.items.map(x => <tr key={x.id}><td data-l="When">{when(x.at)}</td><td data-l="About">{x.handle ?? <span className="mono small">{x.personId}</span>}<div className="small muted">{x.area}</div></td>
        <td data-l="Paper">{x.kind.replace(/_/g, ' ')}<div className="small muted">{STEP[x.step]}{x.needed === null ? '' : x.needed ? ' · needed' : ' · optional'}</div></td><td data-l="Answer"><Pill tone={SAID[x.decision]?.[1] ?? 'gray'}>{SAID[x.decision]?.[0] ?? x.decision}</Pill></td>
        <td data-l="Why">{x.reason || null}{x.remark ? <div className="small muted">For us: {x.remark}</div> : null}</td><td data-l="By"><b>{x.by}</b><div className="small muted">{[x.role, x.account].filter(Boolean).join(' · ')}</div></td></tr>)}</tbody></table></div>}
    {r.data?.next ? <button className="btn sm ghost" onClick={() => setAfter(r.data!.next!)}>Older</button> : null}{after ? <button className="btn sm ghost" onClick={() => setAfter('')}>Back to the newest</button> : null}
    <p className="muted small">Kept for good: no row is changed or deleted. A new name counts from then on; old rows keep the old one.</p>
  </Card>;
}
