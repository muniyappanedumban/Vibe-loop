/* R172 Connections desk (owner approved, 5 Dec): friend and follow request counts and accounts sending many requests fast.
   Never anyone's contacts, messages or location. Switches (connectionsCenter, contactMatch, nearby…) stay on the Switches page.
   API: GET /admin/connections?days=1..30 (perm moderation, kept in the history). */
import { useState } from 'react';
import { KIT } from '../App';
import { useApi } from '../api';

type Desk = { days: number; friendRequests: Record<string, number>; followRequests: Record<string, number>; newFollows: number; fastSenders: { userId: string; handle: string | null; requests: number }[] };

export function ConnectionsDesk() {
  const { Card, ApiErr } = KIT; const [days, setDays] = useState(1);
  const d = useApi<Desk>(`/admin/connections?days=${days}`);
  if (d.error) return <ApiErr msg={d.error} off={d.off} retry={d.reload} />;
  if (!d.data) return <p>Loading…</p>;
  const row = (o: Record<string, number>) => ['pending', 'accepted', 'declined', 'cancelled'].map(k => <td key={k}>{o[k] ?? 0}</td>);
  return <>
    <Card title="Connections">
      <div className="row"><label>Window <select value={days} onChange={e => setDays(Number(e.target.value))}>{[1, 7, 30].map(n => <option key={n} value={n}>{n === 1 ? 'Last day' : `Last ${n} days`}</option>)}</select></label></div>
      <table><thead><tr><th /><th>Pending</th><th>Accepted</th><th>Declined</th><th>Cancelled</th></tr></thead><tbody>
        <tr><th>Friend requests</th>{row(d.data.friendRequests)}</tr>
        <tr><th>Follow requests</th>{row(d.data.followRequests)}</tr>
      </tbody></table>
      <p>New follows: {d.data.newFollows}</p>
    </Card>
    <Card title="Many requests fast (30 or more in the window)">
      {d.data.fastSenders.length ? <table><thead><tr><th>Account</th><th>Requests</th></tr></thead><tbody>{d.data.fastSenders.map(x => <tr key={x.userId}><td>{x.handle ?? x.userId}</td><td>{x.requests}</td></tr>)}</tbody></table> : <p>None in this window.</p>}
      <p>Look at the account in Members before acting; limits per day are admin settings.</p>
    </Card>
  </>;
}
