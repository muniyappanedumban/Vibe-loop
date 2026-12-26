/* Settings that lived only on the server until 26 Dec 2026: every one now has its place on a page. Nothing here is a new rule or a new store; each card
   calls the address it already had. Every change asks for a reason. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { sure } from '../Ask';
import { Off, SwitchHere } from '../TurnOn';
import { useSave } from './OtherApps';
import { codeWord } from '../plainWords';
import { toPaise } from '../bizApi';

const day = (ms: number) => new Date(ms).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
/** A date box is India time; its last minute when it is an end. */
const ist = (d: string, end = false) => Date.parse(`${d}T${end ? '23:59:00' : '00:00:00'}+05:30`);
const rs = (paise: number | null | undefined) => paise == null ? 'Not known' : `₹${(paise / 100).toLocaleString('en-IN')}`;
const whole = (s: string) => Number(s.replace(/\D/g, '') || 0);
const Load = ({ q }: { q: { error: string | null; data: unknown } }) => q.data ? null : <p className="muted" role="status">Loading…</p>;

export function MoreControls() {
  return <><Points /><InviteAsks /><BrandCards /><AdCredit /><HouseAds /><PlaceStops /><Connections /><OwnComputer /><Meaning /><AnswerSorter /><NightQuestions /><Steps /><SiteReports /><People /><TaxMonth /></>;
}

type Rules = { on: boolean; per100: number; cap: number; days: number; worth: number };
function Points() {
  const { Card } = KIT; const q = useApi<Rules>('/admin/shop/loyalty'); const [f, setF] = useState<Rules | null>(null); const [rupees, setRupees] = useState<string | null>(null); const { busy, save, say } = useSave(() => { q.reload(); setF(null); setRupees(null); }); const v = f ?? q.data;
  const box = (k: 'per100' | 'cap' | 'days', label: string) => <label>{label}<input inputMode="numeric" disabled={busy} value={v ? String(v[k]) : ''} onChange={e => v && setF({ ...v, [k]: whole(e.target.value) })} /></label>;
  return <Card title="Points from shops"><p className="muted">A buyer gets points when an order from a shop that takes part is delivered. The shop gives the money off, LoopVib does not pay it.</p><SwitchHere k={['shopRewards', 'shopLoyalty']} />{q.error ? <Off r={q} /> : !v ? <Load q={q} /> : <>
    <label className="row" style={{ gap: 8 }}><input type="checkbox" checked={v.on} disabled={busy} onChange={e => setF({ ...v, on: e.target.checked })} /> Shops may give points</label>
    <div className="grid" style={{ gap: 8 }}>{box('per100', 'Points for each ₹100')}{box('cap', 'Most points for one order')}{box('days', 'Days the points last')}<label>One point is worth (₹)<input inputMode="decimal" disabled={busy} value={rupees ?? (v ? String(v.worth / 100) : '')} onChange={e => { if (v) { setRupees(e.target.value); setF({ ...v, worth: toPaise(e.target.value) || 0 }); } }} /></label></div>
    {say}<button className="btn mt" disabled={busy || !f || f.days < 1 || f.worth < 1} onClick={() => void save('Change the points from shops.', () => api('/admin/shop/loyalty', { method: 'PUT', body: v }))}>Save</button></>}</Card>;
}

type Ask = { key: string; handle: string | null; label: string; cost: number; at: number; done: boolean };
/** Points a person got for friends who joined are asked for as one ad credit or one Party extra; staff give it by hand and tick it here. */
function InviteAsks() {
  const { Card } = KIT; const q = useApi<{ items: Ask[] }>('/admin/invite-points/asks'); const { busy, save, say } = useSave(() => q.reload());
  const tick = (x: Ask, done: boolean) => { const [uid, at] = x.key.split(':'); void save(done ? `${x.handle ?? 'Deleted account'} got ${x.label.toLowerCase()}.` : `Not given yet: ${x.label.toLowerCase()} for ${x.handle ?? 'Deleted account'}.`, () => api(`/admin/invite-points/asks/${encodeURIComponent(uid)}/${at}`, { method: 'POST', body: { done } })); };
  return <Card title="Invite points: what people asked for"><p className="muted">Points are never cash. Give an ad credit with a code below, or a Party extra on the person's page, then tick it here.</p><SwitchHere k="invitePoints" />{q.error ? <Off r={q} /> : !q.data ? <Load q={q} /> : <>
    {q.data.items.length ? <table className="tbl"><thead><tr><th>Who</th><th>What</th><th>Points</th><th>Asked</th><th></th></tr></thead><tbody>{q.data.items.map(x => <tr key={x.key}><td>{x.handle ?? 'Deleted account'}</td><td>{x.label}</td><td>{x.cost}</td><td>{day(x.at)}</td>
      <td><button className={'btn sm' + (x.done ? ' ghost' : '')} disabled={busy} onClick={() => tick(x, !x.done)}>{x.done ? 'Given. Undo' : 'Mark as given'}</button></td></tr>)}</tbody></table> : <p className="muted">Nobody has asked yet.</p>}{say}</>}</Card>;
}

