/* What the app had alone, on the website too (features.adsSamePages, OFF): on a campaign the check before sending, the whole cost and the QR codes; the notices and the week of the business; staff's bundles. Each also keeps its own switch. */
import { useState } from 'react';
import qrcode from 'qrcode-generator';
import { api, API_URL, rupees, when } from './api';
import { CHECK, daysOf, KIND, LEVEL, noticeLink, qrLink, same, scans, waitsFor, type Bill, type Bundle, type Check, type Notice, type Qr, type Week } from './sameModel';
import { qrPath } from './signinFlow';
import { CopyButton, Empty, FormError, Gate, useAction, useLoad } from './ui';

type Camp = { id: string; status: string };
const useF = () => useLoad(() => api<{ features?: Record<string, unknown> }>('/app-config').then(c => c.features ?? {}).catch(() => ({})), []).data;

/** Under the numbers of one campaign. */
export function SameCampaign({ c }: { c: Camp }) {
  const f = useF(), toSend = ['draft', 'changes', 'rejected'].includes(c.status);
  return <>{toSend && same(f, 'adPreCheck') ? <AdCheck id={c.id} /> : null}{toSend && same(f, 'billPreview') ? <WholeCost id={c.id} /> : null}
    {['approved', 'active'].includes(c.status) && same(f, 'adworks.qrConnect') ? <QrCodes id={c.id} /> : null}</>;
}
function AdCheck({ id }: { id: string }) {
  const a = useAction(); const [d, setD] = useState<Check | null>(null);
  return <section className="card" aria-labelledby="ck-h"><h2 id="ck-h">Check before you send</h2>
    {d ? <><dl className="dl">{d.items.map(i => <div key={i.key}><dt>{CHECK[i.key]}</dt><dd><span className={i.level === 'ok' ? 'pill pill--ok' : 'pill pill--warn'}>{LEVEL[i.level]}</span>{i.say.map(x => <p key={x} className="small">{x}</p>)}</dd></div>)}</dl><p className="muted small">{d.note}</p></> : null}
    <FormError err={a.err} /><button className="btn" disabled={a.busy} onClick={() => a.run(async () => setD(await api<Check>(`/business/campaigns/${id}/check`)))}>{a.busy ? 'Looking…' : d ? 'Check again' : 'Check my ad'}</button></section>;
}
function WholeCost({ id }: { id: string }) {
  const q = useLoad(() => api<Bill>(`/business/campaigns/${id}/bill-preview`), [id]);
  return <section className="card" aria-labelledby="bl-h"><h2 id="bl-h">What it will cost</h2><Gate q={q}>{b => <><dl className="dl">{b.lines.map(l => <div key={l.code}><dt>{l.label}</dt><dd>{rupees(l.amount)}</dd></div>)}
    <div><dt>You pay at most</dt><dd><b>{rupees(b.totalMax)}</b>{b.tax > 0 ? <span className="muted small"> with {rupees(b.tax)} GST ({b.taxPct}%)</span> : null}</dd></div></dl>
    <p className="muted small">{b.paymentNeeded ? `Your ad wallet needs ${rupees(b.paymentNeeded)} more before it starts.` : 'Your ad wallet has enough.'} {b.refundTerms}</p></>}</Gate></section>;
}
function QrCodes({ id }: { id: string }) {
  const q = useLoad(() => Promise.all([api<{ items: Qr[] }>(`/business/campaigns/${id}/qr-codes`), api<{ creatives: { id: string; status: string; title?: string; format: string }[] }>(`/business/campaigns/${id}/creatives`)]).then(([x, y]) => ({ codes: x.items, ads: y.creatives.filter(p => p.status === 'approved') })), [id]); const a = useAction();
  if (q.data && !q.data.ads.length) return null;
  return <section className="card" aria-labelledby="qr-c"><h2 id="qr-c">QR codes</h2><p className="muted small">Each code opens the ad’s own page and stops when the campaign or the ad stops.</p>
    <Gate q={q}>{d => <div className="cards">{d.ads.map(p => { const r = d.codes.find(x => x.creativeId === p.id), name = p.title || p.format.replace(/_/g, ' '); if (!r) return <div key={p.id}><h3>{name}</h3><button className="btn" disabled={a.busy} onClick={() => a.run(async () => { await api(`/business/campaigns/${id}/qr/${encodeURIComponent(p.id)}`, { method: 'POST' }); q.reload(); })}>Make a QR code</button></div>;
      const link = qrLink(API_URL, r.path), g = qrcode(0, 'M'); g.addData(link); g.make(); const path = qrPath(g.getModuleCount(), (y, x) => g.isDark(y, x));
      return <div key={p.id}><h3>{name}</h3><svg role="img" aria-label={`QR code of ${name}`} viewBox={path.box} shapeRendering="crispEdges" style={{ display: 'block', width: 180, maxWidth: '100%', background: '#fff', borderRadius: 12 }}><path d={path.d} fill="#0E1838" /></svg>
        <p className="small">Opened {scans(r.scans).toLocaleString('en-IN')} {scans(r.scans) === 1 ? 'time' : 'times'}</p><CopyButton text={link} label="Copy link" /></div>; })}</div>}</Gate><FormError err={a.err} /></section>;
}

