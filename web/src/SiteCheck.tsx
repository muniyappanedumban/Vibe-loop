/* Check my website (Growth 10; features.siteCheck, OFF). Only a website the person proved is theirs; the server opens it and says what it saw. */
import { useState } from 'react';
import { api, when } from './api';
import { ask } from './ask';
import { Empty, Field, FormError, Gate, useAction, useLoad } from './ui';

type Line = { key: string; name: string; state: 'good' | 'fix' | 'unknown'; say: string };
type Site = { host: string; token: string; tag: string; file: string; proved: boolean; at: number | null; report: Line[] | null };
type Sites = { items: Site[]; most: number; left: number };
const WORD = { good: 'Good', fix: 'To improve', unknown: 'Not known' }, PILL = { good: 'pill pill--ok', fix: 'pill pill--warn', unknown: 'pill' };

export function SiteCheck() {
  const q = useLoad(() => api<Sites>('/business/sites'), []); const a = useAction(); const [url, setUrl] = useState('');
  const go = (path: string, method: string, body?: unknown) => a.run(async () => { await api(`/business/sites${path}`, { method, body }); setUrl(''); q.reload(); });
  return <div data-mscreen="SiteCheck"><h1>Check my website</h1><p className="muted">We open your website the way a visitor does and say what can be better. First you show us that it is yours.</p>
    <FormError err={a.err} />
    <Gate q={q}>{d => <>
      {d.items.map(s => <div key={s.host} className="card"><div className="row"><h2 style={{ margin: 0 }}>{s.host}</h2><span className={s.proved ? 'pill pill--ok' : 'pill pill--warn'}>{s.proved ? 'Yours' : 'Not shown yet'}</span><span className="grow" />
        {s.proved ? <button className="btn btn--primary" disabled={a.busy || !d.left} onClick={() => go(`/${s.host}/check`, 'POST')}>{a.busy ? 'Reading…' : 'Check now'}</button> : null}
        <button className="btn btn--link" disabled={a.busy} onClick={async () => { if (await ask(`Take ${s.host} away? Its last report goes too.`, 'Take away')) go(`/${s.host}`, 'DELETE'); }}>Take away</button></div>
        {s.proved ? null : <><p>Do one of these two, then press the button.</p><p>1. Put this line into the head of your first page:<br /><code>{s.tag}</code></p><p>2. Or make a text file <code>{s.file}</code> on your website with only these words in it:<br /><code>{s.token}</code></p>
          <button className="btn btn--primary" disabled={a.busy} onClick={() => go(`/${s.host}/prove`, 'POST')}>{a.busy ? 'Looking…' : 'I have done it'}</button></>}
        {s.report ? <><p className="muted small">Last looked at {when(s.at)}</p><div className="table-wrap"><table><thead><tr><th scope="col">What</th><th scope="col">How</th><th scope="col">What we saw</th></tr></thead>
          <tbody>{s.report.map(x => <tr key={x.key}><td>{x.name}</td><td><span className={PILL[x.state]}>{WORD[x.state]}</span></td><td>{x.say}</td></tr>)}</tbody></table></div></> : null}</div>)}
      {d.items.length ? null : <Empty title="No website yet" />}
      {d.items.some(s => s.proved) ? <p className="muted small">{d.left ? `${d.left} ${d.left === 1 ? 'check' : 'checks'} left today` : 'No checks left today. Come back tomorrow.'}</p> : null}
      {d.items.length < d.most ? <form className="card" onSubmit={e => { e.preventDefault(); go('', 'POST', { url: url.trim() }); }}><Field label="Address of your website"><input value={url} onChange={e => setUrl(e.target.value)} placeholder="www.mystore.in" maxLength={300} /></Field><button className="btn" disabled={a.busy || url.trim().length < 4}>Add</button></form> : null}
    </>}</Gate></div>;
}