type Brand = { id: string; name: string; label: string; state: string; version: number | null; card: { kind?: string; what?: string; about?: string; links?: Record<string, string>; states?: string[]; order?: number; picture?: string | null; pictures?: string[]; from?: number | null; until?: number | null } | null };
function BrandCards() {
  const { Card, Pill } = KIT; const q = useApi<{ on: boolean; kinds: { id: string; name: string }[]; items: Brand[]; note: string }>('/admin/shop-brands'); const [open, setOpen] = useState<string | null>(null); const { busy, save, say } = useSave(() => { q.reload(); setOpen(null); });
  const act = (b: Brand, a: 'approve' | 'stop' | 'check', what: string) => void save(`${what} ${b.name}.`, reason => api(`/admin/shop-brands/${b.id}/${a}`, { method: 'POST', body: { reason, version: b.version } }));
  return <Card title="Brand cards in the Shop"><p className="muted">A card opens the brand’s own page or app. A second person says yes to each card. Brands come from the brand desk.</p><SwitchHere k="shopBrands" />{q.error ? <Off r={q} /> : !q.data ? <Load q={q} /> : <>
    {q.data.items.length ? <table className="tbl"><tbody>{q.data.items.map(b => <tr key={b.id}><td>{b.name}<div className="small muted">{b.card?.what ?? 'No card yet'}</div>{open === b.id ? <BrandForm b={b} kinds={q.data!.kinds} busy={busy} save={(body, what) => void save(what, reason => api(`/admin/shop-brands/${b.id}`, { method: 'PUT', body: { ...body, reason } }))} /> : null}</td>
      <td><Pill tone={b.state === 'live' || b.state === 'on' ? 'mint' : 'gray'}>{b.state === 'none' ? 'no card' : b.state}</Pill></td><td className="row" style={{ gap: 6 }}><button className="btn sm ghost" onClick={() => setOpen(open === b.id ? null : b.id)}>{open === b.id ? 'Close' : b.card ? 'Change' : 'Make a card'}</button>
        {b.card ? <><button className="btn sm" disabled={busy} onClick={() => act(b, 'approve', 'Say yes to the card of')}>Approve</button><button className="btn sm ghost" disabled={busy} onClick={() => act(b, 'check', 'Look at the address of')}>Check the link</button><button className="btn sm danger" disabled={busy} onClick={() => act(b, 'stop', 'Take away the card of')}>Stop</button></> : null}</td></tr>)}</tbody></table> : <p className="muted">No partner brands yet.</p>}
    {say}<p className="small muted">{q.data.note}</p></>}</Card>;
}
function BrandForm({ b, kinds, busy, save }: { b: Brand; kinds: { id: string; name: string }[]; busy: boolean; save: (body: object, what: string) => void }) {
  const c = b.card ?? {}; const [f, setF] = useState({ kind: c.kind || kinds[0]?.id || '', what: c.what ?? '', about: c.about ?? '', web: c.links?.web ?? '', android: c.links?.android ?? '', ios: c.links?.ios ?? '', states: (c.states ?? []).join(', ') });
  const t = (k: Exclude<keyof typeof f, 'kind'>, label: string, max = 500) => <label>{label}<input value={f[k]} maxLength={max} disabled={busy} onChange={e => setF({ ...f, [k]: e.target.value })} /></label>;
  return <div className="grid mt" style={{ gap: 8 }}><label>Kind<select value={f.kind} disabled={busy} onChange={e => setF({ ...f, kind: e.target.value })}>{kinds.map(k => <option key={k.id} value={k.id}>{k.name}</option>)}</select></label>{t('what', 'One line', 80)}{t('about', 'About', 600)}{t('web', 'Web page (https)')}{t('android', 'Android app page address')}{t('ios', 'iPhone app page address')}{t('states', 'Only these states (two letters each, empty = all)', 200)}
    <button className="btn" disabled={busy || f.what.trim().length < 2 || !(f.web || f.android || f.ios)} onClick={() => save({ kind: f.kind, what: f.what.trim(), about: f.about.trim(), web: f.web.trim(), android: f.android.trim(), ios: f.ios.trim(), states: f.states.split(',').map(x => x.trim().toUpperCase()).filter(Boolean), order: c.order ?? 100, picture: c.picture ?? null, pictures: c.pictures ?? [], start: c.from ?? null, until: c.until ?? null }, `Save the card of ${b.name}. A second person must say yes.`)}>Save the card</button></div>;
}

