/* Hush broadcast channels — staff moderation (vlq #75 follow-up). GET /admin/channels?q=, POST /admin/channels/{id}/suspend {suspended, note}.
   Needs moderation.read (view) / moderation.write (suspend). Staff never see subscriber lists here — only counts. */
import { ask } from '../Ask';
import { useState } from 'react';
import { KIT } from '../App';
import { SwitchHere } from '../TurnOn';
import { api, useApi } from '../api';

type Ch = { id: string; name: string; about: string; public: boolean; subscribers: number; posts: number; lastPostAt: number | null;
  owner: { id: string; handle: string; name: string } | null; suspended: boolean; at: number };

export function ChannelsPage() {
  const { Gate, Card, Pill } = KIT;
  const [q, setQ] = useState('');
  const r = useApi<Ch[]>(`/admin/channels${q.trim() ? '?q=' + encodeURIComponent(q.trim()) : ''}`);
  const [busy, setBusy] = useState(''); const [msg, setMsg] = useState<string | null>(null);
  const flip = async (c: Ch) => {
    const note = await ask(c.suspended ? 'Why restore this channel? (sent to the owner)' : 'Why suspend this channel? (sent to the owner)');
    if (!note || note.trim().length < 3) return;
    setBusy(c.id); setMsg(null);
    try { await api(`/admin/channels/${c.id}/suspend`, { method: 'POST', body: { suspended: !c.suspended, note: note.trim() } }); setMsg(`${c.name}: ${c.suspended ? 'restored' : 'suspended'}`); r.reload(); }
    catch (e: any) { setMsg(e?.message ?? 'Failed'); } finally { setBusy(''); }
  };
  return <Card title="Broadcast channels" extra={<input aria-label="search channels" placeholder="Search by name" value={q} onChange={e => setQ(e.target.value)} />}>
    <p className="note">One-to-many Hush channels. Only the owner posts; there are no ads. Suspending hides a channel from everyone and notifies the owner. A single update is removed from the Speak Up ticket that reported it. A private channel's updates can be opened by staff only while a report about it is open; every opening is logged.</p> <SwitchHere k={'broadcastChannels'} />
    {msg && <p className="note">{msg}</p>}
    <Gate rs={[r]}>{() => <table><thead><tr><th>Channel</th><th>Owner</th><th>Visibility</th><th className="r">Subscribers</th><th className="r">Updates</th><th>Last update</th><th>Status</th><th /></tr></thead><tbody>
      {r.data!.map(c => <tr key={c.id}><td><b>{c.name}</b>{c.about && <small className="muted"> · {c.about.slice(0, 60)}</small>}</td>
        <td className="mono">{c.owner?.handle ?? '—'}</td><td>{c.public ? <Pill tone="violet">public</Pill> : <Pill tone="gray">private</Pill>}</td>
        <td className="r num">{c.subscribers}</td><td className="r num">{c.posts}</td><td className="muted">{c.lastPostAt ? new Date(c.lastPostAt).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' }) : '—'}</td>
        <td>{c.suspended ? <Pill tone="red">suspended</Pill> : <Pill tone="mint">live</Pill>}</td>
        <td className="r"><button className={'btn sm ' + (c.suspended ? 'ghost' : 'danger')} disabled={!!busy} onClick={() => flip(c)}>{c.suspended ? 'Restore' : 'Suspend'}</button></td></tr>)}
      {!r.data!.length && <tr><td colSpan={8} className="empty">No channels{q ? ' match' : ' yet'}.</td></tr>}
    </tbody></table>}</Gate>
  </Card>;
}
