/* Ads Desk (#73 admin side): verify advertisers, review campaigns and creatives, and see ad revenue at a glance.
   Credit lines go through maker-checker (a 202 shows "Sent for approval" via api()). Sandbox money on staging. */
import { AdsPlusCard, MarketingCard, SeasonTipsCard, WebAdsCard, NextAdsCard } from './NextAdsCards';
import { useState } from 'react';
import { WhichAd } from './StaffTools';
import { KIT, useMay } from '../App';
import { api, useApi, API_URL } from '../api';
import { Off } from '../TurnOn';
import { AdRefund } from './AdRefund';
import { CreditLine } from './CreditLine';
import { sure } from '../Ask';
import { AdWords, type AdWordsV } from './FreeAds';
import { FestivalDates } from './FestivalDates';
import { ShopAds } from './ShopAds';      // owner 14 Dec: small-shop ads, ten switches (OFF), limits and time-slot prices
import { PlacesAds } from './PlacesAds';
import { AdViewDesk } from './AdViewDesk';
import { AdsMoney } from './AdsMoney';
import { AdBundles } from './OldWishes';
import { AdsControls } from './AdsControls';   // owner decision 28 Nov: every ad place on/off, Glow and Hush
import { ReachStop } from './ReachStop';
import { Calm } from '../calmView';
import { codeWord } from '../plainWords';
import { WorkLine, useUrgentFirst } from './WorkMeta';
import { Fresh } from '../Fresh';

type Adv = { id: string; businessName: string; legalName: string; email: string; category: string; website: string; taxId: string; status: string; reviewNote: string; wallet: number; creditLimit?: number; creditTermsDays?: number; at: number };
type Cmp = { id: string; name: string; advertiser: string; objective: string; status: string; budget?: number; spent?: number; impressions: number; clicks: number; ctr: number | null; placements: string[]; targeting: Record<string, unknown>; creative: Record<string, string>; startAt: number; endAt: number; at?: number; sentAt?: number | null; reviewNote: string; label?: string;
  seen?: string | null; post?: { text: string; media: string[] } | null; /** what a person should look at in its areas */ look?: string[]; assignee?: string | null; firstApproval?: string | null };