type Code = { code: string; amount: number; max: number; used: number; given: number; budget: number; startAt: number; endAt: number; endedAt: number | null; by: string };
function AdCredit() {
  const { Card, Pill } = KIT; const q = useApi<Code[]>('/admin/money/ad-coupons'); const empty = { code: '', rupees: '', max: '', from: '', to: '', ver: true }; const [f, setF] = useState(empty); const { busy, save, say } = useSave(() => q.reload());
  const amount = Math.round(Number(f.rupees) * 100), max = whole(f.max); const ok = /^[A-Z0-9]{4,20}$/.test(f.code) && amount >= 100 && amount <= 5_000_000 && max >= 1 && f.from && f.to && f.to >= f.from;
  return <Card title="Ad credit codes for businesses"><p className="muted">A code adds credit that pays for ads only. It never turns into money. A second person approves every new code.</p><SwitchHere k="adCoupons" />{q.error ? <Off r={q} /> : !q.data ? <Load q={q} /> : <>
    {q.data.length ? <table className="tbl"><thead><tr><th>Code</th><th>Each</th><th>Used</th><th>Until</th><th></th></tr></thead><tbody>{q.data.map(c => <tr key={c.code}><td>{c.code}</td><td>{rs(c.amount)}</td><td>{c.used} of {c.max}</td><td>{day(c.endAt)}</td><td>{c.endedAt ? <Pill tone="gray">ended</Pill> : <button className="btn sm danger" disabled={busy} onClick={() => void save(`End the code ${c.code} now.`, reason => api(`/admin/money/ad-coupons/${encodeURIComponent(c.code)}?reason=${encodeURIComponent(reason)}`, { method: 'DELETE' }))}>End now</button>}</td></tr>)}</tbody></table> : <p className="muted">No codes yet.</p>}
    <div className="grid mt" style={{ gap: 8 }}><label>New code (4 to 20 letters and numbers)<input value={f.code} maxLength={20} onChange={e => setF({ ...f, code: e.target.value.toUpperCase().replace(/[^A-Z0-9]/g, '') })} /></label><label>Credit for each business (₹)<input inputMode="decimal" value={f.rupees} onChange={e => setF({ ...f, rupees: e.target.value.replace(/[^\d.]/g, '') })} /></label><label>How many businesses<input inputMode="numeric" value={f.max} onChange={e => setF({ ...f, max: e.target.value.replace(/\D/g, '') })} /></label><label>From<input type="date" value={f.from} onChange={e => setF({ ...f, from: e.target.value })} /></label><label>To<input type="date" value={f.to} onChange={e => setF({ ...f, to: e.target.value })} /></label></div>
    <label className="row" style={{ gap: 8 }}><input type="checkbox" checked={f.ver} onChange={e => setF({ ...f, ver: e.target.checked })} /> Only checked businesses</label>{ok ? <p className="small">At most {rs(amount * max)} in all.</p> : null}
    {say}<button className="btn" disabled={busy || !ok} onClick={() => void save(`Ask for the code ${f.code}: at most ${rs(amount * max)} of ad credit.`, reason => api('/admin/money/ad-coupons', { method: 'POST', body: { code: f.code, amount, max, startAt: ist(f.from), endAt: ist(f.to, true), verifiedOnly: f.ver, reason } }), () => setF(empty))}>Ask for this code</button></>}</Card>;
}

