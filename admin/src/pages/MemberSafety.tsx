// Owner 21 Dec Safety ideas: staff views for one member. Fake-account facts (features.fakeSignals) and trusted-contact vouches
// (features.trustedContacts). Facts only; nothing is decided by them. Each card is quiet when its switch is off (the server answers 404).
import { useEffect, useState } from 'react';
import { api } from '../api';

export function MemberSafety({ id }: { id: string }) {
  const [f, setF] = useState<any>(null); const [v, setV] = useState<any[] | null>(null); const [msg, setMsg] = useState('');
  useEffect(() => { setF(null); setV(null);
    api(`/admin/accounts/${encodeURIComponent(id)}/signals`).then(setF).catch(() => setF(null));
    api(`/admin/recovery/${encodeURIComponent(id)}/vouches`).then((r: any) => setV(r.asks)).catch(() => setV(null)); }, [id]);
  const ask = () => api(`/admin/recovery/${encodeURIComponent(id)}/ask-trusted`, { method: 'POST', body: { note: '' } }).then((r: any) => setMsg(`Asked ${r.asked} trusted contacts`)).catch((e: any) => setMsg(e?.message ?? 'Not asked'));
  if (!f && v === null) return null;
  return <div className="card">
    {f ? <><h3>Fake-account facts</h3><ul>{f.facts.map((x: any) => <li key={x.fact}>{x.yes ? 'Yes' : 'No'}: {x.fact}</li>)}</ul><p className="small muted">{f.note}</p></> : null}
    {v !== null ? <><h3>Trusted contacts</h3>{v.length ? <ul>{v.map(a => <li key={a.rid}>{new Date(a.at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}: asked {a.asked}, yes {a.yes}, no {a.no}</li>)}</ul> : <p className="small muted">No asks yet.</p>}
      <button className="btn sm" onClick={ask}>Ask their trusted contacts</button>{msg ? <span className="small"> {msg}</span> : null}</> : null}
  </div>;
}
