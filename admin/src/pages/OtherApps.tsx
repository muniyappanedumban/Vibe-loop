/* The 21 new features' own settings (owner's yes, 26 Dec 2026): the keys of the other apps, our accounts that repost with credit, who checks blood requests, and the story book's questions.
   The switches and who gets each one are on the Switch desk ("New features"); every change here asks for a reason and is in the activity record. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, ApprovalPending, useApi } from '../api';
import { noted } from '../noted';
import { sure } from '../Ask';
import { Off, SwitchHere } from '../TurnOn';
import { CrossMoreCard } from './OutsideParts';

type App = { id: string; name: string; switch: string; on: boolean; clientId: string; secretSet: boolean; bot: string; graph: string; backUrl: string | null; linked: number; sent7: number; failed7: number; waiting: number; note: string };
type Who = { id: string; name: string; handle?: string } | null;
const handles = (t: string) => [...new Set(t.split(/[\s,]+/).map(x => x.trim()).filter(Boolean))];
const named = (l: Who[]) => l.map(x => x?.handle ?? x?.id ?? '').filter(Boolean).join(', ');

/** One save at a time, with a reason. Its answer is said beside the button. */
export function useSave(done: () => void) {
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const save = async (what: string, run: (reason: string) => Promise<unknown>, then?: () => void) => {
    const reason = await noted(`${what}\nWhy? (kept in the activity record)`); if (reason === null) return; if (reason.trim().length < 5) { setMsg('Not saved: write a reason of at least 5 letters.'); return; }
    setBusy(true); setMsg(''); try { await run(reason.trim()); setMsg('Saved successfully.'); then?.(); done(); } catch (e) { setMsg(e instanceof ApprovalPending ? 'Sent. A second person must approve it in Approvals.' : `Not saved. ${(e as Error).message}`); } finally { setBusy(false); }
  };
  return { busy, save, say: msg ? <p role="status" className="small">{msg}</p> : null };
}

export function OtherApps() {
  const q = useApi<{ apps: App[]; say: string }>('/admin/cross'); const { Card } = KIT;
  return <><Card title="Sharing to other apps"><p className="muted">What people see when they press Share. While the first switch is on they get our own short list: a chat in Hush, copy, and only the apps switched on below. While it is off the phone shows its own list of every app.</p>
    <SwitchHere k={['shareApps', 'shareWhatsapp', 'shareInstagram', 'shareFacebook', 'shareYoutube', 'shareTelegram', 'shareX', 'shareSms', 'shareMail', 'shareOther']} /><p><a className="btn sm ghost" href="#/switchdesk">Who gets each app</a></p></Card>
    <Card title="Posting to other apps"><p className="muted">{q.data?.say ?? 'People link their own accounts. LoopVib never sees their password.'} Each app has its own switch, and starts off.</p><SwitchHere k={['crossPost', 'crossInbox']} />
    <p><a className="btn sm ghost" href="#/switchdesk">Who gets each feature</a> <a className="btn sm ghost" href="#/userapp">Most posts in a day and other limits</a></p>{q.error ? <Off r={q} /> : !q.data ? <p className="muted" role="status">Loading…</p> : null}</Card>
    {q.data?.apps.map(a => <AppCard key={a.id} a={a} done={q.reload} />)}<CrossMoreCard /><Credit /><Blood /><Story /></>;
}

