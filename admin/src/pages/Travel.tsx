/* Places and travel (R154). One click per switch: everyone, Glow, Hush. The same switches as the feature registry and the config layers
   (state, city, plan, language, share of people), so nothing is kept twice. GET /admin/travel · PUT /admin/travel/switch, /account ·
   POST /admin/travel/places, /starter · DELETE /admin/travel/places */
import { Many, Pick as PickRow, PickAll } from './BulkBar';
import { PersonBox } from './PersonBox';
import { City3dCard } from './City3d';
import { useState } from 'react';
import { sure as areYouSure } from '../Ask';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { TravelRoute } from './TravelRoute';
import { TravelGo } from './TravelGo';
import { TravelLines } from './TravelLines';
import { TravelLocal } from './TravelLocal';
import { ListingsDesk, PAPER, RentalRules, RequestsDesk } from './TravelBookings';
import { numbersProblem, MOST, type Num } from '../stateNumbers';
import { codeWord } from '../plainWords';
import { WorkLine, useUrgentFirst } from './WorkMeta';

type Row = { key: string; title: string; on: boolean; glow: boolean; hush: boolean; built?: boolean };
type View = { switches: Row[]; areas: { area: string; places: number; at: number }[]; starter: string; audience?: Record<string, string>; offline?: Off; offlineLimits?: Record<keyof Off, [number, number]> };
type Off = { radiusKm: number; maxZoom: number; maxTiles: number };
const OFF_NAMES: Record<keyof Off, string> = { radiusKm: 'Distance from the city centre (km)', maxZoom: 'Deepest map level (higher = more street detail)', maxTiles: 'Most map pictures for one city' };

