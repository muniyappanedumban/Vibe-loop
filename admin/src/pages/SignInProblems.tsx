/* Sign-in problems on one list: wrong password or code, locked, session ended, password reset, unusual. GET /admin/signin-problems (backend/app/ato.py). Shown on the codes page. */
import { useState } from 'react';
import { KIT } from '../App';
import { useApi } from '../api';
import { SavedFilterBar } from './SavedFilterBar';

type Row = { id: string; at: number; kind: string; account: string; userId: string | null; why: string; more: string; network: string };
type Res = { items: Row[]; next: number | null; kinds: { id: string; name: string }[]; unknown: number };
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });

export function SignInProblems() {
  const { Card, Pill, Gate } = KIT; const [kind, setKind] = useState(''), [day, setDay] = useState(''), [typed, setTyped] = useState(''), [q, setQ] = useState(''), [before, setBefore] = useState<number[]>([]);
  const at = before[before.length - 1]; const r = useApi<Res>(`/admin/signin-problems?${new URLSearchParams({ kind, day, q, ...(at ? { before: String(at) } : {}) })}`); const first = () => setBefore([]);
  const name = (k: string) => r.data?.kinds.find(x => x.id === k)?.name ?? k;
  return <Card title="Sign-in problems">
    <p className="muted small">Accounts and networks are masked. No password or code is ever kept. Looking for one account is written to the history.</p>
    <form className="row wrap" onSubmit={e => { e.preventDefault(); first(); setQ(typed.trim()); }}>
      <select aria-label="Kind" value={kind} onChange={e => { setKind(e.target.value); first(); }}><option value="">All kinds</option>{(r.data?.kinds ?? []).map(k => <option key={k.id} value={k.id}>{k.name}</option>)}</select>
      <input type="date" aria-label="Day" value={day} onChange={e => { setDay(e.target.value); first(); }} />
      <input aria-label="Account" placeholder="@name or e-mail address, in full" maxLength={120} value={typed} onChange={e => setTyped(e.target.value)} /><button className="btn sm">Search</button>
      {kind || day || q ? <button type="button" className="btn sm ghost" onClick={() => { setKind(''); setDay(''); setTyped(''); setQ(''); first(); }}>Show all</button> : null}<button type="button" className="btn sm ghost" onClick={r.reload}>Refresh</button></form>
    <SavedFilterBar table="signin" f={{ kind: [kind, setKind], day: [day, setDay] }} then={first} />
    <Gate rs={[r]}>{() => { const d = r.data!; return <>
      {d.unknown ? <p className="note">{d.unknown} wrong sign-ins {day ? 'on this day' : 'today'} for names that have no account.</p> : null}
      {!d.items.length ? <p className="muted mt">No problems here.</p> : <table className="tbl stack mt"><thead><tr><th>When</th><th>Account</th><th>What</th><th>Why</th><th>Network</th></tr></thead><tbody>
        {d.items.map(x => <tr key={x.id}><td className="small">{when(x.at)}</td><td className="mono">{x.account}</td><td><Pill tone={x.kind === 'unusual' || x.kind === 'locked' ? 'red' : x.kind === 'reset' || x.kind === 'ended' ? 'gray' : 'amber'}>{name(x.kind)}</Pill></td>
          <td className="small">{x.why}{x.more ? <div className="muted">{x.more}</div> : null}</td><td className="mono small">{x.network}</td></tr>)}</tbody></table>}
      <div className="row mt">{before.length ? <button className="btn sm ghost" onClick={() => setBefore(before.slice(0, -1))}>Newer</button> : null}{d.next ? <button className="btn sm ghost" onClick={() => setBefore([...before, d.next!])}>Older</button> : null}</div></>; }}</Gate></Card>;
}