function AppCard({ a, done }: { a: App; done: () => void }) {
  const { Card, Pill } = KIT; const tg = a.id === 'telegram'; const [id, setId] = useState(a.clientId), [secret, setSecret] = useState(''), [bot, setBot] = useState(a.bot), [graph, setGraph] = useState(a.graph); const { busy, save, say } = useSave(done);
  const ready = a.secretSet && (tg || !!a.clientId); const put = (more: object) => (reason: string) => api('/admin/cross', { method: 'PUT', body: { svc: a.id, clientId: id.trim(), bot: bot.trim(), graph: graph.trim() || 'v24.0', reason, ...more } });
  return <Card title={a.name} extra={<Pill tone={ready ? 'mint' : 'gray'}>{ready ? 'Keys are in' : 'No keys yet'}</Pill>}><p className="muted">{a.note}</p><SwitchHere k={a.switch} />
    <p className="small">{a.linked} accounts linked. Last 7 days: {a.sent7} sent, {a.failed7} not sent, {a.waiting} waiting.</p>
    {a.backUrl ? <p className="small">Address to enter on their developer page: <code>{a.backUrl}</code></p> : null}
    <div className="grid" style={{ gap: 8 }}>{tg ? <label>Bot name<input value={bot} maxLength={64} disabled={busy} placeholder="@our_bot" onChange={e => setBot(e.target.value)} /></label> : <label>App ID<input value={id} maxLength={200} disabled={busy} onChange={e => setId(e.target.value)} /></label>}
      <label>{tg ? 'Bot token' : 'App secret'}<input type="password" autoComplete="new-password" value={secret} maxLength={400} disabled={busy} placeholder={a.secretSet ? 'Saved. Type only to change it' : ''} onChange={e => setSecret(e.target.value)} /></label>
      {['instagram', 'facebook'].includes(a.id) ? <label>Version of their service<input value={graph} maxLength={6} disabled={busy} onChange={e => setGraph(e.target.value)} /></label> : null}</div>
    {say}<div className="row mt" style={{ gap: 8 }}><button className="btn" disabled={busy || (!secret && id === a.clientId && bot === a.bot && graph === a.graph)} onClick={() => void save(`Save the keys of ${a.name}.`, put(secret ? { secret } : {}), () => setSecret(''))}>Save</button>
      {a.secretSet ? <button className="btn danger" disabled={busy} onClick={async () => { if (await sure(`Remove the ${tg ? 'bot token' : 'app secret'} of ${a.name}? Nothing goes there until a new one is saved.`)) void save(`Remove the secret of ${a.name}.`, put({ secret: '' })); }}>Remove the secret</button> : null}</div></Card>;
}

type Ask = { postId: string; text: string; account: Who; author: Who; line: string; state: string };
function Credit() {
  const { Card, Pill } = KIT; const q = useApi<{ accounts: Who[] }>('/admin/credit-reposts'), asks = useApi<{ items: Ask[] }>('/admin/credit-reposts/asks'); const [t, setT] = useState<string | null>(null); const [post, setPost] = useState(''), [acc, setAcc] = useState(''), [line, setLine] = useState(''); const [msg, setMsg] = useState(''); const [wait, setWait] = useState(false);
  const { busy, save, say } = useSave(() => { q.reload(); setT(null); }); const list = q.data?.accounts ?? []; const STATE: Record<string, string> = { asked: 'Waiting for the author', yes: 'Reposted', no: 'The author said no', back: 'The author took it back' };
  const ask = async () => { setWait(true); setMsg(''); try { await api('/admin/credit-reposts/ask', { method: 'POST', body: { postId: post.trim().split('/').pop(), account: acc || list[0]?.id, line: line.trim() } }); setMsg('The author was asked.'); setPost(''); setLine(''); asks.reload(); } catch (e) { setMsg(`Not asked. ${(e as Error).message}`); } finally { setWait(false); } };
  return <Card title="Repost with credit"><p className="muted">Our official accounts ask the author first. The author’s name stays on the repost, and the author can take the yes back at any time.</p><SwitchHere k="creditRepost" />
    {q.error ? <Off r={q} /> : <><label>Our official accounts (names with @, separated by commas)<input value={t ?? named(list)} disabled={busy || !q.data} onChange={e => setT(e.target.value)} /></label>{say}<button className="btn mt" disabled={busy || t === null} onClick={() => void save('Change our official accounts.', reason => api('/admin/credit-reposts', { method: 'PUT', body: { accounts: handles(t ?? ''), reason } }))}>Save</button></>}
    {list.length && !asks.error ? <div className="grid mt" style={{ gap: 8 }}><label>Post (its ID or link)<input value={post} maxLength={200} onChange={e => setPost(e.target.value)} /></label><label>From<select value={acc || list[0]?.id} onChange={e => setAcc(e.target.value)}>{list.map(a => a ? <option key={a.id} value={a.id}>{a.name}</option> : null)}</select></label><label>Our words above it (may be empty)<input value={line} maxLength={300} onChange={e => setLine(e.target.value)} /></label><button className="btn" disabled={wait || !post.trim()} onClick={() => void ask()}>Ask the author</button></div> : null}{msg ? <p role="status" className="small">{msg}</p> : null}
    {asks.data?.items.length ? <table className="tbl mt"><tbody>{asks.data.items.map(a => <tr key={a.postId}><td>{a.text || 'A post without words'}<div className="small muted">{a.author?.name ?? 'account gone'}, asked by {a.account?.name}</div></td><td><Pill tone={a.state === 'yes' ? 'mint' : 'gray'}>{STATE[a.state] ?? a.state}</Pill></td></tr>)}</tbody></table> : null}</Card>;
}

