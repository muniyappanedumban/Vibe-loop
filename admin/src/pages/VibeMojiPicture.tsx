/* V4 A picture of our own for one VibeMoji. Its number stays the same, so reactions already given keep working. */
import { useState } from 'react';
import { API_URL, api, uploadFile, useApi } from '../api';

const PATH = '/admin/vibemoji/pictures';
export function VibeMojiPicture({ id }: { id: number }) {
  const all = useApi<Record<string, string>>(PATH); const [file, setFile] = useState<File | null>(null); const [reason, setReason] = useState('');
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false); const now = all.data?.[id];
  const put = async (f: File | null) => { setBusy(true); setMsg(null);
    try { const mediaUrl = f ? (await uploadFile(f)).url : null; await api(`${PATH}/${id}`, { method: 'PUT', body: { mediaUrl, reason: reason.trim() } }); setMsg(f ? 'Saved successfully.' : 'The drawn one is back.'); setFile(null); setReason(''); all.reload(); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <div className="mt">
    <b>Own picture</b>
    <p className="muted small">PNG, WebP, GIF or JPEG, at most 300 KB, square. People see it only while features.vibemojiPictures is on.</p>
    {all.error ? <p className="small" role="alert">{all.error}</p> : null}
    {now ? <img src={API_URL + now} alt={`Picture of VibeMoji ${id}`} width={96} height={96} /> : null}
    <div className="row" style={{ flexWrap: 'wrap', gap: 10 }}>
      <label className="small">Picture <input type="file" accept="image/png,image/webp,image/gif,image/jpeg" onChange={e => setFile(e.target.files?.[0] ?? null)} /></label>
      <label className="small">Reason <input value={reason} maxLength={300} onChange={e => setReason(e.target.value)} /></label>
      <button className="btn sm" disabled={busy || !file || file.size > 300_000 || reason.trim().length < 3} onClick={() => put(file)}>{busy ? 'Saving…' : 'Use this picture'}</button>
      {now ? <button className="btn sm ghost" disabled={busy || reason.trim().length < 3} onClick={() => put(null)}>Use the drawn one</button> : null}
    </div>
    {file && file.size > 300_000 ? <p className="small" role="alert">This picture is larger than 300 KB.</p> : null}
    {msg ? <p className="small" role="status">{msg}</p> : null}
  </div>;
}
