/* #142 Promotion Centre (marketing perm; every change audited server-side).
   Settings: master switch, emergency stop (no approval) / resume (second person when maker-checker is on), format switches,
   non-skippable caps (owner: ≤ 6 s, ≤ 2 per person per day) — /admin/promotions/settings, /kill, /unkill.
   Brands: own / partner / external (linked to an Adworks advertiser), archive / restore — /admin/brands.
   Promotions: 12-state workflow; the person who last changed one can't review it; reach shows accounts vs devices —
   /admin/promotions, /{id}/{action}, /{id}/versions, /{id}/reach, /{id}/rollback.
   Announcement rules: gated announcements with acknowledgement counts per version — /admin/announcements/rules. */
import { ask, sure } from '../Ask';
import { Fragment, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi, uploadFile } from '../api';
import { BrandTools } from './BrandTools';
import { BrandCross } from './BrandCross';
import { PromoEdit } from './PromoEdit';
import { MAKE_TABS, MakeSend, type MakeTab } from './MakeSend';
import { may, type Make } from '../makeSend';
import { PromoSeen, PromoSummary } from './PromoRules';
import { NAMES } from '../promoRules';
import { reachLine } from '../reachLine';
import { AckPeople } from './AckPeople';
import type { PromoFull } from '../promoEdit';
import { codeWord } from '../plainWords';

type Settings = { enabled: boolean; killedAt: number | null; nonSkippable: boolean; maxNonSkipSec: number; nonSkipDailyCap: number; eventCap?: number;
  formats: Record<string, boolean>; promoFormats: string[]; adFormats: string[];
  ownDirect?: boolean; notInterested?: boolean; appCheck?: boolean; tapResults?: boolean; looks?: Record<string, boolean>; places?: Record<string, boolean>; products?: Record<string, boolean>; newLooks?: string[]; newPlaces?: string[]; allPlaces?: string[]; productList?: { id: string; name: string }[] };
type Brand = { id: string; name: string; slug: string; ownership: string; advertiserId: string | null; website: string; verified: boolean; status: string; admins: string[] };
type Promo = PromoFull & { linkProblem?: string; id: string; brandId: string; channel: string; klass: string; title: string; text: string; format: string; status: string; version: number;
  label: string; editedBy: string; reviewer: string | null; reason: string; mine?: boolean; modules: string[]; surfaces: string[]; updatedAt: number };
type Version = { version: number; action: string; by: string; note: string; at: number };
type Reach = { people?: { offered: number; drawn: number; seen: number }; byType: Record<string, { events: number; accounts: number; devices: number }> };
type Rule = { id: string; title: string; body: string; createdBy: string; broadcast: boolean;
  rules: { version: number; active: boolean; priority: string; requireAck: boolean; once: boolean }; acks: Record<string, { accounts: number; devices: number }> };

const REMINDER = 'If you break our rules or the law, we can remove your content, or suspend or close your account. You may also face penalties under Indian law. We must report some offences, such as child abuse, to the authorities.';
const ACTIONS: Record<string, string[]> = {
  draft: ['submit', 'archive'], changes_requested: ['submit', 'archive'], in_review: ['approve', 'request_changes', 'reject', 'stop'],
  approved: ['publish', 'hold', 'stop'], scheduled: ['pause', 'hold', 'stop'], live: ['pause', 'hold', 'stop'], paused: ['resume', 'hold', 'stop'],
  on_hold: ['release', 'stop'], completed: ['archive'], rejected: ['archive'], stopped: ['archive'], archived: [] };
