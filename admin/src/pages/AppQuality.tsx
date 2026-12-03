/* Last 30 days: sessions without a crash, requests that worked, and which outside services this server has stopped calling for a while.
   GET /admin/quality/crash-free, /admin/quality/availability, /admin/observability/breakers. */
import { KIT } from '../App';
import { useApi } from '../api';

type Q = { target: number; meetsTarget: boolean | null; note: string };
type B = Record<string, { state: string; lastError: string | null; retryInSec: number }>;
export function AppQuality() {
  const { Card, Gate, Pill } = KIT; const c = useApi<Q & { crashFreePct: number | null; sessions: number }>('/admin/quality/crash-free'); const a = useApi<Q & { availabilityPct: number | null; requests: number }>('/admin/quality/availability'); const b = useApi<B>('/admin/observability/breakers');
  const row = (name: string, pct: number | null, of: string, q: Q) => <tr key={name}><td>{name}<br /><small className="muted">{q.note}</small></td><td className="num"><b>{pct === null ? 'No figures yet' : `${pct}%`}</b><br /><small className="muted">{of}</small></td>
    <td className="num">{q.target}%</td><td>{q.meetsTarget === null ? null : <Pill tone={q.meetsTarget ? 'mint' : 'red'}>{q.meetsTarget ? 'reached' : 'below'}</Pill>}</td></tr>;
  return <Card title="Last 30 days"><Gate rs={[c, a, b]}>{() => { const off = Object.entries(b.data!).filter(([, x]) => x.state !== 'closed'); return <>
    <table><thead><tr><th /><th className="num">Measured</th><th className="num">Target</th><th /></tr></thead><tbody>{row('Sessions without a crash', c.data!.crashFreePct, `${c.data!.sessions.toLocaleString('en-IN')} sessions`, c.data!)}{row('Requests that worked', a.data!.availabilityPct, `${a.data!.requests.toLocaleString('en-IN')} requests`, a.data!)}</tbody></table>
    {off.length ? <><h4>Outside services not called for now</h4><table><tbody>{off.map(([h, x]) => <tr key={h}><td className="mono">{h}</td><td>{x.lastError ?? ''}</td><td>{x.retryInSec ? `Tried again in ${x.retryInSec} s` : 'Being tried again'}</td></tr>)}</tbody></table></> : null}</>; }}</Gate></Card>;
}
