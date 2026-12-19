/* Design maker and Story maker (owner 13 Dec 2026). Switches, all off until switched on here.
   For each tool: free ones a day, paid or free only, the price (one price, or steps), ads for free use, and the plans with no daily limit.
   GET /admin/maker · PUT /admin/maker · PUT /admin/maker/switch. Prices are kept in paise on the server and shown in rupees here. */
import { useState } from 'react';
import { KIT } from '../App';
import { Story3dCard } from './Story3dCard';
import { PhotoThemes } from './PhotoThemes';
import { StyleTexts } from './StyleTexts';
import { api, ApprovalPending, useApi } from '../api';
import { DesignLibraryCard } from './DesignLibraryCard';

type Tier = { from: number; to?: number | null; unit: number };
type Slab = { type: 'per_unit'; unit: number } | { type: 'graduated'; tiers: Tier[] } | null;
type Rule = { freePerDay: number; paid: boolean; slab: Slab; ads: boolean; plans: string[]; /** ad pictures and ad videos only; 0 = no limit for the month */ perMonth?: number; /** saves without the watermark only: several for one price */ pack?: { n: number; paise: number } | null };
type View = { switches: Record<string, boolean>; rules: Record<Tool, Rule>; plans: string[] };
type Tool = 'design' | 'story' | 'photo' | 'style' | 'adpic' | 'advid' | 'clean' | 'scene';
type Step = { count: string; rupees: string };
const NAMES: Record<string, string> = { designMaker: 'Design maker', storyMaker: 'Story maker', photoMaker: 'Photo Maker', myStyle: 'My Style', makerFromLink: 'Make from a link',
  storyMap: 'Story: map', storyTimeline: 'Story: timeline', storyQuiz: 'Story: quiz', storyComic: 'Story: comic', storyVideo: 'Story: video', photoVideo: 'Photo Maker: short video', designLibrary: 'Design library', adPictures: 'Ad pictures', adPictureVideo: 'Ad pictures: moving ads', adPictureMark: 'Ad pictures: watermark', cleanSaves: 'Save without the watermark', story3d: '3D story', story3dInvite: '3D story: invitation links' };
const TOOLS: Tool[] = ['design', 'story', 'photo', 'style', 'adpic', 'advid', 'clean', 'scene'];
const TOOL_NAME: Record<Tool, string> = { design: NAMES.designMaker, story: NAMES.storyMaker, photo: NAMES.photoMaker, style: NAMES.myStyle, adpic: NAMES.adPictures, advid: NAMES.adPictureVideo, clean: NAMES.cleanSaves, scene: NAMES.story3d };
const NOTES: Record<string, string> = { story3d: 'Words and own photos become a moving 3D place: 12 designs, 12 patterns, 9 shapes. The phone draws it and our server joins the video; no AI model and no paid service. Needs Story maker. Designs, parts and places are set below.', story3dInvite: 'A secret link to a 3D story where guests can answer. It ends by itself. Needs 3D story.', adPictureMark: 'Ad pictures and ad videos carry the watermark at the bottom. Its words and design are set on the Studio page. A person takes it off through “Save without the watermark”. Needs Ad pictures.', cleanSaves: 'A person saves somebody’s photo or video without the mark: free ones, a plan that includes it, a price for each, or a pack. The creator must allow saving. Needs Downloads (Studio page, where the mark itself is set).', adPictures: 'One sentence and the person’s own photo become ads in four sizes. Only their own words; no picture-making model and no paid service.', adPictureVideo: 'The finished ad as a short video of 5 to 30 seconds, with or without sound. Our server makes one at a time and keeps no copy. Needs Ad pictures.', designMaker: 'Cards, invitations, posters and other designs from a few words.', storyMaker: 'Stories from text, notes or sources.', photoMaker: 'A person’s own photo as a comic, sketch, film still, quote or card. Made on the phone.', myStyle: 'Adults only. Colours, a week’s dress plan, hair ideas and sizes. The photo, height and weight stay on the phone.',
  makerFromLink: 'Paste a link: the page’s public words become the starting point. Pictures, video and music from the link are never taken.',
  storyMap: 'One main idea with its parts around it. Needs Story maker.', storyTimeline: 'Dates in order, with what happened. Needs Story maker.', storyQuiz: 'The person writes questions and answers; friends can play on the same phone. Needs Story maker.',
  storyComic: 'Our own drawn people speak the person’s words. Needs Story maker.', storyVideo: 'Any story saved as a silent video, made on our server. Needs Story maker.',
  designLibrary: 'Ready-made designs to start from, with search and filters. Needs Design maker.',
  photoVideo: 'The finished picture as a silent video of 6 seconds, made on our server and not kept. Needs Photo Maker.' };