const PROMO_ACT: Record<string, (id: string, body: unknown) => Promise<unknown>> = {
  submit: (id, body) => api(`/admin/promotions/${id}/submit`, { method: 'POST', body }),
  archive: (id, body) => api(`/admin/promotions/${id}/archive`, { method: 'POST', body }),
  approve: (id, body) => api(`/admin/promotions/${id}/approve`, { method: 'POST', body }),
  request_changes: (id, body) => api(`/admin/promotions/${id}/request_changes`, { method: 'POST', body }),
  reject: (id, body) => api(`/admin/promotions/${id}/reject`, { method: 'POST', body }),
  stop: (id, body) => api(`/admin/promotions/${id}/stop`, { method: 'POST', body }),
  publish: (id, body) => api(`/admin/promotions/${id}/publish`, { method: 'POST', body }),
  hold: (id, body) => api(`/admin/promotions/${id}/hold`, { method: 'POST', body }),
  pause: (id, body) => api(`/admin/promotions/${id}/pause`, { method: 'POST', body }),
  resume: (id, body) => api(`/admin/promotions/${id}/resume`, { method: 'POST', body }),
  release: (id, body) => api(`/admin/promotions/${id}/release`, { method: 'POST', body }),
};   // one literal api() per action (r236 api-map reads each)
const NEEDS_REASON = ['request_changes', 'reject', 'hold', 'stop'];
const REVIEW = ['approve', 'request_changes', 'reject'];
const TONE: Record<string, string> = { live: 'mint', approved: 'mint', scheduled: 'blue', in_review: 'amber', changes_requested: 'amber', paused: 'gray', on_hold: 'amber',
  draft: 'gray', completed: 'gray', rejected: 'red', stopped: 'red', archived: 'gray' };
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata',  day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
type Tab = MakeTab | 'settings' | 'brands' | 'promotions' | 'rules';

export function PromotionCentre() {
  const { Card } = KIT;
  const make = useApi<Make>('/admin/make'); const m = make.data?.on ? make.data : null; const [picked, setTab] = useState<Tab | null>(null);      // makeSend off, or not on this server: the centre as it was
  const steps = m ? MAKE_TABS.filter(([, , role]) => !role || may(m, role)) : []; const tab: Tab = picked ?? steps[0]?.[0] ?? 'promotions'; const mine = steps.find(([k]) => k === tab); const [msg, setMsg] = useState<string | null>(null);
  const go = async (fn: () => Promise<unknown>, ok: string, after?: () => void) => { try { const r = await fn() as { approvalRequired?: boolean } | null;
    setMsg(r?.approvalRequired ? 'Sent for approval — a second person must approve it' : ok); after?.(); } catch (e) { setMsg((e as Error).message); } };
  return (
    <div className="grid">
      <Card title="Promotion Centre" extra={<div className="row wrap">
        {([...steps.map(([k, l]) => [k, l]), ['promotions', 'Promotions'], ['brands', 'Brands'], ['rules', 'Announcement rules'], ['settings', 'Settings']] as [Tab, string][]).map(([k, l]) =>
          <button key={k} className={'btn sm ' + (tab === k ? 'prism' : 'ghost')} aria-pressed={tab === k} onClick={() => { setTab(k); setMsg(null); }}>{l}</button>)}
      </div>}>
        <p className="note">{m ? 'Everything LoopVib itself shows or sends. Never in private chats or private groups. Paid business ads stay in Ads Desk.' : 'Our own promotions and in-app messages. Never shown in Hush (in-app messages there are non-commercial only). Paid business ads stay in Ads Desk.'}</p>
        {msg && <div className="note" role="status">{msg}</div>}
      </Card>
      {m && mine && <MakeSend tab={mine[0]} m={m} reload={make.reload} go={go} />}
      {tab === 'settings' && <SettingsTab go={go} />}
      {tab === 'brands' && <BrandsTab go={go} />}
      {tab === 'promotions' && <><PromoSummary /><PromotionsTab go={go} /></>}
      {tab === 'rules' && <RulesTab />}
    </div>
  );
}
type Go = (fn: () => Promise<unknown>, ok: string, after?: () => void) => Promise<void>;

