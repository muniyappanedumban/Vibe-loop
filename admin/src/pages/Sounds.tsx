/* Sound Library (Soundboard): staff add licensed library sounds, edit titles/genres, and hide sounds
   (hidden = not listed and can't be newly used; posts already using it keep playing).
   GET/POST /admin/sounds, PATCH /admin/sounds/{id}. Needs content.read (view) / content.write (change). */
import { Many, Pick, PickAll } from './BulkBar';
import { ask } from '../Ask';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi, uploadFile, API_URL } from '../api';

type Sound = { id: string; title: string; artist: string; url: string; durationSec: number; genre: string; source: 'library' | 'original';
  status: 'active' | 'hidden'; uses: number; at: number; by: { id: string; handle: string; name: string } | null };

export function SoundsPage() {
  const { Gate, Card, Pill } = KIT;
  const [status, setStatus] = useState(''); const [source, setSource] = useState(''); const [q, setQ] = useState('');
  const qs = new URLSearchParams({ ...(status && { status }), ...(source && { source }), ...(q.trim() && { q: q.trim() }) }).toString();
  const r = useApi<{ total: number; items: Sound[] }>(`/admin/sounds${qs ? '?' + qs : ''}`);
  const [file, setFile] = useState<File | null>(null); const [title, setTitle] = useState(''); const [artist, setArtist] = useState(''); const [genre, setGenre] = useState('');
  const [busy, setBusy] = useState(''); const [msg, setMsg] = useState<string | null>(null);

  const add = async () => {
    if (!file || !title.trim()) return setMsg('Pick an audio file and give it a title');
    setBusy('add'); setMsg(null);
    try {
      const up = await uploadFile(file);
      await api('/admin/sounds', { method: 'POST', body: { mediaUrl: up.url, title: title.trim(), artist: artist.trim(), genre: genre.trim() } });
      setFile(null); setTitle(''); setArtist(''); setGenre(''); setMsg('Added to the library'); r.reload();
    } catch (e: any) { setMsg(e?.message ?? 'Could not add the sound'); } finally { setBusy(''); }
  };
  const patch = async (s: Sound, body: Partial<Sound>) => {
    setBusy(s.id);
    try { await api(`/admin/sounds/${s.id}`, { method: 'PATCH', body }); r.reload(); } catch (e: any) { setMsg(e?.message ?? 'Update failed'); } finally { setBusy(''); }
  };
  const src = (u: string) => (u.startsWith('/') ? API_URL + u : u);

  return <>
    <Card title="Add a library sound" extra={<span className="muted small">Only add audio you have the rights to use</span>}>
      <div className="row" style={{ flexWrap: 'wrap', gap: 8 }}>
        <input type="file" accept="audio/*" onChange={e => setFile(e.target.files?.[0] ?? null)} aria-label="Audio file" />
        <input aria-label="Title" placeholder="Title" value={title} maxLength={80} onChange={e => setTitle(e.target.value)} />
        <input aria-label="Artist / label" placeholder="Artist / label" value={artist} maxLength={80} onChange={e => setArtist(e.target.value)} />
        <input aria-label="Genre (e.g. lofi)" placeholder="Genre (e.g. lofi)" value={genre} maxLength={30} onChange={e => setGenre(e.target.value)} />
        <button className="btn ink" disabled={busy === 'add'} onClick={add}>{busy === 'add' ? 'Uploading…' : 'Add sound'}</button>
      </div>
      {msg && <p className="note">{msg}</p>}
    </Card>
    <Card title="Sounds" extra={<div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
      <input aria-label="Search title or artist" placeholder="Search title or artist" value={q} onChange={e => setQ(e.target.value)} />
      <select value={status} onChange={e => setStatus(e.target.value)} aria-label="Status"><option value="">All statuses</option><option value="active">Active</option><option value="hidden">Hidden</option></select>
      <select value={source} onChange={e => setSource(e.target.value)} aria-label="Source"><option value="">All sources</option><option value="library">Library</option><option value="original">Original (users)</option></select>
    </div>}>
      <Gate rs={[r]}>{() => r.data!.items.length === 0 ? <p className="muted">No sounds match.</p> :
        <Many ids={r.data!.items.map(s => s.id)} name={id => r.data!.items.find(s => s.id === id)?.title ?? id} done={r.reload} acts={([['hidden', 'Hide'], ['active', 'Restore']] as const).map(([v, n]) => ({ key: String(v), name: n, plain: true, no: (id: string) => r.data!.items.find(s => s.id === id)?.status === v ? 'Already so' : null, each: (id: string) => api(`/admin/sounds/${id}`, { method: 'PATCH', body: { status: v } }), undo: (id: string) => api(`/admin/sounds/${id}`, { method: 'PATCH', body: { status: v === 'hidden' ? 'active' : 'hidden' } }) }))}>{pk => <table><thead><tr><PickAll p={pk} /><th>Sound</th><th>Source</th><th>Length</th><th>Uses</th><th>Status</th><th /></tr></thead><tbody>
          {r.data!.items.map(s => <tr key={s.id}><Pick p={pk} id={s.id} name={s.title} />
            <td><b>{s.title}</b><div className="muted small">{s.artist || s.by?.handle}{s.genre ? ` · ${s.genre}` : ''}</div>
              <audio controls preload="none" src={src(s.url)} style={{ height: 28, maxWidth: 240, marginTop: 4 }} /></td>
            <td><Pill tone={s.source === 'library' ? 'violet' : 'gray'}>{s.source}</Pill></td>
            <td>{s.durationSec}s</td><td>{s.uses.toLocaleString('en-IN')}</td>
            <td><Pill tone={s.status === 'active' ? 'mint' : 'red'}>{s.status}</Pill></td>
            <td style={{ whiteSpace: 'nowrap' }}>
              <button className="btn sm ghost" disabled={busy === s.id} onClick={async () => { const t = await ask('Title', s.title); if (t && t.trim()) patch(s, { title: t.trim() }); }}>Rename</button>{' '}
              {s.status === 'active'
                ? <button className="btn sm danger" disabled={busy === s.id} onClick={() => patch(s, { status: 'hidden' })}>Hide</button>
                : <button className="btn sm ghost" disabled={busy === s.id} onClick={() => patch(s, { status: 'active' })}>Restore</button>}
            </td>
          </tr>)}
        </tbody></table>}</Many>}
      </Gate>
      <p className="note">Hidden sounds stop appearing in the app's sound library and can't be added to new posts; posts that already use them keep playing. Every change is kept in the history.</p>
    </Card>
  </>;
}