const PLAN_NAMES: Record<string, string> = { plus: 'Plus', pro: 'Pro', business: 'Business', enterprise: 'Enterprise' };

/** Rows on the page -> the stored price. One row = one price for every extra one; more rows = steps, the last row has no end. */
export function toSlab(steps: Step[]): Slab {
  const rows = steps.map(s => ({ n: Math.floor(Number(s.count)), unit: Math.round(Number(s.rupees) * 100) })).filter(s => Number.isFinite(s.unit) && s.unit >= 0);
  if (!rows.length) return null;
  if (rows.length === 1) return { type: 'per_unit', unit: rows[0].unit };
  let from = 1; const tiers: Tier[] = [];
  rows.forEach((r, i) => { const last = i === rows.length - 1; const n = last ? 0 : Math.max(1, r.n || 1); tiers.push(last ? { from, unit: r.unit } : { from, to: from + n - 1, unit: r.unit }); from += n; });
  return { type: 'graduated', tiers };
}
export function toSteps(s: Slab): Step[] {
  if (!s) return [{ count: '', rupees: '' }];
  if (s.type === 'per_unit') return [{ count: '', rupees: String(s.unit / 100) }];
  return s.tiers.map(t => ({ count: t.to == null ? '' : String(t.to - t.from + 1), rupees: String(t.unit / 100) }));
}