function SettingsTab({ go }: { go: Go }) {
  const { Card, Gate, Toggle, Pill } = KIT;
  const s = useApi<Settings>('/admin/promotions/settings');
  const put = (b: Partial<Settings>) => go(() => api('/admin/promotions/settings', { method: 'PUT', body: b }), 'Saved successfully.', s.reload);
  return <Gate rs={[s]}>{() => { const d = s.data!; return <>
    <Card title="Emergency stop" extra={d.killedAt ? <Pill tone="red">Stopped {when(d.killedAt)}</Pill> : <Pill tone="mint">Running</Pill>}>
      <p className="note">Stops every promotion, in-app message, business ad, “From LoopVib” promo and Spark Boost at once. Security announcements are never affected.</p>
      {d.killedAt
        ? <button className="btn" onClick={() => go(() => api('/admin/promotions/unkill', { method: 'POST' }), 'Resumed', s.reload)}>Resume promotions</button>
        : <button className="btn danger" onClick={async () => { const reason = await ask('Stop all promotions and ads now? You can write why, or leave it empty.'); if (reason !== null && reason !== undefined) await go(() => api('/admin/promotions/kill', { method: 'POST', body: { reason } }), 'Stopped', s.reload); }}>Stop promotions and ads now</button>}
    </Card>
    <Card title="Switches">
      <div className="row"><Toggle on={d.enabled} label="Promotions on" onClick={() => put({ enabled: !d.enabled })} /><span>Promotions on (master switch)</span></div>
      <div className="row"><Toggle on={d.nonSkippable} label="Non-skippable allowed" onClick={() => put({ nonSkippable: !d.nonSkippable })} />
        <span>Allow non-skippable (switching on needs a second person when maker-checker is on)</span></div>
      <div className="row"><label>Max non-skippable seconds <input type="number" min={1} max={6} defaultValue={d.maxNonSkipSec} onBlur={e => +e.target.value !== d.maxNonSkipSec && put({ maxNonSkipSec: +e.target.value })} /></label>
        <label>Per person per day <input type="number" min={1} max={2} defaultValue={d.nonSkipDailyCap} onBlur={e => +e.target.value !== d.nonSkipDailyCap && put({ nonSkipDailyCap: +e.target.value })} /></label>
        <label>Events counted per person, promotion and day <input type="number" min={1} max={20} defaultValue={d.eventCap ?? 20} onBlur={e => +e.target.value !== (d.eventCap ?? 20) && put({ eventCap: +e.target.value })} /></label></div>
    </Card>
    <Card title="Formats">
      {[['Promotion Centre', d.promoFormats], ['Business ads', d.adFormats]].map(([l, fs]) => <div key={l as string}><b className="small">{l as string}</b>
        <div className="row wrap">{(fs as string[]).map(f => <span key={f} className="row"><Toggle on={d.formats[f] !== false} label={f} onClick={() => put({ formats: { [f]: d.formats[f] === false } })} />{f.replace(/_/g, ' ')}</span>)}</div></div>)}
    </Card>
    {d.newLooks ? <Card title="Our own products">
      <p className="note">New looks, new places and products start off. A promotion shows only while its look, its place and its product are all on. Never in chats, calls or payments. Sign-in takes our own promotions only, below the form.</p>
      <div className="row"><Toggle on={!!d.ownDirect} label="Publish our own at once" onClick={() => put({ ownDirect: !d.ownDirect })} /><span>Publish our own promotions at once, without a second reviewer</span></div>
      <div className="row"><Toggle on={!!d.tapResults} label="Count what happens after a tap" onClick={() => put({ tapResults: !d.tapResults })} /><span>Count what happens after a tap: stayed five seconds, opened a business account, joined on the website</span></div>
      <div className="row"><Toggle on={!!d.appCheck} label="Check for our own apps on the phone" onClick={() => put({ appCheck: !d.appCheck })} /><span>Check if our own apps are on the phone. Only for people who allow personal ads, and only in the new app</span></div>
      <div className="row"><Toggle on={!!d.notInterested} label="Not interested ends it" onClick={() => put({ notInterested: !d.notInterested })} /><span>“Not interested” ends a promotion for that person for good</span></div>
      {([['Looks', 'looks', d.newLooks.map(k => ({ id: k, name: NAMES[k] ?? k }))], ['Places', 'places', (d.allPlaces ?? []).map(k => ({ id: k, name: NAMES[k] ?? k }))], ['Products', 'products', d.productList ?? []]] as const).map(([l, k, xs]) => <div key={k}><b className="small">{l}</b>
        <div className="row wrap">{xs.map(x => { const on = d[k]?.[x.id] ?? (k === 'places' && !d.newPlaces?.includes(x.id)); return <span key={x.id} className="row"><Toggle on={on} label={x.name} onClick={() => put({ [k]: { [x.id]: !on } })} />{x.name}</span>; })}</div></div>)}
    </Card> : null}</>; }}</Gate>;
}