type Cr = { id: string; /** the mark of what this row shows: sent back with the answer, so a yes never covers something else */ version?: string; /** playableAd (OFF): the small game on its picture */ game?: 'cold' | 'wipe'; /** what our checks saw */ safety?: { flags?: { level: string; detail: string }[] } | null; campaign: string; advertiser: string; format: string; title: string; body: string; cta: string; url: string; media: { mediaId: string; url: string; /** a link that opens a file nobody approved yet */ view?: string; kind: string; headline?: string | null }[]; status?: string; targeting: Record<string, unknown>; words?: AdWordsV | null; at?: number; sentAt?: number | null };
const inr = (p?: number | null) => `₹${((p ?? 0) / 100).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`;
const day = (t?: number) => (t ? new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata',  day: 'numeric', month: 'short' }) : '—');
const sandbox = /staging|localhost|127\.0\.0\.1/.test(API_URL);

const OPEN = ['pending', 'approved', 'active', 'paused'], ENDED = ['draft', 'rejected', 'cancelled', 'completed'];   // as backend/app/ad_review.py

/** A story of several pages: each page is looked at and ticked before the whole ad can get a yes. */
const manyPages = (x: Cr) => x.format === 'blink' && x.media.length > 1;
const allSeen = (x: Cr, ok: string[]) => !manyPages(x) || x.media.every(m => ok.includes(m.mediaId));
/** Every file of an ad, in its order: pictures, and videos and sounds that play. */
function AdFiles({ x, ok, set }: { x: Cr; ok: string[]; set: (l: string[]) => void }) {
  const many = manyPages(x), full = (u: string) => (u.startsWith('/') ? API_URL + u : u);
  return <div className="row wrap" style={{ gap: 8, alignItems: 'flex-start' }}>{x.media.map((m, i) => <div key={m.mediaId + i}>
    {m.kind === 'image' ? <Calm label="ad picture"><a href={full(m.view ?? m.url)} target="_blank" rel="noreferrer"><img src={full(m.view ?? m.url)} alt={`File ${i + 1}`} style={{ width: many ? 108 : 64, height: many ? 180 : 64, objectFit: 'cover', borderRadius: 8 }} /></a></Calm>
      : m.kind === 'video' ? <video src={full(m.view ?? m.url)} controls preload="none" style={{ width: many ? 108 : 160, height: many ? 180 : 90, borderRadius: 8, background: '#000' }} /> : <audio src={full(m.view ?? m.url)} controls preload="none" style={{ width: 200 }} />}
    {m.headline ? <div className="small">{m.headline}</div> : null}
    {many ? <label className="small"><input type="checkbox" checked={ok.includes(m.mediaId)} onChange={e => set(e.target.checked ? [...ok, m.mediaId] : ok.filter(k => k !== m.mediaId))} /> Page {i + 1} is fine</label> : null}</div>)}</div>;
}

/** What the checks of an ad say to the person who reviews it. */
const Looks = ({ l }: { l?: string[] }) => l?.length ? <div className="small"><b>Look at this:</b> {l.join('; ')}</div> : null;

export function AdsDesk() {
  const { Card, Pill, Kpi } = KIT; const first = useUrgentFirst('ads'), firstFile = useUrgentFirst('adpictures'); const see = useMay()('adreview.read');      // finance staff come here for advertisers and prices: the review itself isn't asked for
  const [tab, setTab] = useState<'campaigns' | 'creatives' | 'advertisers'>(see ? 'campaigns' : 'advertisers');
  const [cst, setCst] = useState('pending'); const [ast, setAst] = useState('pending');
  const cmps = useApi<Cmp[]>(see ? `/admin/ad-review/queue?view=${cst}` : null);
  const all = useApi<Cmp[]>(see ? '/admin/ad-campaigns' : null);
  const [seen, setSeen] = useState<Record<string, string[]>>({});      // the pages of a story staff said yes to
  const crs = useApi<{ creatives: Cr[] }>(tab === 'creatives' ? '/admin/ad-review/creatives' : null);
  const advs = useApi<Adv[]>(tab === 'advertisers' ? `/admin/advertisers${ast !== 'all' ? `?status=${ast}` : ''}` : null);
  const [note, setNote] = useState<Record<string, string>>({}); const [busy, setBusy] = useState<string | null>(null); const [msg, setMsg] = useState<string | null>(null);
  const run = async (id: string, fn: () => Promise<unknown>, done: string, reload: () => void) => { setBusy(id); setMsg(null); try { await fn(); setMsg(done); reload(); all.reload(); } catch (e) { setMsg((e as Error).message); if ((e as { status?: number }).status === 409) reload(); /* it changed meanwhile: show what it is now */ } finally { setBusy(null); } };
  const meta = useApi<{ reasonCodes: Record<string, string>; secondApprovalAbove: number | null; moreDays?: boolean }>(see ? '/admin/ad-review/meta' : null); const [more, setMore] = useState<Record<string, string>>({});      // days staff add to an ad (adsMoreDays, OFF)
  const [code, setCode] = useState<Record<string, string>>({}); const [edit, setEdit] = useState<{ id: string; name: string; title: string; body: string } | null>(null); const [lim, setLim] = useState<string | null>(null);
  const why = (id: string) => ({ code: code[id] ?? 'other', reason: (note[id] ?? '').trim() }); const needWhy = (id: string) => why(id).reason.length < 5;
  const act = (c: Cmp, what: string, done: string, body: object = {}, method = 'POST') => run(c.id, () => api(`/admin/campaigns/${c.id}/${what}`, { method, body }).then(() => setEdit(null)), done, cmps.reload);
  const limit = lim ?? (meta.data?.secondApprovalAbove ? String(meta.data.secondApprovalAbove / 100) : ''); const limitBad = limit.trim() !== '' && !(Number(limit) >= 1);
  const totals = (all.data ?? []).reduce((a, c) => ({ spend: a.spend + (c.spent ?? 0), imp: a.imp + (c.impressions ?? 0), clicks: a.clicks + (c.clicks ?? 0), live: a.live + (c.status === 'active' ? 1 : 0), pending: a.pending + (c.status === 'pending' ? 1 : 0) }), { spend: 0, imp: 0, clicks: 0, live: 0, pending: 0 });
  const noteBox = (id: string) => <input aria-label="Note" placeholder="Note (needed to reject, pause or stop)" value={note[id] ?? ''} onChange={e => setNote(n => ({ ...n, [id]: e.target.value }))} style={{ minWidth: 160 }} />;
  const needNote = (id: string) => (note[id] ?? '').trim().length < 3;
  const perms = useApi<{ perms: string[] }>('/admin/me/permissions').data?.perms ?? [], fin = perms.includes('finance.read');      // advertisers are for finance staff
  const money = all.data?.[0]?.spent !== undefined;      // the server leaves money out for staff who only review ads
  return (
    <div className="grid">
      {perms.some(p => ['finance.read', 'marketing.write', 'ops.write'].includes(p)) ? <ReachStop /> : null}{perms.some(p => p === 'marketing' || p === 'marketing.write') ? <AdBundles /> : null}{fin ? <AdsControls /> : null}{fin ? <PlacesAds /> : null}{fin ? <AdsMoney write={perms.includes('finance.write')} /> : null}{perms.some(p => p.startsWith('moderation')) ? <AdViewDesk /> : null}{perms.some(p => p.startsWith('config')) ? <p className="muted small">The Business API has its own page: <a className="link" href="#/bizapi">Business API</a>.</p> : null}{fin ? <ShopAds /> : null}{perms.some(p => p.startsWith('marketing')) ? <FestivalDates /> : null}{perms.some(p => p.startsWith('marketing')) ? <><WebAdsCard can={perms.includes('marketing.write')} /><NextAdsCard can={perms.includes('marketing.write')} /><MarketingCard can={perms.includes('marketing.write')} /><SeasonTipsCard can={perms.includes('marketing.write')} /><AdsPlusCard can={perms.includes('marketing.write')} money={perms.some(p => p.startsWith('finance'))} /></> : null}
      {money ? <Card title="Ads revenue" extra={<div className="row"><Fresh r={all} />{sandbox ? <Pill tone="amber">SANDBOX · test money</Pill> : null}</div>}>
        <div className="kpis">
          <Kpi label={`Ad spend (${all.data!.length < 500 ? 'all' : 'newest 500'} campaigns)`} value={inr(totals.spend)} />
          <Kpi label="Impressions" value={totals.imp.toLocaleString('en-IN')} />
          <Kpi label="Clicks" value={totals.clicks.toLocaleString('en-IN')} sub={totals.imp ? `CTR ${((100 * totals.clicks) / totals.imp).toFixed(2)}%` : undefined} />
          <Kpi label="eCPM" value={totals.imp ? inr((totals.spend * 1000) / totals.imp) : '—'} />
          <Kpi label="Live / waiting" value={`${totals.live} / ${totals.pending}`} />
        </div>
        <p className="muted small">Spend is recognised as revenue when delivered (not at top-up). Monthly invoices: Finance → Refunds / invoices run.</p>
      </Card> : null}
      <Card title="Review" extra={<div className="row">{(['campaigns', 'creatives', 'advertisers'] as const).filter(t => t === 'advertisers' ? fin : see).map(t => <button key={t} className={'btn sm ' + (tab === t ? 'prism' : 'ghost')} aria-pressed={tab === t} onClick={() => setTab(t)}>{codeWord(t)}</button>)}</div>}>
        {msg ? <p className="small">{msg}</p> : null}
        {tab === 'campaigns' ? (<>
          <div className="row mt">{['pending', 'active', 'approved', 'paused', 'changes', 'rejected', 'held', 'mine', 'archived', 'all'].map(s => <button key={s} className={'btn sm ' + (cst === s ? 'prism' : 'ghost')} aria-pressed={cst === s} onClick={() => setCst(s)}>{codeWord(s)}</button>)}</div>
          <div className="row mt" style={{ gap: 6, alignItems: 'center' }}><label className="small">Two people approve campaigns from ₹ <input aria-label="Two approvals from, in rupees" inputMode="decimal" placeholder="never" value={limit} disabled={!meta.data} onChange={e => setLim(e.target.value)} style={{ width: 110 }} /></label>
            <button className="btn sm ghost" disabled={lim === null || limitBad || busy === 'limit'} onClick={() => run('limit', () => api('/admin/ad-review/settings', { method: 'PUT', body: { secondApprovalAbove: limit.trim() ? Math.round(Number(limit) * 100) : null } }).then(() => setLim(null)), 'Saved. A higher limit, or none, waits for a second person.', meta.reload)}>Save</button>
            <span className="small muted">Empty: one person is enough.</span></div>
          {cmps.error ? <Off r={cmps} /> : !cmps.data?.length ? <p className="muted">Nothing here.</p> : (
            <table className="mt"><thead><tr><th>Campaign</th><th>Creative</th><th>Audience · placements</th><th>Budget</th><th>Delivery</th><th /></tr></thead>
              <tbody>{first(cmps.data, c => c.status === 'pending' && c.id).map(c => (
                <tr key={c.id}>
                  <td><b>{c.name}</b><div className="small muted">{c.advertiser} · {c.objective} · {day(c.startAt)}–{day(c.endAt)}</div><Pill tone={['active', 'approved'].includes(c.status) ? 'green' : c.status === 'pending' ? 'amber' : 'red'}>{c.status}</Pill>{c.assignee ? <div className="small">Assigned to {c.assignee}</div> : null}{c.firstApproval ? <div className="small">First approval: {c.firstApproval}. A second person is needed.</div> : null}{c.status === 'pending' ? <WorkLine q="ads" taken id={c.id} at={c.sentAt ?? c.at} label={c.name} /> : null}</td>
                  <td style={{ maxWidth: 260 }}><b>{c.creative?.title}</b><div className="small">{c.creative?.body}</div><AdWords w={c.creative as unknown as AdWordsV} />{c.creative?.url ? <div className="small muted">{c.creative.url}</div> : null}{c.post ? <div className="small muted">Post: {c.post.text}{c.post.media.map(u => { const src = u.startsWith('/') ? API_URL + u : u, kind = /\.(mp4|mov|webm)(\?|$)/i.test(u) ? 'video' : /\.(jpe?g|png|gif|webp)(\?|$)/i.test(u) ? 'photo' : 'file'; return <div key={u}>{kind === 'video' ? <video src={src} controls preload="metadata" style={{ maxWidth: 240, maxHeight: 240 }} /> : kind === 'photo' ? <img src={src} alt="The post's photo" style={{ maxWidth: 240, maxHeight: 240 }} /> : null} <a href={src} target="_blank" rel="noreferrer">Open the {kind}</a></div>; })}</div> : null}</td>
                  <td className="small"><TargetChips t={c.targeting} /><br />{(c.placements ?? []).join(', ')}<Looks l={c.look} /></td>
                  <td>{c.label ? c.label : c.budget === undefined ? '' : `${inr(c.spent)} / ${inr(c.budget)}`}</td>
                  <td className="small">{c.impressions} imp · {c.clicks} clicks{c.ctr != null ? ` · ${(c.ctr * 100).toFixed(2)}%` : ''}</td>
                  <td><div className="row" style={{ gap: 6, alignItems: 'center', flexWrap: 'wrap' }}>
                    {c.status === 'pending' ? <>{noteBox(c.id)}
                      <button className="btn sm prism" disabled={busy === c.id} onClick={() => run(c.id, () => api(`/admin/campaigns/${c.id}/review`, { method: 'POST', body: { action: 'approve', note: note[c.id] ?? '', seen: c.seen } }), c.firstApproval ? 'Second approval given' : 'Saved successfully.', cmps.reload)}>Approve</button>
                      <button className="btn sm ghost" disabled={busy === c.id || needNote(c.id)} onClick={() => run(c.id, () => api(`/admin/campaigns/${c.id}/review`, { method: 'POST', body: { action: 'request_changes', note: note[c.id] } }), 'Changes requested', cmps.reload)}>Request changes</button>
                      <button className="btn sm ghost" disabled={busy === c.id || needNote(c.id)} onClick={() => run(c.id, () => api(`/admin/campaigns/${c.id}/review`, { method: 'POST', body: { action: 'reject', note: note[c.id] } }), 'Rejected', cmps.reload)}>Reject</button></> : null}
                    {['approved', 'active'].includes(c.status) ? <button className="btn sm ghost" disabled={busy === c.id || needNote(c.id)} title="Write a note first: the business reads it" onClick={() => run(c.id, () => api(`/admin/campaigns/${c.id}/review`, { method: 'POST', body: { action: 'pause', note: note[c.id] } }), 'Paused. The business sees your note and cannot lift it.', cmps.reload)}>Pause</button> : null}
                    {['approved', 'active', 'paused'].includes(c.status) ? <button className="btn sm danger" disabled={busy === c.id || needNote(c.id)} title="Write a note first: the business reads it" onClick={async () => { if (await sure(`Stop "${c.name}" for good? It cannot be started again. The business reads your note.`)) run(c.id, () => api(`/admin/campaigns/${c.id}/review`, { method: 'POST', body: { action: 'cancel', note: note[c.id] } }), 'Stopped. The business sees your note.', cmps.reload); }}>Stop</button> : null}
                    {c.status === 'paused' ? <button className="btn sm prism" disabled={busy === c.id} onClick={() => run(c.id, () => api(`/admin/campaigns/${c.id}/review`, { method: 'POST', body: { action: 'resume' } }), 'Resumed', cmps.reload)}>Resume</button> : null}
                    {c.spent ? <AdRefund id={c.id} name={c.name} spent={c.spent} done={m => { setMsg(m); cmps.reload(); all.reload(); }} /> : null}
                    {c.status !== 'pending' ? noteBox(c.id) : null}
                    <select aria-label="Kind of reason" value={code[c.id] ?? 'other'} onChange={e => setCode(x => ({ ...x, [c.id]: e.target.value }))}>{Object.entries(meta.data?.reasonCodes ?? { other: 'Other' }).map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
                    {OPEN.includes(c.status) ? <button className="btn sm ghost" disabled={busy === c.id || needWhy(c.id)} title="Needs a reason of 5 characters or more: the business sees it" onClick={() => act(c, 'hold', 'On hold', why(c.id))}>Hold</button> : null}
                    {meta.data?.moreDays && ['approved', 'active', 'paused'].includes(c.status) ? <span className="row" style={{ gap: 4 }}><input type="number" min={1} max={90} aria-label={`Days to add to ${c.name}`} placeholder="Days" value={more[c.id] ?? ''} onChange={e => setMore(x => ({ ...x, [c.id]: e.target.value }))} style={{ width: 72 }} />
                      <button className="btn sm ghost" disabled={busy === c.id || needWhy(c.id) || !(Number(more[c.id]) >= 1 && Number(more[c.id]) <= 90)} title="Needs a reason of 5 characters or more: the business reads it. The price stays the same" onClick={() => act(c, 'more-days', 'It runs longer now. The business sees your reason', { days: Math.round(Number(more[c.id])), reason: why(c.id).reason })}>Add days</button></span> : null}
                    {OPEN.includes(c.status) ? <button className="btn sm ghost" disabled={busy === c.id} onClick={() => setEdit(edit?.id === c.id ? null : { id: c.id, name: c.name, title: c.creative?.title ?? '', body: c.creative?.body ?? '' })}>Edit words</button> : null}
                    {cst === 'archived' ? <button className="btn sm ghost" disabled={busy === c.id} onClick={() => act(c, 'restore', 'Restored')}>Restore</button>
                      : ENDED.includes(c.status) ? <button className="btn sm ghost" disabled={busy === c.id || needWhy(c.id)} title="Needs a reason of 5 characters or more" onClick={() => act(c, 'archive', 'Archived', why(c.id))}>Archive</button> : null}
                    {c.assignee ? <button className="btn sm ghost" disabled={busy === c.id} onClick={() => act(c, 'unassign', 'Not assigned any more')}>Unassign</button> : <button className="btn sm ghost" disabled={busy === c.id} onClick={() => act(c, 'assign', 'Assigned to you')}>Take it</button>}
                    {edit?.id === c.id ? <div className="grid" style={{ gap: 6, width: '100%' }}>
                      <input aria-label="Campaign name" maxLength={120} value={edit.name} onChange={e => setEdit({ ...edit, name: e.target.value })} />
                      <input aria-label="Ad title" maxLength={120} value={edit.title} onChange={e => setEdit({ ...edit, title: e.target.value })} />
                      <textarea aria-label="Ad text" maxLength={500} value={edit.body} onChange={e => setEdit({ ...edit, body: e.target.value })} />
                      <span className="small muted">The business is told what changed and why. Somebody else approves it afterwards.</span>
                      <button className="btn sm prism" disabled={busy === c.id || needWhy(c.id) || edit.name.trim().length < 2} onClick={() => act(c, 'modify', 'Words changed', { ...why(c.id), name: edit.name, title: edit.title, body: edit.body }, 'PUT')}>Save words</button></div> : null}
                  </div></td>
                </tr>))}</tbody></table>)}
        </>) : tab === 'creatives' ? (
          crs.error ? <Off r={crs} /> : !crs.data?.creatives.length ? <p className="muted">No creatives waiting.</p> : (
            <table className="mt"><thead><tr><th>Creative</th><th>Media</th><th>Campaign</th><th /></tr></thead>
              <tbody>{firstFile(crs.data.creatives, x => x.id).map(x => (
                <tr key={x.id}>
                  <td style={{ maxWidth: 280 }}><b>{x.title}</b> <Pill tone="amber">{x.format}</Pill><div className="small">{x.body}</div>{x.game ? <div className="small"><b>{x.game === 'cold' ? 'Small game: people rub the picture until it is ice cold.' : 'Small game: people wipe frost off the picture.'}</b> Your yes covers the game too.</div> : null}<AdWords w={x.words} /><div className="small muted">{x.cta} → {x.url}</div><Looks l={(x.safety?.flags ?? []).map(f => f.detail)} /><WorkLine q="adpictures" id={x.id} at={x.sentAt ?? x.at} label={x.title} /></td>
                  <td><AdFiles x={x} ok={seen[x.id] ?? []} set={l => setSeen(o => ({ ...o, [x.id]: l }))} /></td>
                  <td className="small">{x.advertiser}<br />{x.campaign}<br /><TargetChips t={x.targeting} /></td>
                  <td><div className="row" style={{ gap: 6, alignItems: 'center' }}>{noteBox(x.id)}
                    <button className="btn sm prism" disabled={busy === x.id || !allSeen(x, seen[x.id] ?? [])} onClick={() => run(x.id, () => api(`/admin/ads/creatives/${x.id}/review`, { method: 'POST', body: { action: 'approve', version: x.version, note: note[x.id] ?? '', ...(manyPages(x) ? { seen: x.media.map(m => m.mediaId) } : {}) } }), 'Creative approved', crs.reload)}>Approve</button>
                    <button className="btn sm ghost" disabled={busy === x.id || needNote(x.id)} onClick={() => run(x.id, () => api(`/admin/ads/creatives/${x.id}/review`, { method: 'POST', body: { action: 'reject', version: x.version, note: note[x.id] } }), 'Creative rejected', crs.reload)}>Reject</button></div></td>
                </tr>))}</tbody></table>)
        ) : (<>
          <div className="row mt">{['pending', 'verified', 'rejected', 'suspended', 'all'].map(s => <button key={s} className={'btn sm ' + (ast === s ? 'prism' : 'ghost')} aria-pressed={ast === s} onClick={() => setAst(s)}>{codeWord(s)}</button>)}</div>
          {advs.error ? <Off r={advs} /> : !advs.data?.length ? <p className="muted">Nothing here.</p> : (
            <table className="mt"><thead><tr><th>Business</th><th>Details</th><th>Wallet</th><th>Status</th><th /></tr></thead>
              <tbody>{advs.data.map(a => (
                <tr key={a.id}>
                  <td><b>{a.businessName}</b><div className="small muted">{a.legalName} · {codeWord(a.category)}</div></td>
                  <td className="small">{a.email}<br />{a.website}{a.taxId ? <><br />Tax id {a.taxId}</> : null}</td>
                  <td>{inr(a.wallet)}</td>
                  <td><Pill tone={a.status === 'verified' ? 'green' : a.status === 'pending' ? 'amber' : 'red'}>{a.status}</Pill>{a.reviewNote ? <div className="small muted">{a.reviewNote}</div> : null}</td>
                  <td><div className="row" style={{ gap: 6, alignItems: 'center', flexWrap: 'wrap' }}>{noteBox(a.id)}
                    {a.status !== 'verified' ? <button className="btn sm prism" disabled={busy === a.id} onClick={() => run(a.id, () => api(`/admin/advertisers/${a.id}/verify`, { method: 'POST', body: { status: 'verified', note: note[a.id] ?? '' } }), 'Verified', advs.reload)}>Verify</button> : null}
                    {a.status === 'pending' ? <button className="btn sm ghost" disabled={busy === a.id || needNote(a.id)} onClick={() => run(a.id, () => api(`/admin/advertisers/${a.id}/verify`, { method: 'POST', body: { status: 'rejected', note: note[a.id] } }), 'Rejected', advs.reload)}>Reject</button> : null}
                    {a.status === 'verified' ? <button className="btn sm ghost" disabled={busy === a.id || needNote(a.id)} onClick={() => run(a.id, () => api(`/admin/advertisers/${a.id}/verify`, { method: 'POST', body: { status: 'suspended', note: note[a.id] } }), 'Suspended (live campaigns paused)', advs.reload)}>Suspend</button> : null}
                  </div>{a.status === 'verified' && a.creditLimit !== undefined ? <CreditLine a={a} done={advs.reload} /> : null}</td>
                </tr>))}</tbody></table>)}
        </>)}
      </Card>
      <WhichAd />
    </div>
  );
}

/** Readable targeting for reviewers (instead of raw JSON): countries, states/zone, cities, languages, interests, 18+, app version, hours (IST). */
function TargetChips({ t }: { t?: Record<string, unknown> }) {
  const x = (t ?? {}) as Record<string, any>; const z = x.zone ?? {};
  const list = (v: unknown) => (Array.isArray(v) ? v.filter(Boolean).map(String) : []);
  const chips: [string, string][] = [];
  if (list(x.countries).length) chips.push(['Countries', list(x.countries).join(', ')]);
  if (list(z.states).length) chips.push([z.strict === false ? 'States (soft)' : 'States', list(z.states).join(', ')]);
  if (list(z.pins).length) chips.push(['PINs', `${list(z.pins).length} codes`]);
  if (list(z.excludeStates).length || list(z.excludePins).length) chips.push(['Excluded', [...list(z.excludeStates), ...(list(z.excludePins).length ? [`${list(z.excludePins).length} PINs`] : [])].join(', ')]);
  if (list(x.cities).length) chips.push(['Cities', list(x.cities).join(', ')]);
  if (list(x.langs).length) chips.push(['Languages', list(x.langs).join(', ')]);
  if (list(x.interests).length) chips.push(['Interests', list(x.interests).join(', ')]);
  if (x.category) chips.push(['Category', String(x.category)]);
  if (x.adultsOnly) chips.push(['Audience', '18+ only']);
  if (x.appVersion && (x.appVersion.min || x.appVersion.max)) chips.push(['App', `${x.appVersion.min ?? 'any'} – ${x.appVersion.max ?? 'any'}`]);
  if (x.hours && (x.hours.from || list(x.hours.days).length)) chips.push(['Hours (IST)', `${list(x.hours.days).join(' ') || 'every day'} ${x.hours.from ?? ''}${x.hours.to ? '–' + x.hours.to : ''}`.trim()]);
  if (x.age) chips.push(['Age', (x.age.max ?? 65) >= 65 ? `${x.age.min ?? 18} and over` : `${x.age.min ?? 18} to ${x.age.max}`]);
  if (x.gender) chips.push(['Shown to', String(x.gender)]);
  if (list(x.devices).length) chips.push(['Devices', list(x.devices).join(', ')]);
  if (x.radius) chips.push(['Around', `${x.radius.label || `${x.radius.lat}, ${x.radius.lng}`} (${x.radius.km} km)`]);
  if (x.polygon) chips.push(['Place', 'an area drawn on the map']);
  if (Array.isArray(x.areas) && x.areas.length) chips.push(['Small areas', x.areas.map((a: { name?: string }) => a.name || 'no name').join(', ')]);
  if (x.slots) chips.push(['Times (IST)', [...[...(x.slots.list ?? []), ...(x.slots.own ?? [])].map((s: { name?: string; from: string; to: string }) => `${s.name ? s.name + ' ' : ''}${s.from}–${s.to}`), ...(list(x.slots.days).length ? [list(x.slots.days).join(' ')] : [])].join(', ')]);
  if (!chips.length) return <span className="muted">Everyone eligible</span>;
  return <span className="chips">{chips.map(([k, v]) => <span key={k} className="chip" title={k}><b>{k}:</b> {v}</span>)}{x.gender ? <b className="small" role="note">This ad chose {String(x.gender)}. Open its link before you approve: refuse it if it is a chat or a form, because the business would learn who these people are.</b> : null}</span>;
}
