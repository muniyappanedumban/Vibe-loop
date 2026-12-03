/* Outside services this server has stopped calling for a while. GET /admin/observability/breakers. (Crashes and requests that worked: System check.) */
import { KIT } from '../App';
import { useApi } from '../api';

export function AppQuality() {
  const { Card, Gate } = KIT; const b = useApi<Record<string, { state: string; lastError: string | null; retryInSec: number }>>('/admin/observability/breakers');
  return <Card title="Outside services"><Gate rs={[b]}>{() => { const off = Object.entries(b.data!).filter(([, x]) => x.state !== 'closed');
    return off.length ? <table><thead><tr><th>Not called for now</th><th>Last error</th><th /></tr></thead><tbody>{off.map(([h, x]) => <tr key={h}><td className="mono">{h}</td><td>{x.lastError ?? ''}</td><td>{x.retryInSec ? `Tried again in ${x.retryInSec} s` : 'Being tried again'}</td></tr>)}</tbody></table> : <p className="empty">All are being called normally.</p>; }}</Gate></Card>;
}