const EMPTY_BRAND = { name: '', ownership: 'own', advertiserId: '', website: '', verified: false };
function BrandsTab({ go }: { go: Go }) {
  const { Card, Gate, Pill } = KIT;
  const [status, setStatus] = useState<'active' | 'archived'>('active'); const [f, setF] = useState(EMPTY_BRAND); const [open, setOpen] = useState('');
  const b = useApi<Brand[]>(`/admin/brands?status=${status}`);
  const body = { ...f, advertiserId: f.ownership === 'external' ? f.advertiserId || null : null };
  return <>
    <Card title="New brand">
      <div className="row wrap">
        <input aria-label="Name" placeholder="Name" value={f.name} onChange={e => setF({ ...f, name: e.target.value })} />
        <select aria-label="Ownership" value={f.ownership} onChange={e => setF({ ...f, ownership: e.target.value })}><option value="own">Own (From LoopVib)</option><option value="partner">Partner</option><option value="external">External (advertiser)</option></select>
        {f.ownership === 'external' && <input aria-label="Adworks advertiser id" placeholder="Adworks advertiser id" value={f.advertiserId} onChange={e => setF({ ...f, advertiserId: e.target.value })} />}
        <input aria-label="https://website" placeholder="https://website" value={f.website} onChange={e => setF({ ...f, website: e.target.value })} />
        <label className="row"><input type="checkbox" checked={f.verified} onChange={e => setF({ ...f, verified: e.target.checked })} />Verified</label>
        <button className="btn prism" disabled={f.name.trim().length < 2} onClick={() => go(() => api('/admin/brands', { method: 'POST', body }), 'Brand created', () => { setF(EMPTY_BRAND); b.reload(); })}>Create</button>
      </div>
    </Card>
    <Card title="Brands" extra={<select aria-label="Status" value={status} onChange={e => setStatus(e.target.value as 'active' | 'archived')}><option value="active">Active</option><option value="archived">Archived</option></select>}>
      <Gate rs={[b]}>{() => b.data!.length === 0 ? <p className="muted">No brands yet.</p> :
        <table className="tbl"><thead><tr><th>Name</th><th>Ownership</th><th>Admins</th><th /></tr></thead><tbody>
          {b.data!.map(x => <tr key={x.id}><td>{x.name} {x.verified && <Pill tone="blue">verified</Pill>}<div className="muted small">{x.slug}</div></td>
            <td>{x.ownership}{x.advertiserId && <div className="muted small">{x.advertiserId}</div>}</td><td>{x.admins.length || 'any marketing staff'}</td>
            <td><button className="btn sm ghost" onClick={() => go(() => api(`/admin/brands/${x.id}/${x.status === 'active' ? 'archive' : 'restore'}`, { method: 'POST' }), 'Done', b.reload)}>
              {x.status === 'active' ? 'Archive' : 'Restore'}</button> <button className="btn sm ghost" onClick={() => setOpen(open === x.id ? '' : x.id)}>Staff and drops</button></td></tr>)}
        </tbody></table>}</Gate>
    </Card>
    {b.data?.filter(x => x.id === open).map(x => <BrandTools key={x.id + x.admins.join()} id={x.id} name={x.name} admins={x.admins} active={x.status === 'active'} reload={b.reload} />)}
    <BrandCross /></>;
}

