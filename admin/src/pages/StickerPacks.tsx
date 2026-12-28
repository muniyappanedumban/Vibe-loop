/* L199 Sticker packs (Design Studio -> Sticker packs): staff draft a pack from images they uploaded themselves (via /uploads),
   a SECOND staff member publishes it, and "Take off sale" stops new sales (owners keep their packs). The price is a price-book item
   in the "stickers" section (Prices page); the app sells a pack only while features.stickerStore is on and that price is set and active.
   API: GET /admin/sticker-packs, PUT /admin/sticker-packs/{id}, POST .../publish, POST .../off. */
import { Many, Pick, PickAll } from './BulkBar';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type Pack = { title: string; art: string[]; priceCode: string; by?: string; version?: number; off?: boolean; publishedBy?: string };
type Row = { id: string; draft?: Pack | null; live?: Pack | null };

export function StickerPacks() {
  const { Card, ApiErr } = KIT;
  const lib = useApi<{ items: Row[] }>('/admin/sticker-packs');
  const [id, setId] = useState(''); const [title, setTitle] = useState(''); const [art, setArt] = useState(''); const [code, setCode] = useState('stickers.');
  const [msg, setMsg] = useState<string | null>(null);
  if (lib.error) return <ApiErr msg={lib.error} off={lib.off} retry={lib.reload} />;
  if (!lib.data) return <p>Loading…</p>;
  const act = (path: string, body?: unknown, method = 'POST') => { setMsg(null); api(path, { method, body }).then(() => { setMsg('Saved successfully.'); lib.reload(); }).catch((e: any) => setMsg(e?.message ?? 'Not saved')); };
  const edit = (r: Row) => { const p = r.draft ?? r.live; setId(r.id); setTitle(p?.title ?? ''); setArt((p?.art ?? []).join('\n')); setCode(p?.priceCode ?? 'stickers.'); };
  const save = () => act(`/admin/sticker-packs/${encodeURIComponent(id.trim())}`, { title: title.trim(), art: art.split('\n').map(s => s.trim()).filter(Boolean), priceCode: code.trim() }, 'PUT');
  return <>
    <Card title={`Sticker packs · ${lib.data.items.length}`}>
      <p>A draft goes live only when a second staff member publishes it. People see the store only while it is switched on, and a pack can be bought only when it has a price (page All prices, under “stickers”).</p>
      {msg ? <p role="status">{msg}</p> : null}
      <Many ids={lib.data.items.map(r => r.id)} name={id => { const r = lib.data!.items.find(x => x.id === id); return (r?.live ?? r?.draft)?.title ?? id; }} done={lib.reload} acts={[{ key: 'off', name: 'Take off sale', plain: true, note: 'To sell one again, save it as a draft; a second person publishes it.', no: id => { const r = lib.data!.items.find(x => x.id === id); return !r?.live ? 'Not on sale' : r.live.off ? 'Already so' : null; }, each: id => api(`/admin/sticker-packs/${id}/off`, { method: 'POST' }) }]}>{pk => <table><thead><tr><PickAll p={pk} /><th>Id</th><th>Title</th><th>Live</th><th>Draft</th><th>Price item</th><th /></tr></thead><tbody>
        {!lib.data!.items.length ? <tr><td colSpan={99} className="muted">No sticker packs yet.</td></tr> : null}
        {lib.data!.items.map(r => <tr key={r.id}><Pick p={pk} id={r.id} name={r.id} />
          <td><code>{r.id}</code></td><td>{(r.live ?? r.draft)?.title}</td>
          <td>{r.live ? `v${r.live.version}${r.live.off ? ' (off sale)' : ''}` : '—'}</td><td>{r.draft ? 'waiting for a second person' : '—'}</td>
          <td><code>{(r.draft ?? r.live)?.priceCode}</code></td>
          <td><button className="btn sm ghost" onClick={() => edit(r)}>Edit</button>
            {r.draft ? <button className="btn sm" onClick={() => act(`/admin/sticker-packs/${r.id}/publish`)}>Publish</button> : null}
            {r.live && !r.live.off ? <button className="btn sm ghost" onClick={() => act(`/admin/sticker-packs/${r.id}/off`)}>Take off sale</button> : null}</td>
        </tr>)}
      </tbody></table>}</Many>
    </Card>
    <Card title="Draft a pack">
      <div className="row"><input aria-label="Pack id (a-z, 0-9, _)" placeholder="Pack id (a-z, 0-9, _)" value={id} onChange={e => setId(e.target.value)} /><input aria-label="Title" placeholder="Title" maxLength={40} value={title} onChange={e => setTitle(e.target.value)} /></div>
      <textarea aria-label="Image URLs you uploaded, one per line (up to 40)" rows={5} placeholder="Image URLs you uploaded, one per line (up to 40)" value={art} onChange={e => setArt(e.target.value)} />
      <div className="row"><input aria-label="stickers.<item>" placeholder="stickers.<item>" value={code} onChange={e => setCode(e.target.value)} /><button className="btn sm" disabled={!id.trim() || !title.trim() || !art.trim()} onClick={save}>Save draft</button></div>
    </Card>
  </>;
}
