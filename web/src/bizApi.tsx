// Business Messaging API, the business's developer page (owner 15 Dec, preview boards 1, 2, 3 and 6). Draws nothing while bizApi is off or the
// business may not use it. Keys are shown once; LoopVib keeps only a hash. Webhook events reuse "Send events to your own system" above.
import { useState } from 'react';
import { api, ApiError, API_URL, when } from './api';
import { ask } from './ask';
import { CopyButton, ErrorBox, Field, FormError, Loading, useAction, useLoad } from './ui';
import { example, ipList, keyProblem, planLine, PURPOSE_WORDS, SCOPE_WORDS, STATE_WORDS, TPL_WORDS, tplProblem, type Key, type Panel } from './bizApiModel';

const quiet = <T,>(p: Promise<T>) => p.catch(e => { if (e instanceof ApiError && [403, 404, 405].includes(e.status)) return null; throw e; });
const DAYS = ['6 days ago', '5', '4', '3', '2', 'Yesterday', 'Today'];

export function BusinessApi() {
  const q = useLoad(() => quiet(api<Panel>('/business/api')), []);
  const c = q.data;
  if (q.error) return <section className="card" aria-labelledby="bizapi-title"><h2 id="bizapi-title">Business API</h2><ErrorBox error={q.error} retry={q.reload} /></section>;
  if (q.loading && !c) return <Loading rows={2} label="Loading the Business API" />;
  if (!c) return null;
  return (
    <section className="card" data-mscreen="BusinessApi" aria-labelledby="bizapi-title">
      <h2 id="bizapi-title">Business API</h2>
      <p className="muted small">Let your shop, booking or billing system message your customers in LoopVib. Only people who said yes or wrote to you first can get messages, never one who pressed Stop.{c.rules.rule24h ? ' After 24 hours since a person last wrote, only an approved template can be sent.' : ''}</p>
      <Keys c={c} done={q.reload} />
      {c.parts.bizApiTemplates && <Templates c={c} done={q.reload} />}
      <Use c={c} />
      <Guide c={c} />
    </section>
  );
}