type Req = { id: string; group: string; units: number; hospital: string; when: string; state: string; note: string | null; phone: string; by: Who };
function Blood() {
  const { Card, Pill } = KIT; const q = useApi<{ checkers: Who[]; helpline: string; open: boolean }>('/admin/blood'); const [t, setT] = useState<string | null>(null), [n, setN] = useState<string | null>(null), [look, setLook] = useState(false); const { busy, save, say } = useSave(() => { q.reload(); setT(null); setN(null); });
  return <Card title="Blood help: who checks" extra={q.data ? <Pill tone={q.data.open ? 'mint' : 'gray'}>{q.data.open ? 'Requests can come' : 'No checker yet'}</Pill> : undefined}><p className="muted">A request goes to donors only after one of these staff members phoned the family and the hospital. Without a checker nobody can send a request.</p><SwitchHere k="bloodHelp" />
    {q.error ? <Off r={q} /> : <div className="grid" style={{ gap: 8 }}><label>Staff who check (names with @, separated by commas)<input value={t ?? named(q.data?.checkers ?? [])} disabled={busy || !q.data} onChange={e => setT(e.target.value)} /></label><label>Helpline shown to people<input value={n ?? q.data?.helpline ?? ''} maxLength={11} inputMode="numeric" disabled={busy || !q.data} onChange={e => setN(e.target.value.replace(/\D/g, ''))} /></label>{say}
      <button className="btn" disabled={busy || (t === null && n === null) || (n ?? q.data?.helpline ?? '').length < 3} onClick={() => void save('Change who checks blood requests.', reason => api('/admin/blood', { method: 'PUT', body: { checkers: handles(t ?? named(q.data?.checkers ?? [])), helpline: n ?? q.data?.helpline, reason } }))}>Save</button></div>}
    <p className="mt"><button className="btn ghost" aria-expanded={look} onClick={() => setLook(!look)}>{look ? 'Close the requests' : 'Open the requests (checkers only, each look is recorded)'}</button></p>{look ? <Requests /> : null}</Card>;
}
function Requests() {
  const { ApiErr } = KIT; const q = useApi<{ items: Req[] }>('/admin/blood/requests'); const { busy, save, say } = useSave(q.reload); if (q.error) return <ApiErr msg={q.error} off={q.off} retry={q.reload} />; if (!q.data) return <p className="muted" role="status">Loading…</p>;
  const decide = (r: Req, ok: boolean) => void save(`${ok ? 'Approve' : 'Refuse'}: ${r.group}, ${r.hospital}. The family reads this note.`, note => api(`/admin/blood/requests/${r.id}`, { method: 'POST', body: { ok, note } }));
  return <>{say}{q.data.items.length ? <table className="tbl"><tbody>{q.data.items.map(r => <tr key={r.id}><td><b>{r.group}</b>, {r.units} units, {r.when}<div className="small">{r.hospital}</div><div className="small muted">{r.by?.name}, <a href={`tel:${r.phone}`}>{r.phone}</a></div>{r.note ? <div className="small">{r.note}</div> : null}</td>
    <td className="r">{r.state === 'waiting' ? <><button className="btn sm" disabled={busy} onClick={() => decide(r, true)}>I phoned, it is true</button> <button className="btn sm ghost" disabled={busy} onClick={() => decide(r, false)}>Refuse</button></> : r.state === 'open' ? 'Donors were asked' : 'Refused'}</td></tr>)}</tbody></table> : <p className="muted">No requests are waiting.</p>}</>;
}

function Story() {
  const { Card } = KIT; const q = useApi<{ items: string[]; own: boolean }>('/admin/story-questions'); const [t, setT] = useState<string | null>(null); const { busy, save, say } = useSave(() => { q.reload(); setT(null); }); const now = t ?? (q.data?.items ?? []).join('\n'); const items = now.split('\n').map(x => x.trim()).filter(x => x.length >= 5);
  return <Card title="Story book: the weekly questions"><p className="muted">One question on each line, asked in this order, one a week. What people answered already keeps its own question.</p><SwitchHere k="storyBook" />
    {q.error ? <Off r={q} /> : <><textarea aria-label="Questions" rows={10} style={{ width: '100%' }} value={now} disabled={busy || !q.data} onChange={e => setT(e.target.value)} />{say}<button className="btn mt" disabled={busy || t === null || !items.length || items.length > 200} onClick={() => void save('Change the weekly questions.', reason => api('/admin/story-questions', { method: 'PUT', body: { items, reason } }))}>Save {items.length} questions</button></>}</Card>;
}
