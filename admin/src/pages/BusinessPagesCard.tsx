/* Website pages of businesses that wait for a check (backend/app/biz_webpage.py; switch bizWebPage, OFF). A yes makes that version public; a stop takes the public page away at once. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { ask } from '../Ask';
import { WorkLine, useUrgentFirst } from './WorkMeta';

type Page = { word?: string; title?: string; desc?: string; about?: string; image?: string | null; imageText?: string; contact?: string; search?: boolean; parts?: { title: string; text: string }[] };
type Row = { id: string; name: string; page: Page; live: Page | null; sentAt: number | null; publishAt: number | null; reason: string | null };
const SHOW: [string, string][] = [['waiting', 'Waiting'], ['live', 'Public'], ['refused', 'Sent back']];
const at = (ms: number) => new Date(ms).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
export function BusinessPagesCard() {
  const { Card, CaseFile } = KIT; const first = useUrgentFirst('bizpages'); const [state, setState] = useState('waiting'), [busy, setBusy] = useState(false), [msg, setMsg] = useState(''); const r = useApi<{ on: boolean; items: Row[] }>(`/admin/business-pages?state=${state}`);
  const write = !!useApi<{ perms: string[] }>('/admin/me/permissions').data?.perms.includes('content.write');
  const send = async (path: string, body: object, ok: string) => { setBusy(true); setMsg(''); try { await api(path, { method: 'POST', body }); setMsg(ok); r.reload(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const why = async (q: string) => { const t = (await ask(q))?.trim(); if (t && t.length < 5) { setMsg('Please write a few words'); return ''; } return t ?? ''; };
  return <Card title="Website pages of businesses" extra={<select aria-label="Which pages" value={state} onChange={e => setState(e.target.value)}>{SHOW.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>}>
    <p className="muted small">Check that the words and the picture are true for this business, harm nobody and belong to them. Only a checked version is public.{r.data && !r.data.on ? ' The switches “Business page on website” and “Website page of a business” are not both on, so nothing here is public.' : ''}</p>
    {msg ? <p className="small" role="status">{msg}</p> : null}
    {r.error ? <Off r={r} /> : !r.data ? <p className="muted">Loading…</p> : !r.data.items.length ? <p className="muted">Nothing here.</p> : first(r.data.items, x => state === 'waiting' && x.id).map(x => <div key={x.id} className="mt"><b>{x.page?.title || x.name}</b>
      <span className="muted small"> {x.name}{x.page?.word ? ` · /b/${x.page.word}` : ''}{x.sentAt ? ` · sent ${at(x.sentAt)}` : ''}{x.publishAt ? ` · public from ${at(x.publishAt)}` : ''} · {x.page?.search ? 'search engines may list it' : 'not for search engines'}</span>{state === 'waiting' ? <WorkLine q="bizpages" id={x.id} at={x.sentAt} label={`the page of ${x.name}`} /> : null}
      {x.page?.desc ? <p className="small muted">In search: {x.page.desc}</p> : null}{x.page?.about ? <p className="small" style={{ whiteSpace: 'pre-wrap' }}>{x.page.about}</p> : null}
      {(x.page?.parts ?? []).map((p, i) => <div key={i}><b className="small">{p.title}</b><p className="small" style={{ whiteSpace: 'pre-wrap' }}>{p.text}</p></div>)}
      {x.page?.contact ? <p className="small">Contact shown to everybody: {x.page.contact}</p> : null}
      {x.page?.image ? <div className="row wrap"><CaseFile url={`/admin/case-files/bizpage/${encodeURIComponent(x.id)}/${x.page.image.slice(7)}`} label="the picture" /><span className="small muted">Its words: {x.page.imageText}</span></div> : null}
      {x.reason ? <p className="small muted">Answer: {x.reason}</p> : null}
      {write ? <div className="row mt">{state === 'waiting' ? <><button className="btn sm prism" disabled={busy} onClick={() => void send(`/admin/business-pages/${x.id}`, { yes: true }, `${x.name}: checked`)}>Yes, make it public</button>
        <button className="btn sm ghost" disabled={busy} onClick={async () => { const t = await why('What has to change? They read this.'); if (t) await send(`/admin/business-pages/${x.id}`, { yes: false, reason: t.slice(0, 300) }, 'Sent back'); }}>Send back</button></> : null}
        {x.live ? <button className="btn sm danger" disabled={busy} onClick={async () => { const t = await why(`Why take the public page of ${x.name} down? They read this.`); if (t) await send(`/admin/business-pages/${x.id}/stop`, { reason: t.slice(0, 300) }, 'The page is down'); }}>Take the public page down</button> : null}</div> : null}</div>)}</Card>;
}