const EMPTY_PROMO = { brandId: '', channel: 'card', klass: 'official', title: '', text: '', format: 'card', modules: ['glow'], surfaces: ['home'], media: null as PromoFull['media'] };
function PromotionsTab({ go }: { go: Go }) {
  const { Card, Gate, Pill } = KIT;
  const [status, setStatus] = useState(''); const [f, setF] = useState(EMPTY_PROMO); const [open, setOpen] = useState<string | null>(null);
  const p = useApi<Promo[]>(`/admin/promotions${status ? `?status=${status}` : ''}`); const brands = useApi<Brand[]>('/admin/brands?status=active');
  const act = async (x: Promo, a: string) => {
    const reason = NEEDS_REASON.includes(a) ? await ask(`Reason to ${a.replace('_', ' ')} “${x.title}”`) : '';
    if (reason === null) return;
    const call = PROMO_ACT[a]; if (!call) return;
    go(() => call(x.id, { reason: reason || '' }), `${a.replace('_', ' ')}: done`, p.reload);
  };
  const own = brands.data?.find(b => b.id === f.brandId)?.ownership === 'own';
  return <>
    <Card title="New promotion (saved as a draft)">
      <div className="row wrap">
        <select aria-label="Brand" value={f.brandId} onChange={e => setF({ ...f, brandId: e.target.value, klass: brands.data?.find(b => b.id === e.target.value)?.ownership === 'own' ? 'official' : 'external' })}>
          <option value="">Brand…</option>{brands.data?.map(b => <option key={b.id} value={b.id}>{b.name}</option>)}</select>
        <select aria-label="Kind" value={f.klass} onChange={e => setF({ ...f, klass: e.target.value })}>
          {(own ? ['essential', 'official', 'internal'] : ['external', 'commercial']).map(k => <option key={k} value={k}>{codeWord(k)}</option>)}</select>
        <select aria-label="Channel" value={f.channel} onChange={e => setF({ ...f, channel: e.target.value, format: e.target.value === 'card' ? 'card' : 'toast_top' })}><option value="card">Card</option><option value="inapp">In-app message</option></select>
        <select aria-label="Format" value={f.format} onChange={e => setF({ ...f, format: e.target.value })}>
          {(f.channel === 'card' ? ['image', 'video', 'banner', 'card', 'text', 'fullscreen'] : ['toast_top', 'toast_bottom', 'banner', 'card', 'popup', 'fullscreen']).map(x => <option key={x} value={x}>{codeWord(x)}</option>)}</select>
        <input aria-label="Title" placeholder="Title" value={f.title} onChange={e => setF({ ...f, title: e.target.value })} />
        <input aria-label="Text" placeholder="Text" value={f.text} onChange={e => setF({ ...f, text: e.target.value })} />
        {f.channel === 'card' && f.format !== 'text' ? <label className="small">Picture or video <input key={f.media ? 'has' : 'none'} type="file" accept="image/*,video/*" onChange={e => { const x = e.target.files?.[0]; if (x) void go(async () => { const u = await uploadFile(x); setF(v => ({ ...v, media: { url: u.url, kind: x.type.startsWith('video/') ? 'video' : 'image' } })); }, 'Uploaded'); }} />{f.media ? ` ${f.media.kind} added` : ''}</label> : null}
        <button className="btn prism" disabled={!f.brandId || !f.title.trim() || (f.channel === 'card' && ['image', 'video', 'fullscreen'].includes(f.format) && !f.media)} onClick={() => go(() => api('/admin/promotions', { method: 'POST', body: { ...f, media: f.channel === 'card' && f.format !== 'text' ? f.media : null, surfaces: f.channel === 'card' && f.format === 'fullscreen' ? ['launch'] : f.surfaces } }), 'Draft saved', () => { setF(EMPTY_PROMO); p.reload(); })}>Save draft</button>
      </div>
      <p className="note">Save the draft, then open it in the list to add a button and dates.</p>
    </Card>
    <Card title="Promotions" extra={<select aria-label="Status" value={status} onChange={e => setStatus(e.target.value)}><option value="">All</option>{Object.keys(ACTIONS).map(s => <option key={s} value={s}>{s.replace('_', ' ')}</option>)}</select>}>
      <Gate rs={[p]}>{() => p.data!.length === 0 ? <p className="muted">No promotions.</p> :
        <table className="tbl"><thead><tr><th>Title</th><th>Label</th><th>Status</th><th>Last change</th><th>Actions</th></tr></thead><tbody>
          {p.data!.map(x => <Fragment key={x.id}><tr>
            <td><a href="#" onClick={e => { e.preventDefault(); setOpen(open === x.id ? null : x.id); }}>{x.title}</a><div className="muted small">{x.channel} · {x.format} · v{x.version}</div></td>
            <td>{x.label}</td><td><Pill tone={TONE[x.status] ?? 'gray'}>{x.status.replace('_', ' ')}</Pill>{x.reason && <div className="muted small">{x.reason}</div>}{x.linkProblem ? <div><Pill tone="red">Link does not open</Pill><div className="muted small">{x.linkProblem}. The banner can’t be tapped.</div></div> : null}</td>
            <td>{x.editedBy}<div className="muted small">{when(x.updatedAt)}</div></td>
            <td className="row wrap">{x.label === 'From LoopVib' && ['draft', 'changes_requested', 'approved', 'paused'].includes(x.status) ? <button className="btn sm ghost" title="Needs “Publish our own at once” in Settings" onClick={async () => await sure(`Publish “${x.title}” now?`) && go(() => api(`/admin/promotions/${x.id}/publish-own`, { method: 'POST' }), 'Published', p.reload)}>publish now</button> : null}{(ACTIONS[x.status] ?? []).map(a => <button key={a} className={'btn sm ' + (a === 'stop' ? 'danger' : 'ghost')}
              disabled={REVIEW.includes(a) && x.mine} title={REVIEW.includes(a) && x.mine ? 'You last changed it — someone else must review' : ''} onClick={() => act(x, a)}>{a.replace('_', ' ')}</button>)}</td>
          </tr>{open === x.id && <tr key={x.id + ':d'}><td colSpan={5}>{['archived', 'on_hold'].includes(x.status) ? null : <PromoEdit key={x.version} p={x} go={go} reload={p.reload} />}<Detail id={x.id} version={x.version} go={go} reload={p.reload} /><PromoSeen id={x.id} /></td></tr>}</Fragment>)}
        </tbody></table>}</Gate>
    </Card></>;
}

