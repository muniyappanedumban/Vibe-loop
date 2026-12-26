/* Add-ons desk: remove what was reported, and set the weekly and daily prompts. What each list shows is in ../addonDesk.ts. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { CheerReports, ColourDays, ProductOnPost } from './SmallCards';
import { BY_NUMBER, SECTIONS, address, ready, type Row, type Section } from '../addonDesk';

const no = (e: unknown) => e instanceof Error ? e.message : String(e);

export function AddonDesk() {
  const { Card } = KIT; const [key, setKey] = useState(SECTIONS[0].key); const sec = SECTIONS.find(x => x.key === key)!;
  const me = useApi<{ perms: string[] }>('/admin/me/permissions'); const can = !!me.data?.perms.includes('moderation.write'); const del = can && !!me.data?.perms.includes('moderation.delete');
  return <div className="grid">
    <Card title="Add-ons: what people made" extra={<select aria-label="What to look at" value={key} onChange={e => setKey(e.target.value)}>{SECTIONS.map(x => <option key={x.key} value={x.key}>{x.title}</option>)}</select>}>
      <List key={key} sec={sec} can={can} del={del} /></Card>
    {del ? <ByNumber /> : null}{me.data?.perms.includes('moderation.delete') ? <ProductOnPost /> : null}
    {me.data?.perms.includes('content.read') ? <><CheerReports can={can} /><ColourDays can={me.data.perms.includes('content.write')} /></> : null}
  </div>;
}

function List({ sec, can, del }: { sec: Section; can: boolean; del: boolean }) {
  const { ApiErr } = KIT; const q = useApi<Row[]>(address(sec.path)); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [sure, setSure] = useState<string | null>(null); const [edit, setEdit] = useState<string | null>(null);
  const run = async (f: () => Promise<unknown>, text: string) => { setBusy(true); setMsg(null); try { await f(); setMsg({ ok: true, text }); setEdit(null); } catch (e) { setMsg({ ok: false, text: no(e) }); } finally { setBusy(false); setSure(null); q.reload(); } };
  if (q.error) return <ApiErr msg={q.error} off={q.off} retry={q.reload} />;
  if (!q.data) return <p className="muted" role="status">Loading…</p>;
  const form = (row: Row | null) => sec.set ? <SetForm set={sec.set} row={row} busy={busy} send={body => run(() => api(address(sec.set!.path), { method: sec.set!.method, body }), 'Saved successfully.')} /> : null;
  return <>
    {msg ? <p className={msg.ok ? 'small' : 'small error'} role={msg.ok ? 'status' : 'alert'}>{msg.text}</p> : null}
    {can && sec.set && !sec.set.keep ? form(null) : null}
    {!q.data.length ? <p className="empty">Nothing here.</p> : <table className="stack"><tbody>{q.data.map(r => { const id = String(r[sec.id]); const [head, ...more] = sec.say(r);
      return <tr key={id}><td><b>{head}</b>{more.filter(Boolean).map((t, i) => <div key={i} className="small muted">{t}</div>)}{edit === id ? form(r) : null}</td>
        <td className="r"><div className="row end">
          {can && sec.set?.keep ? <button className="btn sm ghost" aria-expanded={edit === id} onClick={() => setEdit(edit === id ? null : id)}>{sec.set.label}</button> : null}
          {can ? sec.acts?.filter(a => a.when(r)).map(a => a.action === 'remove' && sure !== id ? <button key={a.action} className="btn sm ghost" disabled={busy} onClick={() => setSure(id)}>{a.label}</button>
            : <button key={a.action} className={'btn sm ' + (a.action === 'remove' ? 'danger' : 'ghost')} disabled={busy} onClick={() => run(() => api(address(sec.actPath!, id), { method: 'POST', body: { action: a.action } }), 'Done')}>{a.action === 'remove' ? 'Yes, remove for good' : a.label}</button>) : null}
          {del && sec.remove && (sec.key !== 'words' || r.custom) ? sure === id ? <button className="btn sm danger" disabled={busy} onClick={() => run(() => api(address(sec.remove!, id), { method: 'DELETE' }), 'Removed')}>Yes, remove for good</button>
            : <button className="btn sm ghost" disabled={busy} aria-label={`Remove: ${head}`} onClick={() => setSure(id)}>Remove</button> : null}
          {sure === id ? <button className="btn sm ghost" disabled={busy} onClick={() => setSure(null)}>Back</button> : null}</div></td></tr>; })}</tbody></table>}
  </>;
}

function SetForm({ set, row, busy, send }: { set: NonNullable<Section['set']>; row: Row | null; busy: boolean; send: (body: Row) => void }) {
  const [f, setF] = useState<Record<string, string>>(() => Object.fromEntries(set.fields.map(x => [x.name, row && typeof row[x.name] === 'string' ? String(row[x.name]) : '']))); const r = ready(set, f, row, Date.now());
  return <div className="row mt" style={{ flexWrap: 'wrap', alignItems: 'end' }}>{set.fields.map(x => <label key={x.name} className="lbl" style={{ display: 'grid', gap: 4 }}>{x.label}<input value={f[x.name]} maxLength={x.max} inputMode={x.kind === 'days' ? 'numeric' : undefined} onChange={e => setF({ ...f, [x.name]: e.target.value })} /></label>)}
    <button className="btn sm" disabled={busy || !r.body} onClick={() => r.body && send(r.body)}>{set.label}</button></div>;
}

function ByNumber() {
  const { Card } = KIT; const [kind, setKind] = useState(BY_NUMBER[0][0]); const [id, setId] = useState(''); const [sure, setSure] = useState(false); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const go = async () => { setBusy(true); setMsg(null); try { await api(address(kind, id.trim()), { method: 'DELETE' }); setMsg({ ok: true, text: 'Done. If nothing had that number, nothing was removed.' }); setId(''); } catch (e) { setMsg({ ok: false, text: no(e) }); } finally { setBusy(false); setSure(false); } };
  return <Card title="Remove by its number"><p className="note">For things staff don’t read: use the number from the report.</p>
    {msg ? <p className={msg.ok ? 'small' : 'small error'} role={msg.ok ? 'status' : 'alert'}>{msg.text}</p> : null}
    <div className="row" style={{ flexWrap: 'wrap' }}><select aria-label="What it is" style={{ maxWidth: '100%' }} value={kind} onChange={e => { setKind(e.target.value); setSure(false); }}>{BY_NUMBER.map(([p, l]) => <option key={p} value={p}>{l}</option>)}</select>
      <input aria-label="Number" placeholder="Number from the report" maxLength={60} value={id} onChange={e => { setId(e.target.value); setSure(false); }} />
      {sure ? <><button className="btn sm danger" disabled={busy} onClick={go}>Yes, remove for good</button><button className="btn sm ghost" onClick={() => setSure(false)}>Back</button></> : <button className="btn sm" disabled={busy || id.trim().length < 3} onClick={() => setSure(true)}>Remove</button>}</div></Card>;
}