type Pools = { on: boolean; products: { productId: string }[]; houseCampaigns: { id: string; name: string; status: string; productId: string; impressions: number; clicks: number }[] };
const SPOT: Record<string, string> = { video_pre: 'Before a video', video_post: 'After a video', flicks: 'Between short videos', blinks: 'Between stories', feed: 'Home feed' };
function HouseAds() {
  const { Card } = KIT; const q = useApi<Pools>('/admin/adpools'), inv = useApi<Record<string, { pool: string; proposed?: string }>>('/admin/adpools/inventory'); const { busy, save, say } = useSave(() => { q.reload(); inv.reload(); }); const [f, setF] = useState({ productId: '', productName: '', ownerHandle: '' });
  const [c, setC] = useState({ product: '', name: '', from: '', to: '' }); const NAME: Record<string, string> = { external: 'Only paid ads', house: 'Only our own ads', mixed: 'Both' }; const product = c.product || q.data?.products[0]?.productId || '';
  return <Card title="Our own ads (never charged)"><p className="muted">Ads for our own products. They are never charged and never counted as income, and go through the normal review.</p><SwitchHere k="adPools" />{q.error ? <Off r={q} /> : !q.data ? <Load q={q} /> : !q.data.on ? <p className="muted">Switched off. Switch it on to add products and choose places.</p> : <>
    {q.data.houseCampaigns.length ? <table className="tbl"><tbody>{q.data.houseCampaigns.map(x => <tr key={x.id}><td>{x.name}<div className="small muted">{x.productId}</div></td><td>{codeWord(x.status)}</td><td>{x.impressions} shown, {x.clicks} tapped</td></tr>)}</tbody></table> : null}
    <h3>Which ads each place may show</h3>{inv.error ? <Off r={inv} /> : <table className="tbl"><tbody>{Object.entries(inv.data ?? {}).map(([p, v]) => <tr key={p}><td>{SPOT[p] ?? codeWord(p)}</td><td><select aria-label={`Ads in ${SPOT[p] ?? codeWord(p)}`} disabled={busy} value={v.pool} onChange={e => { const pool = e.target.value; void save(`${SPOT[p] ?? codeWord(p)}: ${NAME[pool]}.${pool === 'mixed' ? ' A second person must choose the same.' : ''}`, reason => api(`/admin/adpools/inventory/${p}`, { method: 'PUT', body: { pool, reason: reason.length < 10 ? `${reason} (admin panel)` : reason } })); }}>{Object.entries(NAME).map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select>{v.proposed ? <span className="small"> waits for a second person</span> : null}</td></tr>)}</tbody></table>}
    {product ? <><h3>New ad for our product</h3><div className="grid" style={{ gap: 8 }}><label>Product<select value={product} onChange={e => setC({ ...c, product: e.target.value })}>{q.data.products.map(p => <option key={p.productId}>{p.productId}</option>)}</select></label><label>Name<input value={c.name} maxLength={120} onChange={e => setC({ ...c, name: e.target.value })} /></label><label>From<input type="date" value={c.from} onChange={e => setC({ ...c, from: e.target.value })} /></label><label>To<input type="date" value={c.to} onChange={e => setC({ ...c, to: e.target.value })} /></label></div>
      <button className="btn mt" disabled={busy || !c.name.trim() || !c.from || !c.to || c.to < c.from} onClick={() => void save(`Make the ad “${c.name.trim()}” for ${product}. It goes to review.`, () => api('/admin/adpools/campaigns', { method: 'POST', body: { productId: product, name: c.name.trim(), startAt: ist(c.from), endAt: ist(c.to, true) } }), () => setC({ product: '', name: '', from: '', to: '' }))}>Make the ad</button></> : null}
    <h3>Add one of our products</h3><div className="grid" style={{ gap: 8 }}><label>Short ID (small letters)<input value={f.productId} maxLength={40} onChange={e => setF({ ...f, productId: e.target.value.toLowerCase().replace(/[^a-z0-9_-]/g, '') })} /></label><label>Name<input value={f.productName} maxLength={120} onChange={e => setF({ ...f, productName: e.target.value })} /></label><label>Its official account (@name)<input value={f.ownerHandle} maxLength={40} onChange={e => setF({ ...f, ownerHandle: e.target.value })} /></label></div>
    {say}<button className="btn mt" disabled={busy || f.productId.length < 2 || f.ownerHandle.trim().length < 2} onClick={() => void save(`Add ${f.productName || f.productId}.`, reason => api('/admin/adpools/house-account', { method: 'POST', body: { ...f, reason: reason.length < 10 ? `${reason} (admin panel)` : reason } }), () => setF({ productId: '', productName: '', ownerHandle: '' }))}>Add product</button></>}</Card>;
}

type Stop = { id: string; name: string; endsAt: number; keys: string[]; rule: { state?: Record<string, string>; district?: Record<string, string>; area?: Record<string, string> } };
function PlaceStops() {
  const { Card } = KIT; const q = useApi<{ events: Stop[]; version: string; pending: unknown[] }>('/admin/features/where-events'); const empty = { name: '', keys: '', states: '', hours: '24' }; const [f, setF] = useState(empty); const { busy, save, say } = useSave(() => q.reload());
  const list = (s: string) => s.split(/[\s,]+/).map(x => x.trim()).filter(Boolean); const states = list(f.states.toUpperCase()), keys = list(f.keys);
  return <Card title="Switch features off in a state for a while"><p className="muted">For an emergency, an election or an order. It ends by itself. Safety, reporting and sign-in can never be switched off here. A second person approves it.</p>{q.error ? <Off r={q} /> : !q.data ? <Load q={q} /> : <>
    {q.data.events.length ? <table className="tbl"><tbody>{q.data.events.map(e => <tr key={e.id}><td>{e.name}<div className="small muted">{e.keys[0] === '*' ? 'Every feature' : e.keys.join(', ')}. Places: {[...Object.keys(e.rule.state ?? {}), ...Object.keys(e.rule.district ?? {}), ...Object.keys(e.rule.area ?? {})].join(', ') || 'a circle on the map'}</div></td><td>until {day(e.endsAt)}</td><td><button className="btn sm" disabled={busy} onClick={() => void save(`End “${e.name}” early.`, reason => api(`/admin/features/where-events/${e.id}`, { method: 'DELETE', body: { reason, version: q.data!.version } }))}>End early</button></td></tr>)}</tbody></table> : <p className="muted">Nothing is switched off for a place now.</p>}
    {q.data.pending.length ? <p className="small">{q.data.pending.length} waiting for a second person.</p> : null}
    <div className="grid mt" style={{ gap: 8 }}><label>Why it is off (people of the team read it)<input value={f.name} maxLength={80} onChange={e => setF({ ...f, name: e.target.value })} /></label><label>Switches (names with commas, * for every one)<input value={f.keys} onChange={e => setF({ ...f, keys: e.target.value })} /></label><label>States (two letters each, with commas)<input value={f.states} onChange={e => setF({ ...f, states: e.target.value })} /></label><label>For how many hours<input inputMode="numeric" value={f.hours} onChange={e => setF({ ...f, hours: e.target.value.replace(/\D/g, '') })} /></label></div>
    {say}<button className="btn mt" disabled={busy || f.name.trim().length < 3 || !keys.length || !states.length || whole(f.hours) < 1} onClick={async () => { if (await sure(`Switch off ${keys[0] === '*' ? 'every feature' : keys.join(', ')} in ${states.join(', ')} for ${f.hours} hours?`)) void save('Switch features off in these states.', reason => api('/admin/features/where-events', { method: 'PUT', body: { name: f.name.trim(), keys, endsAt: Date.now() + whole(f.hours) * 3_600_000, place: { state: Object.fromEntries(states.map(s => [s, 'off'])) }, reason, version: q.data!.version } }), () => setF(empty)); }}>Switch off for a while</button></>}</Card>;
}

type Svc = { id: string; name: string; clientId: string; secretSet: boolean; backUrl: string };
function Connections() {
  const { Card } = KIT; const q = useApi<{ services: Svc[]; note: string }>('/admin/rji/connectors');
  return <Card title="What people may connect to RAJI"><p className="muted">{q.data?.note ?? 'People connect their own accounts.'}</p><SwitchHere k="rajiConnectors" />{q.error ? <Off r={q} /> : !q.data ? <Load q={q} /> : q.data.services.map(s => <SvcRow key={`${s.id}${s.clientId}${s.secretSet}`} s={s} done={q.reload} />)}</Card>;
}
function SvcRow({ s, done }: { s: Svc; done: () => void }) {
  const [id, setId] = useState(s.clientId), [secret, setSecret] = useState(''); const { busy, save, say } = useSave(done);
  return <div className="mt"><b>{s.name}</b> <span className="small muted">{s.clientId && s.secretSet ? 'Keys are in' : 'No keys yet'}</span><p className="small">Address to enter on their developer page: <code>{s.backUrl}</code></p>
    <div className="grid" style={{ gap: 8 }}><label>App ID<input value={id} maxLength={200} disabled={busy} onChange={e => setId(e.target.value)} /></label><label>App secret<input type="password" autoComplete="new-password" value={secret} maxLength={400} disabled={busy} placeholder={s.secretSet ? 'Saved. Type only to change it' : ''} onChange={e => setSecret(e.target.value)} /></label></div>
    {say}<button className="btn sm mt" disabled={busy || (id === s.clientId && !secret)} onClick={() => void save(`Save the keys of ${s.name}.`, () => api('/admin/rji/connectors', { method: 'PUT', body: { service: s.id, clientId: id.trim(), ...(secret ? { secret } : {}) } }), () => setSecret(''))}>Save</button></div>;
}

type Own = { minutesPerTask: number; tasksPerDay: number; who: string; note: string };
function OwnComputer() {
  const { Card } = KIT; const q = useApi<Own>('/admin/rji/own-computer'); const [f, setF] = useState<Own | null>(null); const { busy, save, say } = useSave(() => { q.reload(); setF(null); }); const v = f ?? q.data;
  return <Card title="RAJI on its own computer: limits"><p className="muted">{q.data?.note}</p>{q.error ? <Off r={q} /> : !v ? <Load q={q} /> : <><div className="grid" style={{ gap: 8 }}><label>Minutes for one task (1 to 120)<input inputMode="numeric" value={v.minutesPerTask} onChange={e => setF({ ...v, minutesPerTask: whole(e.target.value) })} /></label><label>Tasks for one person in a day (0 to 100)<input inputMode="numeric" value={v.tasksPerDay} onChange={e => setF({ ...v, tasksPerDay: whole(e.target.value) })} /></label>
    <label>Who may use it<select value={v.who} onChange={e => setF({ ...v, who: e.target.value })}><option value="owner">Only the owner</option><option value="staff">Staff</option><option value="named">People named in Feature Center</option><option value="plan">People whose plan has it</option></select></label></div>
    {say}<button className="btn mt" disabled={busy || !f || f.minutesPerTask < 1 || f.minutesPerTask > 120 || f.tasksPerDay > 100} onClick={() => void save('Change the limits.', () => api('/admin/rji/own-computer', { method: 'PUT', body: { minutesPerTask: v.minutesPerTask, tasksPerDay: v.tasksPerDay, who: v.who } }))}>Save</button></>}</Card>;
}

function Meaning() {
  const { Card, Pill } = KIT; const q = useApi<{ bin?: string; model?: string; ready: boolean }>('/admin/search/meaning'); const [f, setF] = useState<{ bin: string; model: string } | null>(null); const { busy, save, say } = useSave(() => { q.reload(); setF(null); }); const v = f ?? { bin: q.data?.bin ?? '', model: q.data?.model ?? '' };
  return <Card title="Search by meaning" extra={q.data ? <Pill tone={q.data.ready ? 'mint' : 'gray'}>{q.data.ready ? 'Ready' : 'Files are not on the server yet'}</Pill> : undefined}><p className="muted">Finds posts with other words but the same meaning. A free program on our own server does it.</p><SwitchHere k="meaningSearch" />{q.error ? <Off r={q} /> : <><div className="grid" style={{ gap: 8 }}><label>Program (path on the server)<input value={v.bin} maxLength={300} onChange={e => setF({ ...v, bin: e.target.value })} /></label><label>Its file (path on the server)<input value={v.model} maxLength={300} onChange={e => setF({ ...v, model: e.target.value })} /></label></div>
    {say}<button className="btn mt" disabled={busy || !f} onClick={() => void save('Change the files of the search.', () => api('/admin/search/meaning', { method: 'PUT', body: v }))}>Save</button></>}</Card>;
}

type Sorter = { sorterBin: string; sorterModel: string; sorterMost: number };
function AnswerSorter() {
  const { Card, Pill } = KIT; const q = useApi<Sorter & { sorterReady: boolean; sorterWaits: string }>('/admin/search/meaning'); const [f, setF] = useState<Sorter | null>(null); const { busy, save, say } = useSave(() => { q.reload(); setF(null); });
  const v = f ?? { sorterBin: q.data?.sorterBin ?? '', sorterModel: q.data?.sorterModel ?? '', sorterMost: q.data?.sorterMost ?? 10 }; const fine = v.sorterMost >= 2 && v.sorterMost <= 30;
  return <Card title="Second look at search answers" extra={q.data ? <Pill tone={q.data.sorterReady ? 'mint' : 'gray'}>{q.data.sorterReady ? 'Ready' : 'Waits for its files'}</Pill> : undefined}><p className="muted">After the search by meaning, a small free program (bge-reranker-v2-m3, Apache 2.0) reads the first posts once more and puts the best first. It needs 1 to 3 GB of memory and can make a search some seconds slower (estimates). When it is busy or fails, the order stays as it was.</p><SwitchHere k="answerSorter" />
    {q.error ? <Off r={q} /> : !q.data ? <Load q={q} /> : <>{q.data.sorterWaits ? <p className="note">{q.data.sorterWaits}</p> : null}<div className="grid" style={{ gap: 8 }}><label>Program (path on the server)<input value={v.sorterBin} maxLength={300} onChange={e => setF({ ...v, sorterBin: e.target.value })} /></label><label>Folder of its files (path on the server)<input value={v.sorterModel} maxLength={300} onChange={e => setF({ ...v, sorterModel: e.target.value })} /></label><label>Posts it reads (2 to 30)<input inputMode="numeric" value={v.sorterMost} onChange={e => setF({ ...v, sorterMost: whole(e.target.value) })} /></label></div>
      {say}<button className="btn mt" disabled={busy || !f || !fine} onClick={() => void save('Change the second look at search answers.', () => api('/admin/search/meaning', { method: 'PUT', body: v }))}>Save</button></>}</Card>;
}

function NightQuestions() {
  const { Card } = KIT; const q = useApi<{ builtIn: string[]; custom: { id: string; text: string }[] }>('/admin/addons/b16/night-questions'); const [t, setT] = useState(''); const { busy, save, say } = useSave(() => q.reload());
  return <Card title="Questions of the night"><p className="muted">One question is shown each night. {q.data ? `${q.data.builtIn.length} come with the app; add your own here.` : ''}</p>{q.error ? <Off r={q} /> : !q.data ? <Load q={q} /> : <>{q.data.custom.length ? <table className="tbl"><tbody>{q.data.custom.map(x => <tr key={x.id}><td>{x.text}</td><td><button className="btn sm danger" disabled={busy} onClick={() => void save('Take this question away.', () => api(`/admin/addons/b16/night-questions/${x.id}`, { method: 'DELETE' }))}>Remove</button></td></tr>)}</tbody></table> : null}
    <label>New question<input value={t} maxLength={160} onChange={e => setT(e.target.value)} /></label>{say}<button className="btn mt" disabled={busy || t.trim().length < 8} onClick={() => void save('Add this question.', () => api('/admin/addons/b16/night-questions', { method: 'POST', body: { text: t.trim() } }), () => setT(''))}>Add</button></>}</Card>;
}

function Steps() {
  const { Card } = KIT; const q = useApi<{ actions: string[]; steps: Record<string, string[]> }>('/admin/approvals/flows'); const [k, setK] = useState(''), [p, setP] = useState(''); const { busy, save, say } = useSave(() => { q.reload(); setP(''); });
  const put = (steps: Record<string, string[]>, what: string) => void save(what, () => api('/admin/approvals/flows', { method: 'PUT', body: { steps } })); const now = q.data?.steps ?? {}; const act = k || q.data?.actions[0] || '';
  return <Card title="Who must say yes, one after the other"><p className="muted">For one kind of change you can ask for more than one yes, each from staff with that right. Only the owner changes this.</p><SwitchHere k="approvalFlows" />{q.error ? <Off r={q} /> : !q.data ? <Load q={q} /> : <>{Object.keys(now).length ? <table className="tbl"><tbody>{Object.entries(now).map(([a, s]) => <tr key={a}><td>{a}</td><td>{s.join(', then ')}</td><td><button className="btn sm danger" disabled={busy} onClick={() => put(Object.fromEntries(Object.entries(now).filter(([x]) => x !== a)), `Take away the steps of ${a}.`)}>Remove</button></td></tr>)}</tbody></table> : <p className="muted">No extra steps. The normal second person applies.</p>}
    <div className="grid mt" style={{ gap: 8 }}><label>Kind of change<select value={act} onChange={e => setK(e.target.value)}>{q.data.actions.map(a => <option key={a} value={a}>{codeWord(a)}</option>)}</select></label><label>Rights, in order (for example finance.write, config.write)<input value={p} onChange={e => setP(e.target.value)} /></label></div>{say}<button className="btn mt" disabled={busy || !p.trim()} onClick={() => put({ ...now, [act]: p.split(',').map(x => x.trim()).filter(Boolean) }, `Set the steps of ${act}.`)}>Save</button></>}</Card>;
}

function SiteReports() {
  const { Card } = KIT; const q = useApi<{ reports: { post: string; reason: string; at: number }[] }>('/admin/site-reports');
  return <Card title="Reports from the public website"><p className="muted">Sent by people who are not signed in. No name and no address is kept.</p>{q.error ? <Off r={q} /> : !q.data ? <Load q={q} /> : q.data.reports.length ? <table className="tbl"><tbody>{q.data.reports.map((r, i) => <tr key={i}><td>{r.reason}<div className="small muted">Post {r.post}</div></td><td>{day(r.at)}</td><td><a className="btn sm ghost" href="#/moderation">Open Moderation</a></td></tr>)}</tbody></table> : <p className="muted">No reports.</p>}</Card>;
}

function People() {
  const { Card } = KIT; const c = useApi<{ activeBefore: number; churned: number; churnRate: number | null; winBackGroup: number; note: string }>('/admin/pulse/churn'), m = useApi<{ months: { month: string; revenuePaise: number; activePeople: number; arpuPaise: number | null }[]; note: string }>('/admin/pulse/arpu');
  return <Card title="People who stopped, and income for each person">{c.error ? <Off r={c} /> : c.data ? <p>{c.data.churned} of {c.data.activeBefore} people who were here 30 to 60 days ago did not come back in the last 30 days{c.data.churnRate == null ? '' : ` (${(c.data.churnRate * 100).toFixed(1)}%)`}.</p> : <Load q={c} />}
    {m.error ? <Off r={m} /> : m.data ? <><table className="tbl"><thead><tr><th>Month</th><th>Paid in</th><th>People</th><th>For each person</th></tr></thead><tbody>{m.data.months.map(x => <tr key={x.month}><td>{x.month}</td><td>{rs(x.revenuePaise)}</td><td>{x.activePeople}</td><td>{x.arpuPaise == null ? 'No people' : rs(x.arpuPaise)}</td></tr>)}</tbody></table><p className="small muted">{m.data.note}</p></> : <Load q={m} />}</Card>;
}

function TaxMonth() {
  const { Card } = KIT; const [month, setMonth] = useState(''); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const odd = useApi<{ items: { orderId: string; from?: string; to?: string; at: number }[] }>('/admin/money/order-history/unexpected');
  const get = async () => { setBusy(true); setMsg(''); try { const d = await api<{ note: string }>(`/admin/gst/gstr1?month=${month}`); const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(d, null, 2)], { type: 'application/json' })); a.download = `gstr1-${month}.json`; a.click(); URL.revokeObjectURL(a.href); setMsg(d.note); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="Tax draft and orders that moved in a strange way"><p className="muted">A draft of one month’s sales for your accountant (GSTR-1). Nothing is filed from here.</p><div className="row" style={{ gap: 8 }}><label>Month<input type="month" value={month} onChange={e => setMonth(e.target.value)} /></label><button className="btn" disabled={busy || !month} onClick={() => void get()}>Download</button></div>{msg ? <p role="status" className="small">{msg}</p> : null}
    {odd.error ? <Off r={odd} /> : odd.data ? odd.data.items.length ? <table className="tbl mt"><tbody>{odd.data.items.map((x, i) => <tr key={i}><td>{x.orderId}</td><td>{x.from} to {x.to}</td><td>{day(x.at)}</td></tr>)}</tbody></table> : <p className="muted">Every order moved in the normal order of steps.</p> : <Load q={odd} />}</Card>;
}