function Detail({ id, version, go, reload }: { id: string; version: number; go: Go; reload: () => void }) {
  const { Gate } = KIT;
  const v = useApi<Version[]>(`/admin/promotions/${id}/versions`); const r = useApi<Reach>(`/admin/promotions/${id}/reach`);
  return <Gate rs={[v, r]}>{() => <div className="row wrap" style={{ alignItems: 'flex-start', gap: 24 }}>
    <div><b className="small">Reach (accounts / devices)</b>
      {Object.keys(r.data!.byType).length === 0 ? <p className="muted small">Not served yet.</p> :
        <>{r.data!.people ? <p>{reachLine(r.data!.people)}</p> : null}<ul>{Object.entries(r.data!.byType).map(([t, n]) => <li key={t}>{t}: {n.events} events · {n.accounts} accounts · {n.devices} devices</li>)}</ul></>}</div>
    <div><b className="small">History</b><ul>{v.data!.map((x, i) => <li key={i}>v{x.version} {x.action} by {x.by} · {when(x.at)}{x.note && ` — ${x.note}`}
      {x.version < version && x.action !== 'rollback' && <button className="btn sm ghost" onClick={() => go(() => api(`/admin/promotions/${id}/rollback`, { method: 'POST', body: { version: x.version } }), `Rolled back to v${x.version} (back in review)`, reload)}>Roll back</button>}</li>)}</ul></div>
  </div>}</Gate>;
}