export function TravelPage() {
  const { Card, Pill, Toggle, Gate } = KIT;
  const r = useApi<View>('/admin/travel');
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState(''); const [who, setWho] = useState(''); const [sure, setSure] = useState(''); const [off, setOff] = useState<Partial<Off>>({});
  const run = async (f: () => Promise<unknown>, ok: string) => {
    if (busy) return;
    setBusy(true); setMsg('');
    try { await f(); setMsg(ok); } catch (e) { setMsg(e instanceof Error ? e.message : 'That did not work'); }
    r.reload(); setBusy(false);
  };
  const flip = (s: Row, side: 'glow' | 'hush' | undefined, on: boolean) =>
    run(() => api('/admin/travel/switch', { method: 'PUT', body: { key: s.key, ...(side ? { side } : {}), on } }), `${s.title}${side ? ` in ${side === 'glow' ? 'Glow' : 'Hush'}` : ''} is ${on ? 'on' : 'off'}`);
  const reach = (s: Row, v: string) => run(() => api('/admin/travel/audience', { method: 'PUT', body: { key: s.key, who: v } }), `${s.title}: ${v === 'paid' ? 'paid plan only' : 'everyone'}`);
  const file = async (f?: File) => { if (f) await run(async () => api('/admin/travel/places', { method: 'POST', body: JSON.parse(await f.text()) }), 'Places loaded'); };

  return <Gate rs={[r]}>{() => {
    const all = r.data!.switches[0]?.on;
    return <>
      {msg && <p className="note" role="status">{msg}</p>}
      <Card title="Switches" extra={<Pill tone={all ? 'mint' : 'gray'}>{all ? 'on' : 'off'}</Pill>}>
        <p className="note">Off here means off for everybody. When something is on, each person can still switch it off for themselves, in Glow and in Hush apart. “Everything” must be on for the others to work, except 360°, which works alone.</p>
        <table><thead><tr><th>What</th><th>Everyone</th><th>In Glow</th><th>In Hush</th><th>Who</th></tr></thead><tbody>
          {r.data!.switches.map(s => <tr key={s.key}><td><b>{s.title}</b>{s.built === false ? <> <Pill tone="gray">not built yet</Pill></> : null}</td>
            <td><Toggle label={`${s.title} for everyone`} on={s.on} onClick={() => flip(s, undefined, !s.on)} /></td>
            <td><Toggle label={`${s.title} in Glow`} on={s.glow} onClick={() => flip(s, 'glow', !s.glow)} /></td>
            <td><Toggle label={`${s.title} in Hush`} on={s.hush} onClick={() => flip(s, 'hush', !s.hush)} /></td>
            <td>{r.data!.audience?.[s.key] ? <select aria-label={`Who can use ${s.title}`} value={r.data!.audience[s.key]} disabled={busy}
              onChange={e => reach(s, e.target.value)}><option value="everyone">Everyone</option><option value="paid">Paid plan only</option></select> : null}</td></tr>)}
        </tbody></table>
        <p className="note">The map parts (City view, metro, buses, airports, send a place, saved city maps) are off until you switch them on. The map background is the one set in <a className="link" href="#/location">Map and location</a>. The plain “Open in another map” link costs nothing. A part marked “not built yet” has its switch ready, but no screen uses it yet: switching it on changes nothing in the app.</p>
        <p className="note">For one state, city, plan or language, or a share of people: <a className="link" href="#/switches">All switches</a>. Partner keys: <a className="link" href="#/plugs">Plugs</a>. The circle around a place in ads: <a className="link" href="#/adsdesk">Ads Desk</a>.</p>
      </Card>
      {r.data!.offline ? <Card title="Saved city maps (offline)">
        <p className="note">How much of a city one phone may keep when “Save a city map on the phone” is on. The pictures come from your map background, so switch it on only if that provider's terms allow saving. A map server of your own has no such limit and no fee per picture.</p>
        <div className="grid g3">{(Object.keys(OFF_NAMES) as (keyof Off)[]).map(k => { const lim = r.data!.offlineLimits?.[k]; return <label key={k} style={{ display: 'flex', flexDirection: 'column', gap: 4, marginBottom: 10 }}><span>{OFF_NAMES[k]}{lim ? ` (${lim[0]} to ${lim[1]})` : ''}</span>
          <input type="number" min={lim?.[0]} max={lim?.[1]} value={off[k] ?? r.data!.offline![k]} disabled={busy} onChange={e => setOff({ ...off, [k]: Number(e.target.value) })} /></label>; })}</div>
        <button className="btn" disabled={busy || !Object.keys(off).length} onClick={() => run(async () => { await api('/admin/travel/offline', { method: 'PUT', body: { ...r.data!.offline!, ...off } }); setOff({}); }, 'Saved city map limits kept')}>Save limits</button>
      </Card> : null}
      <City3dCard />
      <TravelRoute />
      <TravelGo />
      <TravelLines />
      <TravelLocal />
      <StateNumbers run={run} busy={busy} />
      <Desk run={run} busy={busy} />
      <ShopDesk run={run} busy={busy} />
      <RentalRules />
      <ListingsDesk run={run} busy={busy} />
      <RequestsDesk />
      <Picks run={run} busy={busy} areas={r.data!.areas.map(a => a.area)} />
      <div className="grid g2">
        <Card title="One account">
          <p className="note">Close Places and travel for one account, or open it again. It cannot open what is off for everybody.</p>
          <PersonBox className="mono" aria-label="Account ID" placeholder="Name, @name or ID" value={who} onChange={e => setWho(e.target.value)} />
          <div className="row mt">
            {[true, false].map(closed => <button key={String(closed)} className={'btn sm ' + (closed ? 'danger' : 'ghost')} disabled={busy || who.length < 2}
              onClick={() => run(() => api('/admin/travel/account', { method: 'PUT', body: { userId: who, closed } }), closed ? 'Closed for this account' : 'Open again for this account')}>{closed ? 'Close' : 'Open again'}</button>)}
          </div>
        </Card>
        <Card title="Places">
          <p className="note">Public places for VibeMap, from map files. A new file for an area replaces the old one. One file holds up to 5,000 places (1 MB).</p>
          <table><tbody>
            {r.data!.areas.map(a => <tr key={a.area}><td><b>{a.area}</b></td><td>{a.places.toLocaleString('en-IN')} places</td>
              <td className="muted">{new Date(a.at).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' })}</td>
              <td className="r"><button className="btn sm danger" disabled={busy} onClick={() => { if (sure !== a.area) { setSure(a.area); return; } setSure(''); void run(() => api(`/admin/travel/places?area=${encodeURIComponent(a.area)}`, { method: 'DELETE' }), `${a.area} removed`); }}>{sure === a.area ? `Yes, remove all places of ${a.area}` : 'Remove'}</button></td></tr>)}
            {!r.data!.areas.length && <tr><td className="empty">No places yet. Posts show no place details until you load some.</td></tr>}
          </tbody></table>
          <div className="row mt">
            <button className="btn sm prism" disabled={busy} onClick={() => run(() => api('/admin/travel/starter', { method: 'POST' }), `${r.data!.starter} loaded`)}>Load {r.data!.starter}</button>
            <label className="btn sm ghost">Load a file<input type="file" accept=".json" hidden onChange={e => { void file(e.target.files?.[0]); e.target.value = ''; }} /></label>
          </div>
          <details><summary className="small">About the map data</summary><p className="note">The makers of the map data are named on loopvib.com/licences (the free licence asks for it)</p></details>
        </Card>
      </div>
      <Notes areas={r.data!.areas.map(a => a.area)} />
    </>;
  }}</Gate>;
}

/* Alerts (with their official source and an end) and links to official sites, shown in the area guide. GET/POST /admin/travel/notes · DELETE /admin/travel/notes?id= */
type Note = { id: string; sort: 'alert' | 'link'; part: string; area: string; title: string; text: string; url: string; until: number | null };
const PART: [string, string][] = [['', 'Everywhere in the guide'], ['travelStays', 'Hotels and stays'], ['travelFood', 'Food'], ['travelSights', 'Sights'], ['travelWays', 'Getting there'], ['travelHelp', 'Hospital, fuel and more']];
const EMPTY = { sort: 'alert' as 'alert' | 'link', title: '', text: '', area: '', part: '', url: '', hours: 24 };
function Notes({ areas }: { areas: string[] }) {
  const { Card, Gate } = KIT;
  const r = useApi<{ items: Note[] }>('/admin/travel/notes');
  const [f, setF] = useState(EMPTY); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const run = async (go: () => Promise<unknown>, ok: string) => { if (busy) return; setBusy(true); setMsg(''); try { await go(); setMsg(ok); r.reload(); } catch (e) { setMsg(e instanceof Error ? e.message : 'That did not work'); } setBusy(false); };
  const { hours, part, ...rest } = f; const alert = f.sort === 'alert';
  return <Card title="Alerts and official links">
    {msg && <p className="note" role="status">{msg}</p>}
    <p className="note">An alert needs its official source and goes away by itself. A link leads to the official site, where people book and pay.</p>
    <div className="row">
      <select aria-label="Alert or link" value={f.sort} onChange={e => setF({ ...f, sort: e.target.value as 'alert' | 'link' })}><option value="alert">Alert</option><option value="link">Official link</option></select>
      <select aria-label="Where" value={f.area} onChange={e => setF({ ...f, area: e.target.value })}><option value="">All of India</option>{areas.map(a => <option key={a} value={a}>{codeWord(a)}</option>)}</select>
      {alert ? <label>Hours <input type="number" min={1} max={336} value={hours} onChange={e => setF({ ...f, hours: Number(e.target.value) })} /></label>
        : <select aria-label="Section" value={part} onChange={e => setF({ ...f, part: e.target.value })}>{PART.map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select>}
    </div>
    <input className="mt" aria-label="Title" placeholder="Title" maxLength={100} value={f.title} onChange={e => setF({ ...f, title: e.target.value })} />
    <input className="mt" aria-label="Official page" placeholder="https://official page" maxLength={300} value={f.url} onChange={e => setF({ ...f, url: e.target.value.trim() })} />
    <textarea className="mt" aria-label="Text" placeholder="Text (optional)" maxLength={500} value={f.text} onChange={e => setF({ ...f, text: e.target.value })} />
    <div className="row mt"><button className="btn sm prism" disabled={busy || f.title.trim().length < 3 || !f.url.startsWith('https://')}
      onClick={() => run(async () => { await api('/admin/travel/notes', { method: 'POST', body: { ...rest, ...(alert ? { hours } : { part }) } }); setF(EMPTY); }, 'Added')}>Add</button></div>
    <Gate rs={[r]}>{() => <Many ids={r.data!.items.map(n => n.id)} name={id => r.data!.items.find(n => n.id === id)?.title ?? id} done={r.reload} acts={[{ key: 'del', name: 'Remove', danger: true, plain: true, each: id => api(`/admin/travel/notes?id=${encodeURIComponent(id)}`, { method: 'DELETE' }) }]}>{pk => <table><tbody>{r.data!.items.map(n => <tr key={n.id}><PickRow p={pk} id={n.id} name={n.title} /><td><b>{n.title}</b><div className="muted">{n.sort === 'alert' ? `Alert until ${new Date(n.until!).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata' })}` : 'Link'}, {n.area || 'all of India'}</div></td>
      <td className="r"><button className="btn sm danger" disabled={busy} onClick={async () => { if (await areYouSure('Remove this from the area guide?')) run(() => api(`/admin/travel/notes?id=${encodeURIComponent(n.id)}`, { method: 'DELETE' }), 'Removed'); }}>Remove</button></td></tr>)}</tbody></table>}</Many>}</Gate>
  </Card>;
}


/* Places people sent (switch "Add a place, report a mistake"). The sender is not shown: staff judge the place. Accept puts a new place on the map;
   for a mistake it only marks the note as dealt with, and the place's file is corrected by hand. GET /admin/travel/suggestions · PUT /admin/travel/suggestions/{id} */
type Sent = { id: string; what: 'add' | 'fix'; name: string; kind: string; note: string; lat: number; lng: number; at: number };
function Desk({ run, busy }: { run: (f: () => Promise<unknown>, done: string) => Promise<void> | void; busy: boolean }) {
  const d = useApi<{ items: Sent[]; waiting: number }>('/admin/travel/suggestions');
  const decide = async (n: Sent, ok: boolean) => { await run(() => api(`/admin/travel/suggestions/${n.id}`, { method: 'PUT', body: { ok } }), ok ? `${n.name}: accepted` : `${n.name}: refused`); d.reload(); };
  const { Card, Pill } = KIT; const first = useUrgentFirst('places');
  if (!d.data) return d.error ? <Off r={d} /> : <p className="muted" role="status">Loading…</p>;
  return <Card title="Places people sent" extra={<Pill tone={d.data.waiting ? 'mint' : 'gray'}>{d.data.waiting} waiting</Pill>}>
    <p className="note">Nothing here shows on the map until you accept it. Accepting a new place adds it to the map. Accepting a mistake only marks it as dealt with: correct the place in its city file.</p>
    {d.data.items.length ? <table><thead><tr><th>What</th><th>Place</th><th>Note</th><th>Where</th><th></th></tr></thead><tbody>
      {first(d.data.items, n => n.id).map(n => <tr key={n.id}><td>{n.what === 'add' ? 'New place' : 'Mistake'}</td><td><b>{n.name}</b>{n.kind ? ` (${n.kind.replace(/_/g, ' ')})` : ''}<WorkLine q="places" id={n.id} at={n.at} label={n.name} /></td><td>{n.note}</td>
        <td><a className="link" href={`https://www.openstreetmap.org/?mlat=${n.lat}&mlon=${n.lng}#map=17/${n.lat}/${n.lng}`} target="_blank" rel="noreferrer">See on a map</a></td>
        <td><button className="btn sm" disabled={busy} onClick={() => decide(n, true)}>Accept</button> <button className="btn sm ghost" disabled={busy} onClick={() => decide(n, false)}>Refuse</button></td></tr>)}
    </tbody></table> : <p className="note">No notes are waiting.</p>}
  </Card>;
}


/* Vehicles rental shops add (switch "Business: vehicles for rent", in LoopVib Business). Check the licence number with the transport office's record
   before accepting. GET /admin/shop-vehicles?state= · PUT /admin/shop-vehicles/{id} {ok, reason} */
type Veh = { id: string; name: string; wheels: number; fuel: string; seats: number; dayPaise: number; depositPaise: number; licence: string; area: string; lat: number; lng: number; picture: string | null; state: string; reason: string; shop: string; shopChecked: boolean; at: number; papers?: Record<string, { number: string; until: string }>; terms?: string };
function ShopDesk({ run, busy }: { run: (f: () => Promise<unknown>, done: string) => Promise<void> | void; busy: boolean }) {
  const { Card, Pill } = KIT; const first = useUrgentFirst('vehicles'); const [state, setState] = useState<'new' | 'ok' | 'refused'>('new'); const d = useApi<{ items: Veh[]; waiting: number }>(`/admin/shop-vehicles?state=${state}`); const [why, setWhy] = useState<Record<string, string>>({});
  const decide = async (v: Veh, ok: boolean) => { await run(() => api(`/admin/shop-vehicles/${v.id}`, { method: 'PUT', body: { ok, reason: why[v.id]?.trim() ?? '', seen: v.at } }), `${v.name}: ${ok ? 'accepted' : 'refused'}`); d.reload(); };
  if (!d.data) return d.error ? <Card title="Vehicles from rental shops"><Off r={d} /></Card> : null;
  return <Card title="Vehicles from rental shops" extra={<Pill tone={d.data.waiting ? 'mint' : 'gray'}>{d.data.waiting} waiting</Pill>}>
    <p className="note">People see a vehicle only after you accept it. First check the shop's rental licence number in the transport office's record. Refusing needs a reason: the shop reads it.</p>
    <div className="row">{([['new', 'Waiting'], ['ok', 'Accepted'], ['refused', 'Refused']] as const).map(([k, t]) => <button key={k} className={'btn sm ' + (state === k ? '' : 'ghost')} aria-pressed={state === k} onClick={() => setState(k)}>{t}</button>)}</div>
    {d.data.items.length ? <div style={{ overflowX: 'auto' }}><table><thead><tr><th>Vehicle</th><th>Shop</th><th>Licence</th><th>Rent</th><th>Where</th><th></th></tr></thead><tbody>
      {first(d.data.items, v => v.state === 'new' && v.id).map(v => <tr key={v.id}><td><b>{v.name}</b><div className="muted">{v.wheels} wheels, {v.fuel}, {v.seats} seats</div>{v.state === 'new' ? <WorkLine q="vehicles" id={v.id} at={v.at} label={v.name} /> : null}</td><td>{v.shop}{v.shopChecked ? null : <div className="muted">Business not checked yet</div>}</td><td className="mono">{v.licence}{Object.entries(v.papers ?? {}).map(([k, p]) => <div key={k} className="muted">{PAPER[k] ?? k}: {p.number}, until {p.until}</div>)}{v.terms ? <details><summary>Conditions</summary>{v.terms}</details> : null}</td>
        <td>₹{(v.dayPaise / 100).toLocaleString('en-IN')} a day{v.depositPaise ? <div className="muted">deposit ₹{(v.depositPaise / 100).toLocaleString('en-IN')}</div> : null}</td>
        <td><a className="link" href={`https://www.openstreetmap.org/?mlat=${v.lat}&mlon=${v.lng}#map=17/${v.lat}/${v.lng}`} target="_blank" rel="noreferrer">{v.area}</a></td>
        <td>{v.state !== 'ok' ? <button className="btn sm" disabled={busy || !v.shopChecked} onClick={() => decide(v, true)}>Accept</button> : null}
          {v.state !== 'refused' ? <><input aria-label={`Why ${v.name} is refused`} placeholder="Reason to refuse" maxLength={200} value={why[v.id] ?? ''} onChange={e => setWhy({ ...why, [v.id]: e.target.value })} /> <button className="btn sm ghost" disabled={busy || (why[v.id] ?? '').trim().length < 5} onClick={() => decide(v, false)}>Refuse</button></> : <div className="muted">{v.reason}</div>}</td></tr>)}
    </tbody></table></div> : <p className="note">Nothing here.</p>}
  </Card>;
}


/* Picked by our team (switch of that name): up to 30 imported places shown as a card when a person's map is near them. Not advertisements.
   GET/POST /admin/travel/picks · DELETE /admin/travel/picks?id= */
type Pick = { id: string; name: string; area: string; line: string; gone: boolean };
function Picks({ run, busy, areas }: { run: (f: () => Promise<unknown>, done: string) => Promise<void> | void; busy: boolean; areas: string[] }) {
  const { Card, Pill } = KIT;
  const d = useApi<{ picks: Pick[]; max: number }>('/admin/travel/picks'); const [f, setF] = useState({ name: '', area: '', line: '' });
  const add = async () => { await run(() => api('/admin/travel/picks', { method: 'POST', body: { ...f, area: f.area || areas[0] } }), `${f.name}: pinned`); setF({ name: '', area: f.area, line: '' }); d.reload(); };
  if (!d.data) return d.error ? <Off r={d} /> : <p className="muted" role="status">Loading…</p>;
  return <Card title="Picked by our team" extra={<Pill tone="gray">{d.data.picks.length} of {d.data.max}</Pill>}>
    <p className="note">Pin a place from a city file by its exact name. People see it as a card when their map is near it, marked as picked by your team. Nobody pays to be here; advertisements are made in Ads Manager.</p>
    <div className="row">
      <select aria-label="City" value={f.area || areas[0] || ''} onChange={e => setF({ ...f, area: e.target.value })}>{areas.map(a => <option key={a} value={a}>{codeWord(a)}</option>)}</select>
      <input aria-label="Exact name of the place" placeholder="Exact name of the place" value={f.name} maxLength={120} onChange={e => setF({ ...f, name: e.target.value })} />
      <input aria-label="One line about it" placeholder="One line about it (optional)" value={f.line} maxLength={120} onChange={e => setF({ ...f, line: e.target.value })} />
      <button className="btn sm" disabled={busy || f.name.trim().length < 2 || !areas.length} onClick={add}>Pin</button>
    </div>
    {d.data.picks.length ? <Many ids={d.data.picks.map(p => p.id)} name={id => { const p = d.data!.picks.find(x => x.id === id); return p ? `${p.name}, ${p.area}` : id; }} done={d.reload} acts={[{ key: 'del', name: 'Remove', danger: true, plain: true, note: 'To bring one back, pin it again.', each: id => api(`/admin/travel/picks?id=${encodeURIComponent(id)}`, { method: 'DELETE' }) }]}>{pk => <table><thead><tr><PickAll p={pk} /><th>Place</th><th>City</th><th>Line</th><th></th></tr></thead><tbody>
      {d.data!.picks.map(p => <tr key={p.id}><PickRow p={pk} id={p.id} name={p.name} /><td><b>{p.gone ? 'No longer in the file' : p.name}</b></td><td>{p.area}</td><td>{p.line}</td>
        <td><button className="btn sm ghost" disabled={busy} onClick={async () => { await run(() => api(`/admin/travel/picks?id=${encodeURIComponent(p.id)}`, { method: 'DELETE' }), 'Removed'); d.reload(); }}>Remove</button></td></tr>)}
    </tbody></table>}</Many> : null}
  </Card>;
}

/** Emergency numbers a state has besides the seven national ones. A wrong number here can cost someone time when it matters, so saving asks to check it first. */
function StateNumbers({ run, busy }: { run: (f: () => Promise<unknown>, done: string) => Promise<void> | void; busy: boolean }) {
  const { Card, Pill } = KIT;
  const d = useApi<{ numbers: Num[]; states: Record<string, Num[]> }>('/admin/travel/emergency'); const g = useApi<{ code: string; name: string }[]>('/geo/states');
  const [st, setSt] = useState(''); const [rows, setRows] = useState<Num[]>([]);
  if (!d.data) return d.error ? <Off r={d} /> : <p className="muted" role="status">Loading…</p>;
  const saved = d.data.states, name = (c: string) => g.data?.find(x => x.code === c)?.name ?? c;
  const pick = (c: string) => { setSt(c); setRows((saved[c] ?? []).map(x => ({ ...x }))); };
  const change = (i: number, x: Partial<Num>) => setRows(rows.map((r, j) => j === i ? { ...r, ...x } : r));
  const bad = numbersProblem(rows), same = JSON.stringify(rows) === JSON.stringify(saved[st] ?? []);
  const save = async () => {
    const list = rows.map(r => ({ n: r.n.trim(), name: r.name.trim() }));
    const words = list.length ? `People in ${name(st)} will see: ${list.map(r => `${r.name} ${r.n}`).join(', ')}. Have you checked each number with the state's official site?` : `Remove all numbers of ${name(st)}? The national ones stay.`;
    if (!await areYouSure(words)) return;
    await run(async () => { await api('/admin/travel/emergency', { method: 'PUT', body: { state: st, numbers: list } }); setRows(list); d.reload(); }, `${name(st)}: ${list.length ? 'numbers saved' : 'numbers removed'}`);
  };
  return <Card title="Emergency numbers by state" extra={<Pill tone="gray">{Object.keys(saved).length} with their own</Pill>}>
    <p className="note">Everyone sees the national numbers: {d.data.numbers.map(x => `${x.name} ${x.n}`).join(', ')}. They are fixed. Add a state's own numbers here; people see them under the national ones when “Emergency help” is on.</p>
    <div className="row"><label className="small">State <select aria-label="State for emergency numbers" value={st} onChange={e => pick(e.target.value)}><option value="">Choose a state</option>
      {(g.data ?? []).map(x => <option key={x.code} value={x.code}>{x.name}{saved[x.code]?.length ? ` (${saved[x.code].length})` : ''}</option>)}</select></label></div>
    {st ? <>
      {rows.map((r, i) => <div className="row" key={i}>
        <input aria-label={`Number ${i + 1}`} placeholder="Number" inputMode="numeric" maxLength={11} style={{ width: 130 }} value={r.n} onChange={e => change(i, { n: e.target.value })} />
        <input aria-label={`Number ${i + 1}: who answers`} placeholder="Who answers" maxLength={40} value={r.name} onChange={e => change(i, { name: e.target.value })} />
        <button className="btn sm ghost" aria-label={`Remove number ${i + 1}`} onClick={() => setRows(rows.filter((_, j) => j !== i))}>Remove</button></div>)}
      {bad ? <p className="small" role="alert">{bad}</p> : null}
      <div className="row"><button className="btn sm ghost" disabled={rows.length >= MOST} onClick={() => setRows([...rows, { n: '', name: '' }])}>Add a number</button>
        <button className="btn sm" disabled={busy || !!bad || same} onClick={save}>Save {name(st)}</button></div>
    </> : null}
  </Card>;
}