function Keys({ c, done }: { c: Panel; done: () => void }) {
  const a = useAction(); const [name, setName] = useState(''); const [scopes, setScopes] = useState<string[]>(['send', 'status']); const [day, setDay] = useState('1000'); const [purposes, setPurposes] = useState<string[]>([]);
  const [ips, setIps] = useState(''); const [test, setTest] = useState(false); const [shown, setShown] = useState('');
  const make = () => a.run(async () => { const p = keyProblem(name, scopes, day, ips) ?? (c.purposes?.length && !purposes.length ? 'Choose at least one purpose.' : null); if (p) throw new Error(p);
    const r = await api<Key & { key: string }>('/business/api/keys', { method: 'POST', body: { name: name.trim(), scopes, ...(purposes.length ? { purposes } : {}), dayLimit: Number(day), ips: ipList(ips), test } });
    setShown(r.key); setName(''); done(); });
  const rotate = (k: Key) => a.run(async () => { if (!await ask(`Make a new key for "${k.name}"? The old one keeps working for 24 hours, then stops.`, 'Make a new key')) return;
    setShown((await api<{ key: string }>(`/business/api/keys/${k.id}/rotate`, { method: 'POST' })).key); done(); });
  const revoke = (k: Key) => a.run(async () => { if (!await ask(`Revoke "${k.name}"? It stops working at once.`, 'Revoke')) return; await api(`/business/api/keys/${k.id}`, { method: 'DELETE' }); done(); });
  return <>
    <h3>Keys</h3>
    {shown && <div className="state" role="status"><p><b>Copy this key now. We show it only once.</b></p><p style={{ overflowWrap: 'anywhere' }}>{shown}</p>
      <div className="row"><CopyButton text={shown} label="Copy key" /><button type="button" className="btn" onClick={() => setShown('')}>I have saved it</button></div></div>}
    {c.keys.length > 0 && <div className="table-wrap"><table><thead><tr><th scope="col">Name</th><th scope="col">Can</th><th scope="col">Last used (IST)</th><th scope="col">State</th><th scope="col"><span className="sr-only">Actions</span></th></tr></thead>
      <tbody>{c.keys.map(k => <tr key={k.id}><td><b>{k.name}</b>{k.test && <> <span className="pill pill--muted">Test</span></>}<br /><span className="small muted">…{k.last4} · {k.dayLimit.toLocaleString('en-IN')} a day{k.ips.length ? ` · ${k.ips.length} addresses` : ''}</span></td>
        <td className="small">{[...k.scopes.map(s => SCOPE_WORDS[s] ?? s), ...(k.purposes ?? []).map(s => PURPOSE_WORDS[s] ?? s)].join(', ')}</td><td className="nowrap small">{k.lastUsedAt ? when(k.lastUsedAt) : 'Not yet'}</td>
        <td><span className={`pill pill--${k.state === 'active' ? 'ok' : 'muted'}`}>{STATE_WORDS[k.state]}</span></td>
        <td>{c.owner && k.state === 'active' && <div className="row"><button type="button" className="btn" disabled={a.busy} onClick={() => rotate(k)}>New key</button><button type="button" className="btn btn--danger" disabled={a.busy} onClick={() => revoke(k)}>Revoke</button></div>}</td></tr>)}</tbody></table></div>}
    {c.owner ? <form onSubmit={e => { e.preventDefault(); make(); }}>
      <div className="grid2"><Field label="Name of the key"><input value={name} onChange={e => setName(e.target.value)} maxLength={60} placeholder="Billing system" /></Field>
        <Field label="Most messages a day" hint={`Up to ${c.rules.perKeyDay.toLocaleString('en-IN')}`}><input inputMode="numeric" value={day} onChange={e => setDay(e.target.value)} /></Field></div>
      <fieldset><legend className="small">This key may</legend>{c.scopes.map(s => <label key={s} className="check"><input type="checkbox" checked={scopes.includes(s)} onChange={e => setScopes(x => e.target.checked ? [...x, s] : x.filter(y => y !== s))} /> {SCOPE_WORDS[s] ?? s}</label>)}</fieldset>
      {c.purposes?.length ? <fieldset><legend className="small">Used for</legend>{c.purposes.map(s => <label key={s} className="check"><input type="checkbox" checked={purposes.includes(s)} onChange={e => setPurposes(x => e.target.checked ? [...x, s] : x.filter(y => y !== s))} /> {PURPOSE_WORDS[s] ?? s}</label>)}</fieldset> : null}
      <Field label="Only from these IP addresses (optional)" hint="One per line. Empty: from anywhere."><textarea rows={2} value={ips} onChange={e => setIps(e.target.value)} /></Field>
      {c.parts.bizApiSandbox && <label className="check"><input type="checkbox" checked={test} onChange={e => setTest(e.target.checked)} /> Test key: reaches only your own team, never billed</label>}
      <FormError err={a.err} /><div className="row"><button className="btn btn--primary" disabled={a.busy}>Make a key</button></div>
    </form> : <p className="small muted">Only the business's owner can make, change or revoke keys.</p>}
  </>;
}

function Templates({ c, done }: { c: Panel; done: () => void }) {
  const a = useAction(); const [name, setName] = useState(''); const [text, setText] = useState(''); const [kind, setKind] = useState('update');
  const raji = useLoad(() => api<{ tools: { id: string; on: boolean }[] }>('/raji/business').then(r => r.tools.some(t => t.id === 'template' && t.on)).catch(() => false), []);      // RAJI for business, off until the admin opens it
  const draft = () => a.run(async () => { if (text.trim().length < 5) throw new Error('Write in a few words what the message is about, then tap Draft with RAJI.'); setText((await api<{ text: string }>('/raji/business/template', { method: 'POST', body: { about: text.trim().slice(0, 300) } })).text); });
  const add = () => a.run(async () => { const p = tplProblem(name, text); if (p) throw new Error(p);
    await api('/business/api/templates', { method: 'POST', body: { name, text: text.trim(), kind } }); setName(''); setText(''); done(); });
  return <>
    <h3>Message templates</h3>
    <p className="small muted">The first message to a person, and any message after 24 hours of quiet, uses a template that LoopVib staff approved. Write fields as {'{{name}}'}.</p>
    {c.templates.map(t => <div key={t.id} className="state"><p><b>{t.name}</b> <span className={`pill pill--${t.status === 'ok' ? 'ok' : t.status === 'no' ? 'warn' : 'muted'}`}>{TPL_WORDS[t.status]}</span></p>
      <p className="small">{t.text}</p>{t.status === 'no' && <p className="small">Why: {t.reason}</p>}
      <button type="button" className="btn btn--link" disabled={a.busy} onClick={() => a.run(async () => { if (await ask(`Remove the template "${t.name}"?`, 'Remove')) { await api(`/business/api/templates/${t.id}`, { method: 'DELETE' }); done(); } })}>Remove</button></div>)}
    <form onSubmit={e => { e.preventDefault(); add(); }}>
      <div className="grid2"><Field label="Name" hint="Like order_ready"><input value={name} onChange={e => setName(e.target.value)} maxLength={60} /></Field>
        <Field label="Kind"><select value={kind} onChange={e => setKind(e.target.value)}><option value="update">Update</option><option value="reminder">Reminder</option></select></Field></div>
      <Field label="Message"><textarea rows={3} maxLength={1000} value={text} onChange={e => setText(e.target.value)} placeholder="Hi {{name}}, your order {{order}} is ready." /></Field>
      <FormError err={a.err} /><div className="row"><button className="btn" disabled={a.busy}>Send for review</button>{raji.data === true && <button type="button" className="btn btn--link" disabled={a.busy} onClick={draft}>Draft with RAJI</button>}</div>
    </form>
  </>;
}

function Use({ c }: { c: Panel }) {
  const top = Math.max(1, ...c.usage.days);
  return <>
    <h3>Use and bill</h3>
    <div className="row" role="img" aria-label={`Messages in the last 7 days: ${c.usage.days.join(', ')}`} style={{ alignItems: 'flex-end', gap: 6, height: 80 }}>
      {c.usage.days.map((n, i) => <div key={i} title={`${DAYS[i]}: ${n}`} style={{ flex: 1, height: `${Math.max(4, (n / top) * 100)}%`, background: 'var(--accent, #2F6BFF)', borderRadius: '6px 6px 2px 2px' }} />)}
    </div>
    <p className="small">{c.usage.month.toLocaleString('en-IN')} messages in the last 30 days (test keys not counted). {planLine(c.plan)}. Prices are set by LoopVib; nothing is charged while no price is set.</p>
  </>;
}

function Guide({ c }: { c: Panel }) {
  const ok = c.templates.find(t => t.status === 'ok');
  return <details><summary>Guide for your developer</summary>
    <p className="small">Send to <code>POST {API_URL}/v1/business-api/messages</code> with <code>Authorization: Bearer YOUR_KEY</code>. Add an <code>Idempotency-Key</code> header: the same key twice sends once.</p>
    <pre className="small" style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>{example(API_URL, ok)}</pre><CopyButton text={example(API_URL, ok)} label="Copy example" />
    <p className="small">Reply: <code>{'{"id": "bam_…", "status": "sent"}'}</code>. Read the status at <code>GET /v1/business-api/messages/ID</code>: sent, delivered or read, and whether the person pressed Stop.</p>
    <p className="small">Refusals: <code>403 not_allowed</code> (the person did not say yes, or pressed Stop), <code>403 outside_24h</code> (use a template), <code>429</code> (a limit). Limits: {c.rules.perMinute} a minute for your business, and each key's own daily number.</p>
    {c.parts.bizApiEvents && <p className="small">Events (message sent, said yes, pressed Stop) go to the address in "Send events to your own system", signed with <code>X-VibeLoop-Signature: t=…,v1=HMAC-SHA256(key, "t.body")</code>. Refuse a message whose time is more than 5 minutes old.</p>}
  </details>;
}
