/* What goes out to many people, by day (owner audit 20 Dec, features.commsCalendar OFF). Read only: approving stays on the Approvals page. */
import { useState } from 'react';
import { KIT } from '../App';
import { useApi } from '../api';

type Item = { kind: 'announcement' | 'promo' | 'waiting'; id: string; title: string; at: number; until?: number | null; state: string; href: string };
const DAY = 86_400_000; const KIND = { announcement: 'Announcement', promo: 'Promotion', waiting: 'Waiting' } as const;
const day = (t: number) => new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', weekday: 'short', day: 'numeric', month: 'short' });

export function CommsCalendar() {
  const { Card, Pill, ApiErr } = KIT;
  const [from, setFrom] = useState(() => Date.now() - 7 * DAY);
  const r = useApi<{ items: Item[] }>(`/admin/comms-calendar?start=${from}&days=31`);
  const groups = new Map<string, Item[]>(); for (const i of r.data?.items ?? []) { const k = day(i.at); groups.set(k, [...(groups.get(k) ?? []), i]); }
  return <Card title={`From ${day(from)}, 31 days`} extra={<div className="row"><button className="btn sm ghost" onClick={() => setFrom(f => f - 31 * DAY)}>Earlier</button><button className="btn sm ghost" onClick={() => setFrom(f => f + 31 * DAY)}>Later</button></div>}>
    <p className="note">Announcements sent, promotions running and posts waiting for a second person. Nothing is sent or approved from here.</p>
    {r.error ? <ApiErr msg={r.error} off={r.off} retry={r.reload} /> : null}
    {[...groups].map(([d, xs]) => <div key={d}><b className="small">{d}</b><div className="mlist">{xs.map(i => <a key={i.kind + i.id} className="sres" href={i.href}>
      <div className="grow"><b>{i.title}</b><small>{KIND[i.kind]}{i.until ? ` · until ${day(i.until)}` : ''}</small></div><Pill tone={i.kind === 'waiting' ? 'violet' : i.state === 'paused' ? 'gray' : 'mint'}>{i.state}</Pill></a>)}</div></div>)}
    {r.data && !r.data.items.length ? <p className="empty">Nothing in these days.</p> : null}
  </Card>;
}
