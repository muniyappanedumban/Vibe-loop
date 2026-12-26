/* UX 61: who acknowledged an announcement (GET /admin/announcements/{id}/acks/people). Needs users.read; the server audits each look. */
import { useState } from 'react';
import { useApi } from '../api';
import { Dialog } from '../Dialog';

type People = { announcementId: string; version: number; current: number; more: boolean; people: { handle: string; action: string; at: number; devices: number }[] };
export type AckCounts = Record<string, { accounts: number; devices: number }>;
const WORD: Record<string, string> = { ack: 'Acknowledged', dismiss: 'Closed', cta: 'Tapped the button' };
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

/** "Acknowledged 12 · Closed 3" from the counts the rules list already has. */
export const ackLine = (acks: AckCounts | undefined) => Object.entries(acks ?? {}).map(([a, n]) => `${WORD[a] ?? a} ${n.accounts}`).join(' · ');

export function AckPeople({ aid, title, acks }: { aid: string; title: string; acks?: AckCounts }) {
  const [open, setOpen] = useState(false); const [act, setAct] = useState('');
  const line = ackLine(acks);
  return <>
    <span className="small muted">{line || 'Nobody yet'}</span>{' '}
    {line ? <button className="btn sm ghost" onClick={() => setOpen(true)}>Who</button> : null}
    {open ? <Dialog className="drawer" backClassName="drawer-wrap" label={`Who acknowledged: ${title}`} onClose={() => setOpen(false)}>
      <List aid={aid} title={title} act={act} setAct={setAct} close={() => setOpen(false)} />
    </Dialog> : null}
  </>;
}

function List({ aid, title, act, setAct, close }: { aid: string; title: string; act: string; setAct: (v: string) => void; close: () => void }) {
  const r = useApi<People>(`/admin/announcements/${encodeURIComponent(aid)}/acks/people${act ? `?action=${act}` : ''}`);
  return <div>
    <div className="row"><b className="grow">{title}</b><button className="btn sm ghost" onClick={close}>Close</button></div>
    <label className="small">Show <select value={act} onChange={e => setAct(e.target.value)}><option value="">Everything</option>{Object.entries(WORD).map(([k, w]) => <option key={k} value={k}>{w}</option>)}</select></label>
    {r.error ? <p className="muted small">{r.error}</p> : !r.data ? <p className="loading">Loading…</p> : <>
      <p className="small muted">Version {r.data.version}{r.data.version !== r.data.current ? ` (now ${r.data.current})` : ''} · {r.data.people.length}{r.data.more ? '+' : ''} people · times in IST</p>
      {r.data.people.length === 0 ? <p className="empty">Nobody yet.</p> :
        <table className="tbl"><thead><tr><th>Person</th><th>What</th><th>When (IST)</th><th>Devices</th></tr></thead>
          <tbody>{r.data.people.map(p => <tr key={p.handle + p.action}><td>@{p.handle}</td><td>{WORD[p.action] ?? p.action}</td><td>{when(p.at)}</td><td>{p.devices}</td></tr>)}</tbody></table>}
    </>}
  </div>;
}