type Page = { items: Notice[]; nextBefore: number | null; nextBeforeId?: string | null };
export function Notices() {
  const q = useLoad(() => api<Page>('/business/notifications?limit=30'), []); const a = useAction();
  const more = (p: Page) => a.run(async () => { const n = await api<Page>(`/business/notifications?limit=30&before=${p.nextBefore}${p.nextBeforeId ? `&beforeId=${encodeURIComponent(p.nextBeforeId)}` : ''}`); q.setData({ ...n, items: [...p.items, ...n.items] }); });
  const read = (p: Page, id: string) => a.run(async () => { await api(`/business/notifications/${encodeURIComponent(id)}/read`, { method: 'POST' }); q.setData({ ...p, items: p.items.map(x => x.id === id ? { ...x, read: true } : x) }); });
  return <section data-mscreen="Notices" className="page narrow"><h1>Notifications</h1><FormError err={a.err} /><Gate q={q}>{p => p.items.length ? <>{p.items.map(n => { const to = noticeLink(n.route); return <article key={n.id} className="card">
    <h2>{to ? <a href={to}>{n.title}</a> : n.title}{n.read ? null : <> <span className="pill pill--warn">New</span></>}</h2><p>{n.body}</p><p className="muted small">{when(n.at)}</p>
    {n.read ? null : <button className="btn btn--link" disabled={a.busy} onClick={() => read(p, n.id)}>Mark as read for everybody</button>}</article>; })}
    {p.nextBefore != null ? <button className="btn" disabled={a.busy} onClick={() => more(p)}>Show more</button> : null}</> : <Empty title="No notifications yet">News about your ads, money and account appears here.</Empty>}</Gate></section>;
}

export function MyWeek() {
  const [from, setFrom] = useState<number | null>(null); const q = useLoad(() => api<Week>(`/business/week${from ? `?from=${from}` : ''}`), [from]);
  const name = (ms: number) => new Date(ms).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', weekday: 'long', day: 'numeric', month: 'short' });
  return <section data-mscreen="MyWeek" className="page narrow"><h1>My week</h1><p className="muted">Posts, ads, messages and banners, and who must still say yes.</p>
    <Gate q={q}>{w => <><div className="row"><button className="btn" onClick={() => setFrom(w.from - 1)}>Week before</button><button className="btn" onClick={() => setFrom(w.until)}>Next week</button></div>
      {daysOf(w).map(d => <section key={d.at} className="card"><h2>{name(d.at)}</h2>{d.festivals.map(x => <p key={x.name}><span className="pill">{x.name}</span></p>)}
        {d.items.length ? <ul>{d.items.map(x => <li key={x.kind + x.id}>{KIND[x.kind]}: {x.kind === 'ad' ? <a href={`#/campaigns/${x.id}`}>{x.title}</a> : x.title || 'Untitled'}{x.until && x.until > w.until ? ', goes on after this week' : ''}{x.waits ? <span className="muted">. Waits for {waitsFor(x.waits)}</span> : null}</li>)}</ul> : d.festivals.length ? null : <p className="muted small">Nothing planned.</p>}</section>)}</>}</Gate></section>;
}

/** In the campaign form: staff's ready choices of places, days and one price. It only fills in the form. */
export function Bundles({ pick }: { pick: (b: Bundle) => void }) {
  const f = useF(), on = same(f, 'adBundles'); const q = useLoad(() => on ? api<{ items: Bundle[] }>('/business/ad-bundles').then(r => r.items).catch(() => [] as Bundle[]) : Promise.resolve([] as Bundle[]), [on]);
  return q.data?.length ? <fieldset className="field"><legend className="field__label">Bundles</legend><p className="muted small">One price for all of it. You can still change everything.</p><div className="row">{q.data.map(b => <button type="button" key={b.name} className="btn" title={b.line} onClick={() => pick(b)}>{b.name}, {rupees(b.price)}, {b.days} {b.days === 1 ? 'day' : 'days'}</button>)}</div></fieldset> : null;
}