export function MakerPage() {
  const { Card, Toggle, Gate } = KIT;
  const r = useApi<View>('/admin/maker');
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState(''); const [edit, setEdit] = useState<Partial<Record<Tool, Rule & { steps: Step[] }>>>({});
  const run = async (f: () => Promise<unknown>, ok: string) => {
    if (busy) return;
    setBusy(true); setMsg('');
    try { await f(); setMsg(ok); } catch (e) { if (e instanceof ApprovalPending) setEdit({}); setMsg(e instanceof Error ? e.message : 'That did not work'); }
    r.reload(); setBusy(false);
  };
  return <Gate rs={[r]}>{() => {
    const cur = (t: Tool) => edit[t] ?? { ...r.data!.rules[t], steps: toSteps(r.data!.rules[t].slab) };
    const set = (t: Tool, p: Partial<Rule & { steps: Step[] }>) => setEdit({ ...edit, [t]: { ...cur(t), ...p } });
    const body = (t: Tool) => { const c = cur(t); return { freePerDay: c.freePerDay, paid: c.paid, slab: toSlab(c.steps), ads: c.ads, plans: c.plans, ...(c.perMonth === undefined ? {} : { perMonth: c.perMonth }), ...(c.pack === undefined ? {} : { pack: c.pack }) }; };
    return <>
      {msg ? <p className="note" role="status">{msg}</p> : null}
      <Card title="Switches">
        <table><tbody>{Object.keys(NAMES).map(k => <tr key={k}>
          <td><b>{NAMES[k]}</b><div className="note">{NOTES[k]}</div></td>
          <td style={{ textAlign: 'right' }}><Toggle on={r.data!.switches[k] === true} disabled={busy} label={NAMES[k]} onClick={() => { const on = r.data!.switches[k] !== true; run(() => api('/admin/maker/switch', { method: 'PUT', body: { key: k, on } }), `${NAMES[k]} is ${on ? 'on' : 'off'}`); }} /></td>
        </tr>)}</tbody></table>
        <p className="note">All are off until you switch them on. Staff accounts always use them free.</p>
      </Card>
      <div className="grid g2">{TOOLS.filter(t => r.data!.rules[t]).map(t => { const c = cur(t); return <Card key={t} title={`${TOOL_NAME[t]}: free and paid`}>
        <label style={{ display: 'flex', flexDirection: 'column', gap: 4, marginBottom: 10 }}><span>Free ones a day for each person (0 to 1,000)</span>
          <input type="number" min={0} max={1000} value={c.freePerDay} disabled={busy} onChange={e => set(t, { freePerDay: Math.max(0, Math.min(1000, Math.floor(Number(e.target.value) || 0))) })} /></label>
        {c.perMonth === undefined ? null : <label style={{ display: 'flex', flexDirection: 'column', gap: 4, marginBottom: 10 }}><span>Most free ones a month for each person (0 = no limit for the month)</span>
          <input type="number" min={0} max={30000} value={c.perMonth} disabled={busy} onChange={e => set(t, { perMonth: Math.max(0, Math.min(30000, Math.floor(Number(e.target.value) || 0))) })} /></label>}
        <div className="row"><Toggle on={c.paid} disabled={busy} label="Paid after the free ones" onClick={() => set(t, { paid: !c.paid })} /><span>Paid after the free ones</span></div>
        <p className="note">Off: when the free ones are used, the person waits until tomorrow. On: the person can pay the price below for one more, with service credits. This works only in test mode until real payments are opened; until then the app says “coming later”. A new price waits for a second finance person in Approvals.</p>
        {c.steps.map((s, i) => { const last = i === c.steps.length - 1; return <div className="row mt" key={i}>
          {c.steps.length > 1 ? (last ? <span>After that, each costs</span> : <><span>{i ? 'Next' : 'First'}</span><input type="number" min={1} style={{ width: 80 }} aria-label="How many" value={s.count} disabled={busy} onChange={e => set(t, { steps: c.steps.map((x, j) => (j === i ? { ...x, count: e.target.value } : x)) })} /><span>cost each</span></>) : <span>Each extra one costs</span>}
          <span>₹</span><input type="number" min={0} step="0.5" style={{ width: 90 }} aria-label="Rupees" value={s.rupees} disabled={busy} onChange={e => set(t, { steps: c.steps.map((x, j) => (j === i ? { ...x, rupees: e.target.value } : x)) })} />
        </div>; })}
        <div className="row mt">
          <button className="btn sm ghost" disabled={busy || c.steps.length >= 5} onClick={() => set(t, { steps: [...c.steps.slice(0, -1), { count: '10', rupees: c.steps[c.steps.length - 1].rupees }, c.steps[c.steps.length - 1]] })}>Add a price step</button>
          {c.steps.length > 1 ? <button className="btn sm ghost" disabled={busy} onClick={() => set(t, { steps: [c.steps[c.steps.length - 1]] })}>One price only</button> : null}
        </div>
        {c.pack === undefined ? null : <div className="row mt"><Toggle on={!!c.pack} disabled={busy} label="Sell a pack" onClick={() => set(t, { pack: c.pack ? null : { n: 10, paise: 0 } })} /><span>Sell a pack</span>{c.pack ? <>
          <input type="number" min={2} max={1000} style={{ width: 80 }} aria-label="How many in the pack" value={c.pack.n} disabled={busy} onChange={e => set(t, { pack: { n: Math.floor(Number(e.target.value) || 0), paise: c.pack!.paise } })} /><span>for ₹</span>
          <input type="number" min={1} style={{ width: 90 }} aria-label="Price of the pack in rupees" value={c.pack.paise ? c.pack.paise / 100 : ''} disabled={busy} onChange={e => set(t, { pack: { n: c.pack!.n, paise: Math.round(Number(e.target.value) * 100) || 0 } })} /></> : null}</div>}
        <div className="row mt"><Toggle on={c.ads} disabled={busy} label="Show ads to people using it free" onClick={() => set(t, { ads: !c.ads })} /><span>Show ads to people using it free</span></div>
        <p className="note mt">Plans with no daily limit:</p>
        <div className="row">{r.data!.plans.map(p => <label key={p} className="row" style={{ gap: 4 }}><input type="checkbox" checked={c.plans.includes(p)} disabled={busy} onChange={e => set(t, { plans: e.target.checked ? [...c.plans, p] : c.plans.filter(x => x !== p) })} />{PLAN_NAMES[p] ?? p}</label>)}</div>
      </Card>; })}</div>
      <button className="btn" disabled={busy || !Object.keys(edit).length} onClick={() => run(async () => { for (const t of TOOLS) { const k = r.data!.rules[t] && cur(t).pack; if (k && (k.paise < 1 || k.n < 2)) throw new Error(k.paise < 1 ? `${TOOL_NAME[t]}: write a price for the pack` : `${TOOL_NAME[t]}: a pack needs at least 2`); } await api('/admin/maker', { method: 'PUT', body: Object.fromEntries(TOOLS.filter(t => r.data!.rules[t]).map(t => [t, body(t)])) }); setEdit({}); }, 'Saved successfully.')}>Save free and paid rules</button>
      {r.data!.rules.clean ? <CleanPerson /> : null}
      <Story3dCard />
      <DesignLibraryCard />
      <PhotoThemes />
      <StyleTexts />
    </>;
  }}</Gate>;
}