function RulesTab() {
  const { Card, Gate, Pill } = KIT;
  const r = useApi<Rule[]>('/admin/announcements/rules');
  const [text, setText] = useState(REMINDER); const [said, setSaid] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [sure, setSure] = useState<'on' | 'text' | null>(null);
  const live = r.data?.find(x => x.rules.active && String(x.rules.once) === 'quarter');
  useEffect(() => { if (live) setText(live.body); }, [live?.id, live?.body]);
  const act = async (f: () => Promise<unknown>, done: string) => { setBusy(true); setSaid(null); setSure(null);
    try { await f(); r.reload(); setSaid(done); } catch (e) { setSaid((e as Error).message); } finally { setBusy(false); } };
  const turnOn = () => act(() => api('/admin/announcements/gated', { method: 'POST', body: { title: 'Our rules', body: text.trim(), priority: 'security', requireAck: true, once: 'quarter', triggers: ['launch'] } }), 'On. Everyone sees it now, and again every 3 months.');
  // The server replaces every rule with what is sent, so the ones it has go back with the change
  const change = (x: Rule, more: object, done: string) => act(() => api(`/admin/announcements/${x.id}/rules`, { method: 'PUT', body: { ...x.rules, ...more } }), done);
  return <><Card title="Rules reminder every 3 months">
    <p className="note">Indian law asks us to remind people of the rules every 3 months. Have a lawyer check the text before you turn it on. Needs security.write.</p>
    <textarea aria-label="Reminder text" rows={4} maxLength={5000} value={text} onChange={e => setText(e.target.value)} />
    {sure ? <div className="row mt"><span className="small">Everyone will see this and must accept it to carry on. Continue?</span>
      <button className="btn sm danger" disabled={busy || !text.trim()} onClick={() => sure === 'on' ? turnOn() : live && change(live, { body: text.trim() }, 'Saved. Everyone sees the new text now.')}>Yes, show it to everyone</button>
      <button className="btn sm ghost" disabled={busy} onClick={() => setSure(null)}>Cancel</button></div>
    : live ? <div className="row mt"><span className="small">The reminder is on.</span>
      <button className="btn sm" disabled={busy || !text.trim() || text.trim() === live.body} onClick={() => setSure('text')}>Save new text</button>
      <button className="btn sm danger" disabled={busy} onClick={() => change(live, { active: false }, 'Off. Nobody sees the reminder now.')}>Turn off</button></div>
    : <button className="btn sm" disabled={busy || !r.data || !text.trim()} onClick={() => setSure('on')}>Turn the reminder on</button>}
    {said ? <p className="small" role="status">{said}</p> : null}
  </Card><Card title="Announcement rules"><p className="note">Gated announcements (who sees them, acknowledgement). Security-priority announcements need security.write and ignore the promotions switch.</p>
    <Gate rs={[r]}>{() => r.data!.length === 0 ? <p className="muted">No gated announcements.</p> :
      <table className="tbl"><thead><tr><th>Title</th><th>Priority</th><th>Rules</th><th>Acknowledged (accounts / devices)</th></tr></thead><tbody>
        {r.data!.map(x => <tr key={x.id}><td>{x.title}<div className="muted small">by {x.createdBy}</div></td>
          <td><Pill tone={x.rules.priority === 'security' ? 'red' : 'gray'}>{x.rules.priority}</Pill></td>
          <td>{x.rules.active ? 'active' : 'off'} · v{x.rules.version}{x.rules.requireAck && ' · ack required'}{String(x.rules.once) === 'quarter' ? ' · every 3 months' : String(x.rules.once) === 'always' ? ' · every time' : x.rules.once ? ' · once' : ''}</td>
          <td>{Object.entries(x.acks).map(([a, n]) => `${a}: ${n.accounts}/${n.devices}`).join(' · ') || '—'}{Object.keys(x.acks).length ? <div><AckPeople aid={x.id} title={x.title} acks={x.acks} /></div> : null}</td></tr>)}
      </tbody></table>}</Gate></Card></>;
}
