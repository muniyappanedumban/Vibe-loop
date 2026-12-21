/* Media through a CDN (owner 20 Dec; backend/app/media_cdn.py, switch mediaCdn OFF). The admin types the CDN address once one is chosen;
   only public pictures and videos load from it. Private, signed and some-people-only files always come from LoopVib. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, loadError } from '../api';

export function MediaCdn() {
  const { Card } = KIT; const [base, setBase] = useState(''); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  useEffect(() => { api<{ base: string }>('/admin/media-cdn').then(x => setBase(x.base)).catch(e => setMsg(loadError(e as Error))); }, []);
  const save = async () => { setBusy(true); setMsg(null);
    try { setBase((await api<{ base: string }>('/admin/media-cdn', { method: 'PUT', body: { base } })).base); setMsg('CDN address saved successfully.'); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <div className="grid"><Card title="Media through a CDN">
    <p className="muted small">Type the CDN address (starting with https://) after you choose a CDN, then turn on the switch "Media through a CDN". Leave it empty to load everything from LoopVib.</p>
    <div className="row mt"><input className="grow" aria-label="CDN address" placeholder="https://" maxLength={200} value={base} onChange={e => setBase(e.target.value)} />
      <button className="btn sm" disabled={busy} onClick={save}>Save</button></div>
    {msg ? <p className="small" role="status">{msg}</p> : null}</Card></div>;
}