/** One person's own rule for saving without the watermark, whatever the plan says. */
function CleanPerson() {
  const { Card } = KIT; const [q, setQ] = useState(''); const [p, setP] = useState<{ userId: string; handle: string; rule: string } | null>(null); const [msg, setMsg] = useState(''); const [busy, setBusy] = useState(false);
  const go = async (f: () => Promise<void>) => { if (busy) return; setBusy(true); setMsg(''); try { await f(); } catch (e) { setMsg(e instanceof Error ? e.message : 'That did not work'); } setBusy(false); };
  const find = () => go(async () => { setP(null); const l = await api<{ id: string; handle: string }[]>(`/admin/users?limit=10&q=${encodeURIComponent(q.trim())}`); const u = l.find(x => x.handle.replace(/^@/, '') === q.trim().replace(/^@/, '')) ?? (l.length === 1 ? l[0] : null); if (!u) { setMsg(l.length ? 'Several people match. Type the whole @ID.' : 'Nobody found'); return; } setP(await api(`/admin/clean-saves/person/${encodeURIComponent(u.id)}`)); });
  const put = (rule: string) => go(async () => { setP(await api(`/admin/clean-saves/person/${encodeURIComponent(p!.userId)}`, { method: 'PUT', body: { rule } })); setMsg('Saved successfully.'); });
  return <Card title="Save without the watermark: one person">
    <form className="row" onSubmit={e => { e.preventDefault(); if (q.trim()) find(); }}><input aria-label="Person’s @ID" placeholder="@ID" value={q} onChange={e => setQ(e.target.value)} /><button className="btn sm" disabled={busy || !q.trim()}>Find</button></form>
    {p ? <div className="row mt"><b>{p.handle}</b><select aria-label="Rule for this person" value={p.rule} disabled={busy} onChange={e => put(e.target.value)}><option value="">As everyone else</option><option value="free">Always free for this person</option><option value="closed">Never for this person</option></select></div> : null}
    {msg ? <p className="note" role="status">{msg}</p> : null}
  </Card>;
}
