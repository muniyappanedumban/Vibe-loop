/* RAJI (owner GO 12 Dec): the assistant's Super Admin desk. Overview, engine switches (the real rows live in All switches: features.rji + rji*),
   feature × tier entitlements, plans and prices of the separate RAJI subscription, one person's overrides, and the models. Every change is a
   server call that is kept in the history; nothing here is decorative. Everything of RAJI is OFF until the owner turns features.rji on. */
import { PersonBox } from './PersonBox';
import { MyAvatarCard } from './MyAvatarCard';
import { noted } from '../noted';
import { RjiLimits, RjiPrices } from './RjiLimits';
import { RajiYesCard } from './RajiYesCard';
import { MorningNote } from './MorningNote';
import { RajiHelpers } from './RajiHelpers';
import RjiOutreachCard from './RjiOutreachCard';
import RjiLeadsCard from './RjiLeadsCard';
import RajiSitesCard from './RajiSitesCard';
import RjiGatewayCard from './RjiGatewayCard';
import RjiLanguagesCard from './RjiLanguagesCard';
import RjiInsightsCard, { RjiLessonsCard } from './RjiInsightsCard';
import PaidAiCard from './PaidAiCard';
import RajiLabelCard from './RajiLabelCard';
import RajiCrewCard from './RajiCrewCard';
import { RajiFacts, RajiPlaces } from './RajiFactsCard';
import { PetDiet } from './ListDesks';
import LiftAsk from './LiftAsk';
import RajiBusinessCard from './RajiBusinessCard';
import { FamilyShieldCard, MessagePlansCard, ShopVisitsCard, WinBackCard } from './ShieldWinBackCards';
import PetCareCard from './PetCareCard';
import RajiPicturesCard from './RajiPicturesCard';
import RajiSeriesCard from './RajiSeriesCard';
import PictureStyleCard from './PictureStyleCard';
import RajiSourcesCard from './RajiSourcesCard';
import { RajiFairCard, RajiOthersCard, RajiTextsCard, RajiTopicCard, type Other } from './RajiMindCard';
import RjiEmergencyCard, { RjiModelRollbackCard } from './RjiEmergencyCard';
import { useCallback, useEffect, useState } from 'react';
import { api, ApprovalPending, useApi } from '../api';
import { SwitchHere } from '../TurnOn';
import { KIT } from '../App';
import { codeWord } from '../plainWords';

type Overview = { on: boolean; stopped: boolean; emergency?: { on: boolean; reason: string; by: string; at: number | null }; engines: Record<string, boolean>; parts?: Record<string, boolean>; people: { withSettings: number; activeToday: number; paidByTier: Record<string, number> }; requestsToday: number; actionsToday: number; plans: Plans };
type Ent = { tiers: string[]; catalogue: Record<string, { name: string; engine: string; risk: string; lockedFree: boolean }>; values: Record<string, Record<string, string | number>> };
type Plans = Record<string, { name: string; month: number; quarter: number; year: number; trialDays: number; on: boolean; custom: boolean; blurb: string; saved?: boolean }>;
type Person = { user: { id: string; handle: string }; tier: string; admin: { tier?: string; until?: number; limits?: Record<string, number>; off?: string[]; suspended?: boolean; note?: string }; usageToday: Record<string, number> };
type Models = { others?: Other[]; paidOpen?: boolean; servers?: string[]; disabledModels?: string[]; serverUrl: string; serverModel: string; serverOn: boolean; externalOn: boolean; externalModel: string; timeoutSec: number; maxTokens: number; serverPerDay: Record<string, number>; phoneOn: boolean; phoneModelName: string; phoneModelUrl: string; phoneModelMb: number; phoneModelSha256: string; phoneMinRamGb: number; phoneWifiOnly: boolean };
type VoiceCfg = { wakeModel?: { version: string; files: unknown[] }; wakeFetch?: { quiet: boolean; cellular: boolean; userButton: boolean }; maxClipSec: number; languages: string[]; deviceSpeech: boolean; maxSayChars: number; listen: boolean; serverVoices: string[]; all: { code: string; name: string; native: string }[]; disclosure: Record<string, string>; note: string };
type Integ = { items: { id: string; name: string; available: boolean; configured: boolean; note: string }[]; note: string };
type ShieldKind = 'chat' | 'call' | 'video' | 'link' | 'file';
type Shield = { adminAlertLevel: 'caution' | 'warning' | 'danger'; notifyUsers: boolean; kinds?: Record<ShieldKind, boolean>; extraKeywords: string[]; keepDays: number; takeMeThere: { label: string; page: string }[]; patterns: string[]; limits: string };
type Desk = { sections: { key: string; name: string; on: boolean; page: string }[]; queues: { what: string; n: number; page: string }[]; numbers: Record<string, any>; suggestions: string[];
  summary: { text: string; model: string; note: string } | null; takeMeThere: { label: string; page: string }[]; rules: string[]; ahead?: { kind: string; text: string; why: string; page: string }[] | null };
type Audience = { promotionId: string; has: boolean; matched?: string; floor?: number; consent?: string; attested?: boolean; dpdpNote?: string };
type Editor = { cats: Record<string, { on: boolean; tier: string; name: string; how: string; tool: string; switch: string; where: string; waiting: boolean }>; tiers: string[]; count: number; note: string };
type Phone = { wakeWords: string[]; actions: Record<string, boolean>; upiMaxRupees: number; emergencyNumber: string; apps: Record<string, string>; note: string; callBridgeUrl?: string; callBridge?: { set: boolean; from: 'admin' | 'server' | null; waits: string | null } };
type Studio = { maxSec: number; lipSync: boolean; voiceClone: boolean; textToVideo?: boolean; textToImage?: boolean; device?: string; textVideoMaxSec?: number; renderer: string; piper: boolean; engines: Record<string, string>; enginePaths: Record<string, { bin: string | null; model: string | null }>; licences?: Record<string, { program: string; licence: string; business: boolean | null; source: string; note: string; instead: string }>; voiceFiles?: { file: string; set: string; licence: string; business: boolean | null; used: boolean; says: string }[]; jobs: Record<string, number> };
type ShieldOv = { days: number; flags: number; byLevel: Record<string, number>; byCategory: Record<string, number>; byState: Record<string, number>; openAdminAlerts: number; note: string };
type Health = { reachable: boolean; models: string[]; hasModel: boolean; error?: string; external?: { on: boolean; configured: boolean } };
const ENGINES: [string, string][] = [['rji', 'RAJI itself'], ['rjiChat', 'RAJI chat'], ['rjiVoice', 'Voice assistant'], ['rjiAutomation', 'Automation engine'], ['rjiSocial', 'Social media automation'], ['rjiMessaging', 'Messaging automation'], ['rjiPhone', 'Phone assistant'], ['rjiAds', 'Advertising assistant'], ['rjiVideo', 'Video assistance'], ['rjiScheduling', 'Scheduling'], ['rjiIntegrations', 'External integrations'], ['rjiMemory', 'AI memory'], ['rjiLearning', 'AI learning'], ['rjiExternalModels', 'External AI models'], ['rjiStudio', 'Avatar video and voice studio'], ['rjiSupport', 'AI support desk']];
/** The ten new parts of the RAJI page (owner's yes, 16 Dec). Each session adds one line for its own part; the switch must be registered in the rji group on the server. */
export const NEW_PARTS: [string, string][] = [
  ['rjiYes', 'A clear yes, with a receipt'],
  ['rjiTaskList', 'One task list'],
  ['rjiWhen', 'Tasks that wait for something'],
  ['rjiSites', 'Help with websites'],
  ['rajiWhy', 'Why is this closed, and help with a payment'],
  ['rajiBills', 'Find my bills'],
  ['rajiMorning', 'Morning note for staff'],
  ['rajiPayLang', 'Pay said in your own language'],
  ['rajiPayHelp', 'Help with an order: status, cancel, UPI reference, problem'],
  ['billReader', 'Read a bill photo: amount, due date'],
];
const TABS = ['Overview', 'Admin desk', 'Entitlements', 'Plans', 'Person', 'Models', 'Voice', 'Integrations', 'Shield', 'Phone', 'Studio', 'Editor', 'Audience', 'Super agent', 'Vision', 'Outreach', 'Insights', 'Business', 'Pets'] as const;
/** The tabs in five groups, so a person sees at most five at a time (owner, 15 Dec). Every tab is in exactly one. */
export const TAB_GROUPS: [string, (typeof TABS)[number][]][] = [['Today', ['Overview', 'Admin desk', 'Insights']], ['Plans and people', ['Plans', 'Entitlements', 'Person', 'Audience']], ['Talking and help', ['Voice', 'Phone', 'Super agent', 'Integrations', 'Shield']], ['Make', ['Studio', 'Editor', 'Vision', 'Models']], ['Business and pets', ['Business', 'Outreach', 'Pets']]];
type Vision = { features: Record<string, boolean>; device: string; perDayAll: number; describePerDay: number; readsWords?: string[]; devices: string[]; catalogue: Record<string, { name: string; needs: string; status: string; where?: string; switches?: string[]; waits?: string }>; note: string };
type SupportCfg = { autoTicket: boolean; autoReply?: 'off' | 'closed' | 'always'; escalateWords: string[]; note: string };
type Agent = { humanOnly: string[]; playbooks: Record<string, string>; tone: string; langs: string[]; autoQueue: boolean; categories: string[]; tones: string[]; languages: string[]; note: string };
const rupees = (minor: number) => minor ? `₹${(minor / 100).toLocaleString('en-IN')}` : '₹0';

export function RjiAi() {
  const { Card, Kpi, Pill, Toggle } = KIT;
  const [tab, setTab] = useState<(typeof TABS)[number]>('Overview'); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [ov, setOv] = useState<Overview | null>(null); const [ent, setEnt] = useState<Ent | null>(null); const [plans, setPlans] = useState<Plans | null>(null);
  const [voice, setVoice] = useState<VoiceCfg | null>(null); const [integ, setInteg] = useState<Integ | null>(null); const [shield, setShield] = useState<Shield | null>(null); const [phone, setPhone] = useState<Phone | null>(null); const [desk, setDesk] = useState<Desk | null>(null); const [writing, setWriting] = useState(false); const [editor, setEditor] = useState<Editor | null>(null); const [studio, setStudio] = useState<Studio | null>(null); const [aud, setAud] = useState<Audience | null>(null); const [audPid, setAudPid] = useState(''); const [audNums, setAudNums] = useState(''); const [audConsent, setAudConsent] = useState(''); const [audAttest, setAudAttest] = useState(false); const [audMsg, setAudMsg] = useState<string | null>(null); const [deskErr, setDeskErr] = useState<string | null>(null);
  const [idea, setIdea] = useState({ idea: '', brandId: '', format: 'card', states: '', skippable: true, maxSec: 0, mandatoryReason: '' }); const [drafted, setDrafted] = useState<string | null>(null); const [shieldOv, setShieldOv] = useState<ShieldOv | null>(null);
  const [agent, setAgent] = useState<Agent | null>(null); const [vision, setVision] = useState<Vision | null>(null); const [sup, setSup] = useState<SupportCfg | null>(null);
  const [models, setModels] = useState<Models | null>(null); const [health, setHealth] = useState<Health | null>(null);
  const fin = (useApi<{ perms: string[] }>('/admin/me/permissions').data?.perms ?? []).includes('finance.read');      // plans and prices are finance's
  const [uid, setUid] = useState(''); const [person, setPerson] = useState<Person | null>(null);
  const load = useCallback(async () => { try { setOv(await api<Overview>('/admin/rji/overview')); } catch (e) { setMsg((e as Error).message); } }, []);
  useEffect(() => { load(); }, [load]);
  const run = async (f: () => Promise<unknown>) => { setBusy(true); setMsg(null); try { await f(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const isOn = (k: string) => !!ov && (k === 'rji' ? ov.on : (ov.engines[k] ?? ov.parts?.[k]) === true);
  /** The same server call as the Switch desk: a reason, the history, and a second person where the rule asks for one. */
  const turn = async (k: string, name: string) => {
    const on = !isOn(k); const why = await noted(`Turn ${on ? 'ON' : 'OFF'}: ${name}, for everyone.\nWhy? (5 characters or more, kept in the history)`);
    if (why === null) return; if (why.trim().length < 5) { setMsg('Not changed: write a reason of 5 characters or more.'); return; }
    setBusy(true); setMsg(null);
    try { await api(`/admin/features/center/${encodeURIComponent(k)}/switch`, { method: 'PUT', body: { on, reason: why.trim() } }); setMsg(`Saved successfully. ${name} is now ${on ? 'ON' : 'OFF'}.`); }
    catch (e) { setMsg(e instanceof ApprovalPending ? `${name}: sent. A second person must approve it in Approvals before it changes.` : `Not changed: ${(e as Error).message}`); }
    finally { await load(); setBusy(false); }
  };
  const open = (t: (typeof TABS)[number]) => { setTab(t); if (t === 'Entitlements' && !ent) run(async () => setEnt(await api<Ent>('/admin/rji/entitlements')));
    if (t === 'Plans' && !plans && fin) run(async () => setPlans(await api<Plans>('/admin/rji/plans')));
    if (t === 'Admin desk' && !desk) run(async () => { try { setDesk(await api<Desk>('/admin/rji/desk?summary=false')); } catch (e) { setDeskErr((e as Error).message); return; }
      setWriting(true); api<Pick<Desk, 'summary'>>('/admin/rji/desk/summary').then(r => { if (r.summary) setDesk(d => d && { ...d, summary: r.summary }); }).catch(() => undefined).finally(() => setWriting(false)); });      // the model needs seconds: the desk is drawn first
    // Audience tab loads on demand by promotion id
    if (t === 'Super agent' && !agent) run(async () => { setAgent(await api<Agent>('/admin/rji/agent')); setSup(await api<SupportCfg>('/admin/rji/support')); });
    if (t === 'Vision' && !vision) run(async () => setVision(await api<Vision>('/admin/rji/vision')));
    if (t === 'Editor' && !editor) run(async () => setEditor(await api<Editor>('/admin/rji/editor')));
    if (t === 'Phone' && !phone) run(async () => setPhone(await api<Phone>('/admin/rji/phone')));
    if (t === 'Studio' && !studio) run(async () => setStudio(await api<Studio>('/admin/rji/studio')));
    if (t === 'Shield' && !shield) run(async () => { setShield(await api<Shield>('/admin/rji/shield')); setShieldOv(await api<ShieldOv>('/admin/rji/shield/overview')); });
    if (t === 'Integrations' && !integ) run(async () => setInteg(await api<Integ>('/admin/rji/integrations')));
    if (t === 'Voice' && !voice) run(async () => setVoice(await api<VoiceCfg>('/admin/rji/voice')));
    if (t === 'Models' && !models) run(async () => { setModels(await api<Models>('/admin/rji/models')); setHealth(await api<Health>('/admin/rji/models/health')); }); };
  const setEntValue = (fid: string, tier: string, raw: string) => run(async () => {
    const v: string | number = /^\d+$/.test(raw) ? Number(raw) : raw;
    setEnt(await api<Ent['values']>('/admin/rji/entitlements', { method: 'PUT', body: { [fid]: { [tier]: v } } }).then(values => ({ ...ent!, values })));
  });
  const savePlan = (tier: string, patch: Record<string, unknown>) => run(async () => setPlans(await api<Plans>('/admin/rji/plans', { method: 'PUT', body: { [tier]: patch } })));
  const findPerson = () => run(async () => setPerson(await api<Person>(`/admin/rji/users/${encodeURIComponent(uid.trim())}`)));
  const setPerson_ = (patch: Record<string, unknown>) => run(async () => { await api(`/admin/rji/users/${encodeURIComponent(person!.user.id)}`, { method: 'PUT', body: patch }); setPerson(await api<Person>(`/admin/rji/users/${encodeURIComponent(person!.user.id)}`)); });
  const saveShield = (patch: Record<string, unknown>) => run(async () => setShield(await api<Shield>('/admin/rji/shield', { method: 'PUT', body: patch })));
  const savePhone = (body: Record<string, unknown>) => run(async () => setPhone(await api<Phone>('/admin/rji/phone', { method: 'PUT', body })));
  const saveStudio = (body: Record<string, unknown>) => run(async () => setStudio(await api<Studio>('/admin/rji/studio', { method: 'PUT', body })));
  const saveEditor = (id: string, patch: { on?: boolean; tier?: string }) => run(async () => setEditor(await api<Editor>('/admin/rji/editor', { method: 'PUT', body: { cats: { [id]: patch } } })));
  const loadAud = () => run(async () => { setAudMsg(null); setAud(await api<Audience>(`/admin/rji/audience/${encodeURIComponent(audPid)}`)); });
  const attachAud = () => run(async () => { const r = await api<{ matched: number; note: string }>(`/admin/rji/audience/${encodeURIComponent(audPid)}`, { method: 'POST', body: { numbers: audNums.split(/[\s,;]+/).map(x => x.trim()).filter(Boolean), consent: audConsent, attested: audAttest } }); setAudMsg(`Matched ${r.matched}. ${r.note}`); setAudNums(''); setAudAttest(false); await loadAud(); });
  const removeAud = () => run(async () => { await api(`/admin/rji/audience/${encodeURIComponent(audPid)}`, { method: 'DELETE' }); setAud(null); setAudMsg('Removed.'); });
  const draftPromo = () => run(async () => { const r = await api<{ id: string; rji: { title: string; text: string }; next: string }>('/admin/rji/desk/promotion-draft', { method: 'POST', body: { idea: idea.idea, brandId: idea.brandId, format: idea.format, states: idea.states.split(',').map(x => x.trim().toUpperCase()).filter(Boolean), skippable: idea.skippable, maxSec: idea.maxSec, mandatoryReason: idea.mandatoryReason, perUserDaily: 1 } }); setDrafted(`Draft ${r.id}: “${r.rji.title}”. ${r.next}`); });
  const saveInteg = (id: string, patch: Record<string, unknown>) => run(async () => setInteg(await api<Integ>(`/admin/rji/integrations/${id}`, { method: 'PUT', body: patch })));
  const saveAgent = (patch: Record<string, unknown>) => run(async () => { const v = await api<Omit<Agent, 'categories' | 'tones' | 'languages' | 'note'>>('/admin/rji/agent', { method: 'PUT', body: patch }); setAgent(a => a ? { ...a, ...v } : a); });
  const saveVision = (patch: Record<string, unknown>) => run(async () => setVision(await api<Vision>('/admin/rji/vision', { method: 'PUT', body: patch })));
  const saveSup = (patch: Record<string, unknown>) => run(async () => { const v = await api<Omit<SupportCfg, 'note'>>('/admin/rji/support', { method: 'PUT', body: patch }); setSup(x => x ? { ...x, ...v } : x); });
  const saveVoice = (patch: Record<string, unknown>) => run(async () => setVoice(await api<VoiceCfg>('/admin/rji/voice', { method: 'PUT', body: patch })));
  const saveModels = (patch: Record<string, unknown>) => run(async () => { setModels(await api<Models>('/admin/rji/models', { method: 'PUT', body: patch })); setHealth(await api<Health>('/admin/rji/models/health')); });
  return <>
    <Card title="RAJI" extra={ov ? <Pill tone={ov.on ? 'mint' : 'gray'}>{ov.on ? 'on' : 'off'}</Pill> : null}>
      <p className="muted">The assistant inside LoopVib. A Free plan you control, paid tiers as a separate subscription, every engine behind its own switch. The main ones are on Overview; every RAJI switch is in the Switch desk, under RAJI.</p>
      <div><div className="tabs" role="group" aria-label="RAJI pages" style={{ flexWrap: 'wrap' }}>{TAB_GROUPS.map(([g, ts]) => <button key={g} className={ts.includes(tab) ? 'on' : ''} aria-pressed={ts.includes(tab)} onClick={() => { if (!ts.includes(tab)) open(ts[0]); }}>{g}</button>)}</div></div>
      <div className="tabs" style={{ marginTop: 10, flexWrap: 'wrap' }}>{(TAB_GROUPS.find(([, ts]) => ts.includes(tab)) ?? TAB_GROUPS[0])[1].map(t => <button key={t} className={tab === t ? 'on' : ''} aria-pressed={tab === t} onClick={() => open(t)}>{t}</button>)}</div>
      {msg ? <p className="small" role="status">{msg}</p> : null}
    </Card>
    {tab === 'Overview' && (ov ? <>
      <RjiEmergencyCard state={ov.emergency} onChange={load} />
      <div className="kpis"><Kpi label="People with RAJI settings" value={String(ov.people.withSettings)} /><Kpi label="Active today" value={String(ov.people.activeToday)} /><Kpi label="Requests today" value={String(ov.requestsToday)} /><Kpi label="Actions today (medium/high risk)" value={String(ov.actionsToday)} /></div>
      <Card title="Engines" extra={ov.stopped ? <Pill tone="coral">AI emergency stop is ON</Pill> : null}>
        <table className="tbl"><tbody>{ENGINES.map(([k, n]) => <tr key={k}><td>{n}</td><td style={{ textAlign: 'right' }}><Toggle label={`${n}: turn ${isOn(k) ? 'off' : 'on'}`} on={isOn(k)} disabled={busy} onClick={() => void turn(k, n)} /></td></tr>)}</tbody></table>
        <p className="note">For everyone. Each change asks for a reason and is kept in the history; some wait for a second person. An engine works only while RAJI itself is on.</p>
      </Card>
      <Card title="New parts">
        <table className="tbl"><tbody>{NEW_PARTS.map(([k, n]) => <tr key={k}><td>{n}</td><td style={{ textAlign: 'right' }}><Toggle label={`${n}: turn ${isOn(k) ? 'off' : 'on'}`} on={isOn(k)} disabled={busy} onClick={() => void turn(k, n)} /></td></tr>)}</tbody></table>
        <p className="note">Who gets a part first (staff, named people, an area or a share) is set in the Switch desk, as for every switch.</p>
      </Card>
      <RajiYesCard />
      <Card title="Paid RAJI plans, active now"><table className="tbl"><tbody>{Object.entries(ov.people.paidByTier).map(([t, n]) => <tr key={t}><td>{ov.plans[t]?.name ?? t}</td><td>{n}</td></tr>)}</tbody></table></Card>
    </> : <Card title="Overview"><p className="muted">{msg ?? 'Loading…'}</p></Card>)}
    {tab === 'Entitlements' && ent && <Card title="Feature × tier">
      <p className="muted">A value is off, basic, advanced, or a number of uses a day. The Free core (locked) can be limited but not turned off here; price the Free plan or switch it off on the Plans tab.</p>
      <table className="tbl"><thead><tr><th>Feature</th><th>Engine</th><th>Risk</th>{ent.tiers.map(t => <th key={t}>{t}</th>)}</tr></thead><tbody>
        {Object.entries(ent.catalogue).map(([fid, c]) => <tr key={fid}><td>{c.name}{c.lockedFree ? <> <Pill tone="mint">free core</Pill></> : null}</td><td className="muted">{c.engine}</td><td>{c.risk}</td>
          {ent.tiers.map(t => <td key={t}><input className="narrow" aria-label={`${c.name} ${t}`} defaultValue={String(ent.values[fid][t])} disabled={busy} onBlur={e => e.target.value !== String(ent.values[fid][t]) && setEntValue(fid, t, e.target.value.trim())} /></td>)}</tr>)}
      </tbody></table></Card>}
    {tab === 'Plans' && !fin && <Card title="Plans and prices"><p className="muted">Needs the finance permission. Ask a finance staff member to change plans, prices or trials.</p></Card>}
    {tab === 'Plans' && plans && <Card title="Plans and prices (minor units are shown as rupees)">
      <p className="muted">Nothing renews by itself (India pricing rule): the person pays each period. Payments stay sandbox-only until the owner approves live spend.</p>
      <table className="tbl"><thead><tr><th>Tier</th><th>Name</th><th>Monthly</th><th>3 months</th><th>Yearly</th><th>Trial days</th><th>On</th></tr></thead><tbody>
        {Object.entries(plans).map(([t, p]) => <tr key={t}><td>{t}</td><td><input aria-label={`${t} name`} defaultValue={p.name} disabled={busy} onBlur={e => e.target.value !== p.name && savePlan(t, { name: e.target.value })} /></td>
          <td>{<input className="narrow" aria-label={`${t} monthly price`} defaultValue={p.month / 100} disabled={busy} onBlur={e => Number(e.target.value) * 100 !== p.month && savePlan(t, { month: Math.round(Number(e.target.value) * 100) })} />}</td>
          <td>{<input className="narrow" aria-label={`${t} price for 3 months`} placeholder="Not sold" defaultValue={p.quarter ? p.quarter / 100 : ''} disabled={busy} onBlur={e => { const n = Math.round(Number(e.target.value) * 100); if (Number.isFinite(n) && n >= 0 && n !== p.quarter) void savePlan(t, { quarter: n }); }} />}</td>
          <td>{<input className="narrow" aria-label={`${t} yearly price`} defaultValue={p.year / 100} disabled={busy} onBlur={e => Number(e.target.value) * 100 !== p.year && savePlan(t, { year: Math.round(Number(e.target.value) * 100) })} />}</td>
          <td><input className="narrow" aria-label={`${t} trial days`} defaultValue={p.trialDays} disabled={busy || t === 'free'} onBlur={e => Number(e.target.value) !== p.trialDays && savePlan(t, { trialDays: Number(e.target.value) })} /></td>
          <td>{<Toggle on={p.on} label={`${t} on`} disabled={busy} onClick={() => savePlan(t, { on: !p.on })} />}{p.saved === false && p.on && p.month > 0 ? <><br /><button className="btn sm ghost" disabled={busy} onClick={() => savePlan(t, { month: p.month, year: p.year })}>Keep these prices</button></> : null}</td></tr>)}
      </tbody></table>
      {Object.values(plans).some(p => p.saved === false && p.on && p.month > 0) ? <p className="small">A row with “Keep these prices” still shows our sample prices, so Payments says “Price missing” for RAJI plans. Keep them or type your own. With payments on, a kept price can be bought at once.</p> : null}
      <p className="small">A price for 3 months is sold while Plans by month, 3 months or year is on. A LoopVib plan can have RAJI in it: tick RAJI Plus, Pro or Business among what the plan opens (Payments, Plans). Current prices: {Object.entries(plans).filter(([, p]) => p.month).map(([, p]) => `${p.name} ${rupees(p.month)}/month`).join(' · ')}.</p>
    </Card>}
    {tab === 'Plans' && fin && <RjiPrices />}
    {tab === 'Plans' && <RjiLimits />}
    {tab === 'Person' && <Card title="One person">
      <div className="row"><PersonBox aria-label="user id" placeholder="Name, @name or ID" value={uid} onChange={e => setUid(e.target.value)} /><button className="btn" disabled={busy || !uid.trim()} onClick={findPerson}>Open</button></div>
      {person && <>
        <p><b>{person.user.handle}</b> · tier now: <Pill tone="violet">{person.tier}</Pill>{person.admin.suspended ? <> <Pill tone="coral">suspended</Pill></> : null}</p>
        <table className="tbl"><tbody>
          <tr><td>Grant a tier</td><td>{['free', 'plus', 'pro', 'business', 'enterprise'].map(t => <button key={t} className={'chip' + (person.admin.tier === t ? ' on' : '')} disabled={busy} onClick={() => setPerson_({ tier: t, until: null })}>{codeWord(t)}</button>)}<button className="chip" disabled={busy} onClick={() => setPerson_({ clearTier: true })}>clear</button></td></tr>
          <tr><td>Grant for 7 days</td><td><button className="btn" disabled={busy} onClick={() => setPerson_({ tier: 'pro', until: Date.now() + 7 * 86_400_000 })}>Pro for 7 days</button></td></tr>
          <tr><td>Daily chat limit</td><td><input className="narrow" aria-label="chat limit" defaultValue={person.admin.limits?.chat ?? ''} disabled={busy} onBlur={e => e.target.value && setPerson_({ limits: { ...(person.admin.limits ?? {}), chat: Number(e.target.value) } })} /></td></tr>
          <tr><td>Suspend RAJI for this person</td><td><Toggle on={!!person.admin.suspended} danger label="suspend" disabled={busy} onClick={() => setPerson_({ suspended: !person.admin.suspended })} /></td></tr>
          <tr><td>Usage today</td><td className="muted">{Object.entries(person.usageToday).map(([k, n]) => `${k} ${n}`).join(' · ') || 'none'}</td></tr>
          <tr><td>Off for this person</td><td className="muted">{(person.admin.off ?? []).join(', ') || 'nothing'} (the Free plan's core cannot be taken from one person)</td></tr>
        </tbody></table></>}
    </Card>}
    {tab === 'Overview' && <RajiFacts />}
    {tab === 'Overview' && <RajiPlaces />}
    {tab === 'Overview' && <RajiLabelCard />}
    {tab === 'Overview' && <RajiCrewCard />}
    {tab === 'Models' && <PaidAiCard />}
    {tab === 'Models' && <RjiModelRollbackCard onDone={() => run(async () => setModels(await api<Models>('/admin/rji/models')))} />}
    {tab === 'Models' && models && <Card title="Models" extra={health ? <Pill tone={health.reachable ? (health.hasModel ? 'mint' : 'amber') : 'coral'}>{health.reachable ? (health.hasModel ? 'server model ready' : 'server up, model missing') : 'server model unreachable'}</Pill> : null}>
      <p className="muted">Order: the LoopVib server model (free open models) → rules. Paid and outside AI is closed. A model on the phone itself is set below; phones can run it only from an app version that includes the engine.</p>
      <table className="tbl"><tbody>
        <tr><td>Server model on</td><td><Toggle on={models.serverOn} label="server on" disabled={busy} onClick={() => saveModels({ serverOn: !models.serverOn })} /></td></tr>
        <tr><td>Model server</td><td><select aria-label="model server" value={(models.servers ?? []).includes(models.serverUrl) ? models.serverUrl : ''} disabled={busy} onChange={e => e.target.value && saveModels({ serverUrl: e.target.value })}>
          {(models.servers ?? []).includes(models.serverUrl) ? null : <option value="">Not on the list, not used: {models.serverUrl}</option>}{(models.servers ?? []).map(x => <option key={x} value={x}>{codeWord(x)}</option>)}</select> <span className="muted">Only our own servers. A new one is added on the server (RJI_MODEL_SERVERS), not here.</span></td></tr>
        <tr><td>Server model</td><td><input aria-label="server model" defaultValue={models.serverModel} disabled={busy} onBlur={e => e.target.value !== models.serverModel && saveModels({ serverModel: e.target.value })} /> <span className="muted">{health?.models.length ? '' : 'no models pulled yet'}</span></td></tr>
        {(health?.models ?? []).map(m => { const off = (models.disabledModels ?? []).includes(m); return <tr key={m}><td>Installed: {m} {m === models.serverModel ? <Pill tone="mint">in use</Pill> : null}</td>
          <td><Toggle on={!off} label={`${m} enabled`} disabled={busy} onClick={() => saveModels({ disabledModels: off ? (models.disabledModels ?? []).filter(x => x !== m) : [...(models.disabledModels ?? []), m] })} />{' '}
            <button className="btn sm" disabled={busy || off || m === models.serverModel} onClick={() => saveModels({ serverModel: m })}>Use this model</button>{off && m === models.serverModel ? <span className="muted"> disabled: RAJI answers by rules until you enable it or pick another</span> : null}</td></tr>; })}
        <tr><td>External provider on</td><td><Toggle on={models.externalOn} label="external on" disabled={busy || !models.paidOpen} onClick={() => saveModels({ externalOn: !models.externalOn })} /> {models.paidOpen ? <span className="muted">{health?.external?.configured ? 'Plugs → AI key is set' : 'no key in Plugs → AI; nothing is called'}</span> : <Pill tone="mint">closed: no paid or outside AI is ever called</Pill>}</td></tr>
        <tr><td>Server uses a day, by tier</td><td>{Object.entries(models.serverPerDay).map(([t, n]) => <span key={t}>{t} <input className="narrow" aria-label={`${t} server uses`} defaultValue={n} disabled={busy} onBlur={e => Number(e.target.value) !== n && saveModels({ serverPerDay: { [t]: Number(e.target.value) } })} /> </span>)}</td></tr>
        <tr><td>Timeout (s) · max tokens</td><td><input className="narrow" aria-label="timeout" defaultValue={models.timeoutSec} disabled={busy} onBlur={e => Number(e.target.value) !== models.timeoutSec && saveModels({ timeoutSec: Number(e.target.value) })} /> <input className="narrow" aria-label="max tokens" defaultValue={models.maxTokens} disabled={busy} onBlur={e => Number(e.target.value) !== models.maxTokens && saveModels({ maxTokens: Number(e.target.value) })} /></td></tr>
        <tr><td>Model on the phone (free, offline; each person chooses to download it)</td><td><Toggle on={models.phoneOn} label="phone model on" disabled={busy} onClick={() => saveModels({ phoneOn: !models.phoneOn })} /> <span className="muted">Needs the file address, size and SHA-256 first.</span></td></tr>
        <tr><td>Phone model name · file address (https, .gguf)</td><td><input aria-label="phone model name" defaultValue={models.phoneModelName} disabled={busy} onBlur={e => e.target.value !== models.phoneModelName && saveModels({ phoneModelName: e.target.value })} /> <input aria-label="phone model url" style={{ width: '50%' }} defaultValue={models.phoneModelUrl} disabled={busy} onBlur={e => e.target.value !== models.phoneModelUrl && saveModels({ phoneModelUrl: e.target.value.trim() })} /></td></tr>
        <tr><td>Size (MB) · SHA-256 of the file · least RAM (GB)</td><td><input className="narrow" aria-label="phone model mb" defaultValue={models.phoneModelMb} disabled={busy} onBlur={e => Number(e.target.value) !== models.phoneModelMb && saveModels({ phoneModelMb: Number(e.target.value) })} /> <input aria-label="phone model sha256" maxLength={64} defaultValue={models.phoneModelSha256} disabled={busy} onBlur={e => e.target.value !== models.phoneModelSha256 && saveModels({ phoneModelSha256: e.target.value.trim().toLowerCase() })} /> <input className="narrow" aria-label="phone min ram" defaultValue={models.phoneMinRamGb} disabled={busy} onBlur={e => Number(e.target.value) !== models.phoneMinRamGb && saveModels({ phoneMinRamGb: Number(e.target.value) })} /></td></tr>
        <tr><td>Download over Wi-Fi only</td><td><Toggle on={models.phoneWifiOnly} label="wifi only" disabled={busy} onClick={() => saveModels({ phoneWifiOnly: !models.phoneWifiOnly })} /></td></tr>
      </tbody></table>
    </Card>}
    {tab === 'Voice' && <RajiExtra />}
    {tab === 'Voice' && <RajiSourcesCard />}
    {tab === 'Models' && models && <RjiGatewayCard installed={health?.models ?? []} />}
    {tab === 'Models' && <><RajiTopicCard /><RajiFairCard /><RajiTextsCard /><RajiOthersCard others={models?.others} /></>}
    {tab === 'Voice' && voice && <Card title="Voice and languages" extra={<Pill tone={voice.listen ? 'mint' : 'amber'}>{voice.listen ? 'listening works on this server' : 'no listening program on this server: typing only'}</Pill>}>
      <p className="muted">{voice.note} Indian languages first: the language spoken or written is detected (Hinglish too) when the rjiLangDetect switch and the person's own auto-detect are on; the reply comes in that language, with ₹, lakh and crore.</p>
      <table className="tbl"><tbody>
        <tr><td>Longest clip (s)</td><td><input className="narrow" aria-label="max clip seconds" defaultValue={voice.maxClipSec} disabled={busy} onBlur={e => Number(e.target.value) !== voice.maxClipSec && saveVoice({ maxClipSec: Number(e.target.value) })} /></td></tr>
        <tr><td>Phone's own voice may read replies</td><td><Toggle on={voice.deviceSpeech} label="device speech" disabled={busy} onClick={() => saveVoice({ deviceSpeech: !voice.deviceSpeech })} /> <span className="muted">Server voices installed: {voice.serverVoices.length ? voice.serverVoices.join(', ') : 'none'}</span></td></tr>
        <tr><td>“Hello RAJI” word files reach the phone</td><td className="row" style={{ gap: 10, flexWrap: 'wrap' }}>{(() => { const f = { quiet: true, cellular: false, userButton: true, ...(voice.wakeFetch ?? {}) }; return <>
          <Toggle on={f.quiet} label="quietly on Wi-Fi while charging" disabled={busy} onClick={() => saveVoice({ wakeFetch: { ...f, quiet: !f.quiet } })} />
          <Toggle on={f.cellular} label="mobile data allowed too" disabled={busy} onClick={() => saveVoice({ wakeFetch: { ...f, cellular: !f.cellular } })} />
          <Toggle on={f.userButton} label="“Set up now” row in the person's settings" disabled={busy} onClick={() => saveVoice({ wakeFetch: { ...f, userButton: !f.userButton } })} />
          <span className="muted">Owner 15 Dec: both ways, each on/off here. People never see file or model names.</span></>; })()}</td></tr>
        <tr><td>“Hello RAJI” word files</td><td>
          <div className="muted">{voice.wakeModel?.files?.length ? `In use: version ${voice.wakeModel.version}, ${voice.wakeModel.files.length} files.` : 'None yet: RAJI cannot be woken by its name with the screen off.'} Paste the list made by scripts/wake_files.py and leave the box. Phones check every file before use.</div>
          <textarea key={voice.wakeModel?.version ?? ''} aria-label="wake word files" rows={3} style={{ width: '100%' }} placeholder={'{"version": "…", "files": […]}'} disabled={busy} onBlur={e => { const t = e.target.value.trim(); if (!t) return; let m: unknown; try { m = JSON.parse(t); } catch { m = null; } if (m && typeof m === 'object' && Array.isArray((m as { files?: unknown }).files)) saveVoice({ wakeModel: m }); else e.target.setCustomValidity('This is not a list from scripts/wake_files.py'), e.target.reportValidity(); }} onChange={e => e.target.setCustomValidity('')} />
          {voice.wakeModel?.files?.length ? <button className="btn ghost" disabled={busy} onClick={() => saveVoice({ wakeModel: { version: '', files: [] } })}>Take the files away</button> : null}</td></tr>
        <tr><td>Languages offered</td><td className="row" style={{ gap: 6, flexWrap: 'wrap' }}>{voice.all.map(l => { const on = voice.languages.includes(l.code); return <button key={l.code} className={'chip' + (on ? ' on' : '')} disabled={busy || l.code === 'en'} onClick={() => saveVoice({ languages: on ? voice.languages.filter(x => x !== l.code) : [...voice.languages, l.code] })}>{l.name} · {l.native}</button>; })}</td></tr>
        <tr><td>Disclosure (always spoken first to somebody else)</td><td>{Object.entries(voice.disclosure).map(([c, t]) => <div key={c} className="muted">{c}: {t}</div>)}</td></tr>
      </tbody></table>
    </Card>}
    {tab === 'Voice' && <RjiLanguagesCard />}
    {tab === 'Integrations' && <RajiSitesCard />}
    {tab === 'Integrations' && integ && <Card title="Integrations: what RAJI may read and reply to">
      <p className="muted">{integ.note} A person can connect only an integration that is available and configured; the others show as unavailable in the app, with this note.</p>
      <table className="tbl"><thead><tr><th>Integration</th><th>Available</th><th>Configured</th><th>Note shown to people</th></tr></thead><tbody>
        {integ.items.map(i => <tr key={i.id}><td>{i.name}</td><td><Toggle on={i.available} label={`${i.name} available`} disabled={busy || i.id.startsWith('vibeloop')} onClick={() => saveInteg(i.id, { available: !i.available })} /></td>
          <td><Pill tone={i.configured ? 'mint' : 'amber'}>{i.configured ? 'keys on server' : 'no provider keys'}</Pill></td>
          <td><input aria-label={`${i.name} note`} defaultValue={i.note} disabled={busy} onBlur={e => e.target.value !== i.note && saveInteg(i.id, { note: e.target.value })} /></td></tr>)}
      </tbody></table>
    </Card>}
    {tab === 'Shield' && <FamilyShieldCard />}
    {tab === 'Shield' && shield && <Card title="RAJI Shield: scam, phishing and threat checks" extra={shieldOv ? <Pill tone={shieldOv.openAdminAlerts ? 'amber' : 'mint'}>{shieldOv.openAdminAlerts} open alerts</Pill> : null}>
      <p className="muted">{shield.limits}</p>
      <table className="tbl"><tbody>
        <tr><td>Admin gets an alert from level</td><td className="row" style={{ gap: 6 }}>{(['caution', 'warning', 'danger'] as const).map(l => <button key={l} className={'chip' + (shield.adminAlertLevel === l ? ' on' : '')} disabled={busy} onClick={() => saveShield({ adminAlertLevel: l })}>{codeWord(l)}</button>)}</td></tr>
        <tr><td>People get a notification (warning and danger)</td><td><Toggle on={shield.notifyUsers} label="notify people" disabled={busy} onClick={() => saveShield({ notifyUsers: !shield.notifyUsers })} /></td></tr>
        {(['chat', 'call', 'video', 'link', 'file'] as ShieldKind[]).map(k => <tr key={k}><td>{({ chat: 'Likely spam label on chats', call: 'Likely spam on incoming calls', video: 'Likely spam label on videos', link: 'Warning before a bad link or page opens', file: 'Warning before an APK or risky file opens' })[k]}</td><td><Toggle on={shield.kinds?.[k] !== false} label={k} disabled={busy} onClick={() => saveShield({ kinds: { [k]: shield.kinds?.[k] === false } })} /></td></tr>)}
        <tr><td>Extra words to watch (comma separated)</td><td><input aria-label="extra keywords" defaultValue={shield.extraKeywords.join(', ')} disabled={busy} onBlur={e => saveShield({ extraKeywords: e.target.value.split(',').map(x => x.trim()).filter(Boolean) })} /></td></tr>
        <tr><td>Keep a person's flags (days)</td><td><input className="narrow" aria-label="keep days" defaultValue={shield.keepDays} disabled={busy} onBlur={e => Number(e.target.value) !== shield.keepDays && saveShield({ keepDays: Number(e.target.value) })} /></td></tr>
        <tr><td>Patterns</td><td className="muted">{shield.patterns.join(', ')}</td></tr>
      </tbody></table>
      {shieldOv && <>
        <h4>Last {shieldOv.days} days, counts only</h4>
        <div className="row" style={{ gap: 12, flexWrap: 'wrap' }}><Kpi label="Flags" value={String(shieldOv.flags)} />{Object.entries(shieldOv.byLevel).map(([l, n]) => <Kpi key={l} label={l} value={String(n)} />)}</div>
        <table className="tbl"><thead><tr><th>Category</th><th>Flags</th></tr></thead><tbody>{Object.entries(shieldOv.byCategory).map(([c, n]) => <tr key={c}><td>{c}</td><td>{n}</td></tr>)}</tbody></table>
        <table className="tbl"><thead><tr><th>Sender's State (profile)</th><th>Flags</th></tr></thead><tbody>{Object.entries(shieldOv.byState).map(([st, n]) => <tr key={st}><td>{st}</td><td>{n}</td></tr>)}</tbody></table>
        <p className="muted">{shieldOv.note}</p></>}
      <h4>Take me there</h4>
      <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>{shield.takeMeThere.map(l => <a key={l.page} className="chip" href={'#' + l.page}>{l.label}</a>)}</div>
    </Card>}
    {tab === 'Admin desk' && <MorningNote />}
    {tab === 'Admin desk' && <RajiHelpers />}
    {tab === 'Admin desk' && <LiftAsk />}
    {tab === 'Admin desk' && (desk ? <>
      <Card title="RAJI for admin: what waits for your click" extra={<Pill tone="gray">read-only</Pill>}>
        <table className="tbl"><tbody>{desk.queues.map(q => <tr key={q.what}><td>{q.what}</td><td><b>{q.n}</b></td><td><a className="chip" href={'#' + q.page}>Take me there</a></td></tr>)}</tbody></table>
        <p className="muted">{desk.rules.join(' ')}</p>
      </Card>
      {desk.ahead && <Card title="RAJI looks ahead" extra={<Pill tone="gray">read-only</Pill>}>
        {desk.ahead.length ? <table className="tbl"><tbody>{desk.ahead.map(x => <tr key={x.text}><td><b>{x.text}</b><p className="muted" style={{ margin: 0 }}>{x.why}</p></td><td><a className="chip" href={'#' + x.page}>Take me there</a></td></tr>)}</tbody></table>
          : <p className="muted">Nothing unusual is coming. No plan ends in the next 7 days.</p>}
      </Card>}
      <Card title="Your promotions (free, to everyone or by State / district), measured by the server">
        <div className="kpis">{Object.entries(desk.numbers.promotions.today as Record<string, number>).map(([k, v]) => <Kpi key={k} label={`${k} today`} value={String(v)} />)}<Kpi label="Live" value={String(desk.numbers.promotions.live)} /><Kpi label="People reached, 7 days" value={String(desk.numbers.promotions.week.peopleReached)} /></div>
        {desk.numbers.paidAds && <p className="muted">Paid network: {desk.numbers.paidAds.active} active, {desk.numbers.paidAds.pendingReview} in review, ₹{(desk.numbers.paidAds.spentPaise / 100).toLocaleString('en-IN')} verified spend. {desk.numbers.paidAds.note}</p>}
        {desk.numbers.leads && <p className="muted">Lead responses, 7 days: {desk.numbers.leads.week}</p>}
        <h4>RAJI suggests (you decide)</h4><ul>{desk.suggestions.map(s => <li key={s}>{s}</li>)}</ul>
        {desk.summary && <p className="muted"><b>{desk.summary.model}:</b> {desk.summary.text} <i>{desk.summary.note}</i></p>}
        {writing && !desk.summary && <p className="muted" role="status">RAJI is writing a short summary…</p>}
      </Card>
      <Card title="Draft a promotion with RAJI (goes to the Promotion Centre as a draft; a second person approves)">
        <input aria-label="idea" placeholder="What to tell people (RAJI writes the title and text)" value={idea.idea} onChange={e => setIdea({ ...idea, idea: e.target.value })} />
        <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
          <input aria-label="brand id" placeholder="Brand id (Promotion Centre → Brands)" value={idea.brandId} onChange={e => setIdea({ ...idea, brandId: e.target.value })} />
          <select aria-label="format" value={idea.format} onChange={e => setIdea({ ...idea, format: e.target.value })}>{['card', 'image', 'video', 'banner', 'text', 'fullscreen'].map(f => <option key={f} value={f}>{codeWord(f)}</option>)}</select>
          <input aria-label="states" placeholder="States, e.g. TN, KA (empty = everyone)" value={idea.states} onChange={e => setIdea({ ...idea, states: e.target.value })} />
          <Toggle on={idea.skippable} label="skippable" disabled={busy} onClick={() => setIdea({ ...idea, skippable: !idea.skippable })} />
          {!idea.skippable && <><input className="narrow" aria-label="max seconds" placeholder="sec ≤ 6" value={idea.maxSec || ''} onChange={e => setIdea({ ...idea, maxSec: Number(e.target.value) || 0 })} /><input aria-label="reason" placeholder="Why people cannot skip it" value={idea.mandatoryReason} onChange={e => setIdea({ ...idea, mandatoryReason: e.target.value })} /></>}
        </div>
        <button className="btn sm" disabled={busy || idea.idea.length < 8 || !idea.brandId} onClick={draftPromo}>Draft it</button>
        {drafted && <p className="muted">{drafted}</p>}
      </Card>
      <Card title="RAJI sections (on/off is in All switches)"><table className="tbl"><tbody>{desk.sections.map(s => <tr key={s.key}><td>{s.name}</td><td><Pill tone={s.on ? 'mint' : 'gray'}>{s.on ? 'on' : 'off'}</Pill></td><td><a className="chip" href={'#' + s.page}>Take me there</a></td></tr>)}</tbody></table>
        <div className="row" style={{ gap: 6, flexWrap: 'wrap', marginTop: 8 }}>{desk.takeMeThere.map(l => <a key={l.page} className="chip" href={'#' + l.page}>{l.label}</a>)}</div></Card>
    </> : <Card title="RAJI for admin"><p className="muted">{deskErr ?? 'Loading…'}</p></Card>)}
    {tab === 'Studio' && <RajiPicturesCard />}
    {tab === 'Studio' && <RajiSeriesCard />}
    {tab === 'Studio' && <PictureStyleCard />}
    {tab === 'Studio' && <MyAvatarCard />}
    {tab === 'Studio' && studio && <Card title="Avatar video Studio: lip-sync and voice-clone engines">
      <p className="muted">Clips use the person's own photo and our own server voice by default. Voice clone turns on only after its files are on the server (deploy/rji-engines/install.sh) and you register the paths below. A switch is refused until the files are really present and the licence allows business use. Every clip keeps its AI-made label, and a person is asked for fresh consent before their voice is cloned.</p>
      <table className="tbl"><tbody>
        <tr><td>Max clip length (seconds)</td><td><input className="narrow" aria-label="max seconds" defaultValue={studio.maxSec} disabled={busy} onBlur={e => Number(e.target.value) !== studio.maxSec && saveStudio({ maxSec: Number(e.target.value) })} /></td></tr>
        <tr><td>Renderer</td><td>{studio.renderer}{studio.piper ? ' · server voice installed' : ' · no server voice'}</td></tr>
      </tbody></table>
      <h4>Licences</h4>
      <table className="tbl"><thead><tr><th>Program</th><th>Licence</th><th>Business use</th><th>Read at</th></tr></thead><tbody>
        {Object.entries(studio.licences ?? {}).map(([id, l]) => <tr key={id}><td>{l.program}</td><td>{l.licence}<div className="small muted">{l.note}</div>{l.instead ? <div className="small muted">{l.instead}</div> : null}</td><td><Pill tone={l.business === true ? 'mint' : 'coral'}>{l.business === true ? 'yes' : l.business === false ? 'no' : 'not settled'}</Pill></td><td className="small muted">{l.source}</td></tr>)}
      </tbody></table>
      <h4>Reading voices on this server</h4>
      {studio.voiceFiles?.length ? <table className="tbl"><thead><tr><th>File</th><th>Made from</th><th>Licence</th><th>Now</th></tr></thead><tbody>
        {studio.voiceFiles.map(v => <tr key={v.file}><td>{v.file}</td><td>{v.set || 'not known'}</td><td>{v.licence || 'not known'}</td><td><Pill tone={!v.used ? 'coral' : v.says ? 'amber' : 'mint'}>{!v.used ? 'refused' : v.says ? 'look closer' : 'used'}</Pill>{v.says ? <div className="small muted">{v.says}</div> : null}</td></tr>)}
      </tbody></table> : <p className="muted">No voice files are on this server. The phone's own voice reads instead.</p>}
      <h4>Lip-sync engine</h4>
      <p className="muted">Status: {studio.engines.lipSync}</p>
      <table className="tbl"><tbody>
        <tr><td>Binary path</td><td><input aria-label="lipsync bin" defaultValue={studio.enginePaths.lipSync?.bin ?? ''} disabled={busy} onBlur={e => e.target.value && e.target.value !== (studio.enginePaths.lipSync?.bin ?? '') && saveStudio({ lipSyncEngine: { bin: e.target.value, model: studio.enginePaths.lipSync?.model ?? '' } })} /></td></tr>
        <tr><td>Model path</td><td><input aria-label="lipsync model" defaultValue={studio.enginePaths.lipSync?.model ?? ''} disabled={busy} onBlur={e => e.target.value && e.target.value !== (studio.enginePaths.lipSync?.model ?? '') && saveStudio({ lipSyncEngine: { bin: studio.enginePaths.lipSync?.bin ?? '', model: e.target.value } })} /></td></tr>
        <tr><td>Lip-sync ON</td><td><Toggle on={studio.lipSync && studio.licences?.lipSync?.business === true} label="lipSync" disabled={busy || studio.licences?.lipSync?.business !== true} onClick={() => saveStudio({ lipSync: !studio.lipSync })} /></td></tr>
      </tbody></table>
      <h4>Voice-clone engine (OpenVoice class)</h4>
      <p className="muted">Status: {studio.engines.voiceClone}</p>
      <table className="tbl"><tbody>
        <tr><td>Binary path</td><td><input aria-label="voiceclone bin" defaultValue={studio.enginePaths.voiceClone?.bin ?? ''} disabled={busy} onBlur={e => e.target.value && e.target.value !== (studio.enginePaths.voiceClone?.bin ?? '') && saveStudio({ voiceCloneEngine: { bin: e.target.value, model: studio.enginePaths.voiceClone?.model ?? '' } })} /></td></tr>
        <tr><td>Model path</td><td><input aria-label="voiceclone model" defaultValue={studio.enginePaths.voiceClone?.model ?? ''} disabled={busy} onBlur={e => e.target.value && e.target.value !== (studio.enginePaths.voiceClone?.model ?? '') && saveStudio({ voiceCloneEngine: { bin: studio.enginePaths.voiceClone?.bin ?? '', model: e.target.value } })} /></td></tr>
        <tr><td>Voice clone ON</td><td><Toggle on={studio.voiceClone} label="voiceClone" disabled={busy} onClick={() => saveStudio({ voiceClone: !studio.voiceClone })} /></td></tr>
      </tbody></table>
      <h4>Text-to-video engine (open model, off until installed)</h4>
      <p className="muted">Status: {studio.engines.textToVideo}. Clips carry the AI-made mark and go through the media check. No model is downloaded from here.</p>
      <table className="tbl"><tbody>
        <tr><td>Binary path</td><td><input aria-label="t2v bin" defaultValue={studio.enginePaths.textToVideo?.bin ?? ''} disabled={busy} onBlur={e => e.target.value && e.target.value !== (studio.enginePaths.textToVideo?.bin ?? '') && saveStudio({ textToVideoEngine: { bin: e.target.value, model: studio.enginePaths.textToVideo?.model ?? '' } })} /></td></tr>
        <tr><td>Model path</td><td><input aria-label="t2v model" defaultValue={studio.enginePaths.textToVideo?.model ?? ''} disabled={busy} onBlur={e => e.target.value && e.target.value !== (studio.enginePaths.textToVideo?.model ?? '') && saveStudio({ textToVideoEngine: { bin: studio.enginePaths.textToVideo?.bin ?? '', model: e.target.value } })} /></td></tr>
        <tr><td>Longest clip (seconds)</td><td><input aria-label="t2v seconds" type="number" min={2} max={30} defaultValue={studio.textVideoMaxSec ?? 6} disabled={busy} onBlur={e => Number(e.target.value) !== (studio.textVideoMaxSec ?? 6) && saveStudio({ textVideoMaxSec: Number(e.target.value) })} /></td></tr>
        <tr><td>Runs on</td><td><select aria-label="engine device" value={studio.device ?? 'cpu'} disabled={busy} onChange={e => saveStudio({ device: e.target.value })}><option value="cpu">CPU (no extra cost)</option><option value="gpu">GPU (only if the server has one)</option></select></td></tr>
        <tr><td>Text to video ON</td><td><Toggle on={studio.textToVideo === true} label="textToVideo" disabled={busy} onClick={() => saveStudio({ textToVideo: !studio.textToVideo })} /></td></tr>
      </tbody></table>
      <p className="muted">Jobs: {Object.entries(studio.jobs).map(([k, v]) => `${k} ${v}`).join(' · ')}</p>
    </Card>}
    {tab === 'Editor' && editor && <Card title={`RAJI editor catalogue: ${editor.count} categories, each an existing LoopVib tool`}>
      <p className="muted">{editor.note}</p>
      <table className="tbl"><thead><tr><th>Category</th><th>How</th><th>Tool · switch</th><th>Where</th><th>On</th><th>From tier</th></tr></thead><tbody>
        {Object.entries(editor.cats).map(([id, c]) => <tr key={id}><td>{c.name}{c.waiting && <Pill tone="amber">waiting for an engine</Pill>}</td><td>{c.how}</td><td className="muted">{c.tool} · {c.switch}</td><td className="muted">{c.where}</td>
          <td><Toggle on={c.on} label={id} disabled={busy} onClick={() => saveEditor(id, { on: !c.on })} /></td>
          <td><select aria-label={`${id} tier`} value={c.tier} disabled={busy} onChange={e => saveEditor(id, { tier: e.target.value })}>{editor.tiers.map(t => <option key={t} value={t}>{codeWord(t)}</option>)}</select></td></tr>)}
      </tbody></table>
    </Card>}
    {tab === 'Audience' && <Card title="Matched audience for your own promotions (mobile numbers)">
      <p className="muted">Show a promotion only to people whose numbers you upload, if enough of them match. Numbers are turned into the app's blind index and never stored or shown back; you see only a count. A promotion needs at least the floor of matched people, so it can never target one person. You confirm a lawful basis. It stays off until the owner has approved the data-protection reason.</p>
      <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}><input aria-label="promotion id" placeholder="Promotion id (Promotion Centre)" value={audPid} onChange={e => setAudPid(e.target.value)} /><button className="btn sm ghost" disabled={busy || !audPid} onClick={loadAud}>Load</button></div>
      {aud?.dpdpNote && <p className="muted" style={{ fontStyle: 'italic' }}>{aud.dpdpNote}</p>}
      {aud && (aud.has ? <p className="muted">Reaches {aud.matched} people · floor {aud.floor} · attested · basis: {aud.consent}</p> : <p className="muted">No matched audience on this promotion.</p>)}
      <textarea aria-label="numbers" placeholder="Phone numbers, one per line or comma separated" value={audNums} onChange={e => setAudNums(e.target.value)} />
      <input aria-label="consent" placeholder="Lawful basis / consent for holding these numbers" value={audConsent} onChange={e => setAudConsent(e.target.value)} />
      <label className="row" style={{ gap: 6, alignItems: 'flex-start' }}><input type="checkbox" aria-label="consent attestation" checked={audAttest} onChange={e => setAudAttest(e.target.checked)} /><span className="muted">I confirm every number's owner consented to hear from LoopVib and I can show that consent (DPDP).</span></label>
      <div className="row" style={{ gap: 6 }}><button className="btn sm" disabled={busy || !audPid || audNums.trim().length < 3 || audConsent.trim().length < 15 || !audAttest} onClick={attachAud}>Attach audience</button>
        {aud?.has && <button className="btn sm ghost" disabled={busy} onClick={removeAud}>Remove audience</button>}</div>
      {audMsg && <p className="muted">{audMsg}</p>}
    </Card>}
    {tab === 'Phone' && phone && <Card title="Phone actions: wake word, alarm, open app, call, message, UPI link">
      <p className="muted">{phone.note}</p>
      <table className="tbl"><tbody>
        <tr><td>Wake words (heard only while the RAJI screen is open)</td><td><input aria-label="wake words" defaultValue={phone.wakeWords.join(', ')} disabled={busy} onBlur={e => savePhone({ wakeWords: e.target.value.split(',').map(x => x.trim()).filter(Boolean) })} /></td></tr>
        {Object.entries(phone.actions).map(([k, on]) => <tr key={k}><td>{k}</td><td><Toggle on={on} label={k} disabled={busy} onClick={() => savePhone({ actions: { ...phone.actions, [k]: !on } })} /></td></tr>)}
        <tr><td>UPI link cap (₹; the UPI app asks the PIN, RAJI never pays)</td><td><input className="narrow" aria-label="upi cap" defaultValue={phone.upiMaxRupees} disabled={busy} onBlur={e => Number(e.target.value) !== phone.upiMaxRupees && savePhone({ upiMaxRupees: Number(e.target.value) })} /></td></tr>
        <tr><td>Emergency number for “SOS / bachao” (the dialler opens; the person presses call)</td><td><input className="narrow" aria-label="emergency number" defaultValue={phone.emergencyNumber} disabled={busy} onBlur={e => e.target.value !== phone.emergencyNumber && savePhone({ emergencyNumber: e.target.value.trim() })} /></td></tr>
        <tr><td>Call voice server (RAJI speaking inside a call; switch rjiCallVoice + the person's own yes)</td><td><input aria-label="call voice server" style={{ width: '100%' }} placeholder="https://…" defaultValue={phone.callBridgeUrl ?? ''} disabled={busy} onBlur={e => e.target.value.trim() !== (phone.callBridgeUrl ?? '') && savePhone({ callBridgeUrl: e.target.value.trim() })} />
          <div className="muted">{phone.callBridge?.set ? `Set (${phone.callBridge.from === 'admin' ? 'typed here' : 'on the server'}).` : phone.callBridge?.waits ?? ''}</div></td></tr>
      </tbody></table>
      <h4>App links the person may open by voice</h4>
      <table className="tbl"><thead><tr><th>Say</th><th>Opens</th></tr></thead><tbody>{Object.entries(phone.apps).map(([k, v]) => <tr key={k}><td>{k}</td><td><input aria-label={`${k} link`} defaultValue={v} disabled={busy} onBlur={e => e.target.value !== v && savePhone({ apps: { ...phone.apps, [k]: e.target.value } })} /></td></tr>)}</tbody></table>
    </Card>}
    {tab === 'Super agent' && agent && <Card title="Super agent: one help desk, people and RAJI"> <SwitchHere k={'rjiSuperAgent'} />
      <p className="muted">{agent.note} Each person can also turn Help or Account checks off in their own RAJI settings; their OFF wins.</p>
      <table className="tbl"><tbody>
        <tr><td>Open a ticket by itself when a person is needed</td><td><Toggle on={agent.autoQueue} label="auto queue" disabled={busy} onClick={() => saveAgent({ autoQueue: !agent.autoQueue })} /></td></tr>
        <tr><td>Topics that always go to a person</td><td className="row" style={{ gap: 6, flexWrap: 'wrap' }}>{agent.categories.map(c => { const on = agent.humanOnly.includes(c); return <button key={c} className={'chip' + (on ? ' on' : '')} disabled={busy} onClick={() => saveAgent({ humanOnly: on ? agent.humanOnly.filter(x => x !== c) : [...agent.humanOnly, c] })}>{c}</button>; })}</td></tr>
        <tr><td>Reply tone (a model rewords; with no model the help text goes out unchanged)</td><td className="row" style={{ gap: 6 }}>{agent.tones.map(t => <button key={t} className={'chip' + (agent.tone === t ? ' on' : '')} disabled={busy} onClick={() => saveAgent({ tone: t })}>{codeWord(t)}</button>)}</td></tr>
        <tr><td>Languages (none chosen = all)</td><td className="row" style={{ gap: 6, flexWrap: 'wrap' }}>{agent.languages.map(l => { const on = agent.langs.includes(l); return <button key={l} className={'chip' + (on ? ' on' : '')} disabled={busy} onClick={() => saveAgent({ langs: on ? agent.langs.filter(x => x !== l) : [...agent.langs, l] })}>{l}</button>; })}</td></tr>
      </tbody></table>
      {sup ? <><h4>Help by RAJI</h4><table className="tbl"><tbody>
        <tr><td>RAJI may open a support ticket (off = it shows the contact lines)</td><td><Toggle on={sup.autoTicket} label="auto ticket" disabled={busy} onClick={() => saveSup({ autoTicket: !sup.autoTicket })} /></td></tr>
        <tr><td>RAJI answers a new support ticket first, from the help pages. It never answers about money or the words below, says it is automatic, and a person still reads every ticket</td><td><select aria-label="RAJI answers new tickets" value={sup.autoReply ?? 'off'} disabled={busy} onChange={e => saveSup({ autoReply: e.target.value })}><option value="off">Never</option><option value="closed">Only while support is closed</option><option value="always">Always</option></select></td></tr>
        <tr><td>Words that always go to a person (comma separated)</td><td><input aria-label="escalate words" style={{ width: '100%' }} defaultValue={sup.escalateWords.join(', ')} disabled={busy} onBlur={e => e.target.value !== sup.escalateWords.join(', ') && saveSup({ escalateWords: e.target.value.split(',').map(x => x.trim()).filter(Boolean) })} /></td></tr>
      </tbody></table></> : null}
      <h4>Saved replies (playbooks), sent word for word</h4>
      <table className="tbl"><thead><tr><th>Topic</th><th>Reply (empty = RAJI answers from the help pages)</th></tr></thead><tbody>{agent.categories.filter(c => !agent.humanOnly.includes(c)).map(c => <tr key={c}><td>{c}</td>
        <td><input aria-label={`${c} saved reply`} style={{ width: '100%' }} defaultValue={agent.playbooks[c] ?? ''} disabled={busy} onBlur={e => e.target.value !== (agent.playbooks[c] ?? '') && saveAgent({ playbooks: { ...agent.playbooks, [c]: e.target.value } })} /></td></tr>)}</tbody></table>
    </Card>}
    {tab === 'Vision' && vision && <Card title="Vision and media AI (15 features)"> <SwitchHere k={'rjiVision'} />
      <p className="muted">{vision.note}</p>
      <table className="tbl"><tbody>
        <tr><td>Runs on</td><td className="row" style={{ gap: 6 }}>{vision.devices.map(d => <button key={d} className={'chip' + (vision.device === d ? ' on' : '')} disabled={busy} onClick={() => saveVision({ device: d })}>{codeWord(d)}</button>)}</td></tr>
        <tr><td>Uses a day, all features together</td><td><input className="narrow" aria-label="vision uses a day" defaultValue={vision.perDayAll} disabled={busy} onBlur={e => Number(e.target.value) !== vision.perDayAll && saveVision({ perDayAll: Number(e.target.value) })} /></td></tr>
        <tr><td>Pictures one person can have described a day. RAJI names colours and counts faces; {vision.readsWords?.length ? `it reads words in: ${vision.readsWords.join(', ')}` : 'it reads no words, because the free reading program is not on this server'}</td><td><input className="narrow" aria-label="pictures described a day" defaultValue={vision.describePerDay} disabled={busy} onBlur={e => Number(e.target.value) !== vision.describePerDay && saveVision({ describePerDay: Number(e.target.value) })} /></td></tr>
      </tbody></table>
      <table className="tbl"><thead><tr><th>Feature</th><th>Needs</th><th>Now</th><th>On</th></tr></thead><tbody>{Object.entries(vision.catalogue).map(([key, f]) => <tr key={key}><td>{f.name}{f.where ? <div className="small muted">{f.where}</div> : null}</td><td>{f.switches ? 'a tool LoopVib has' : f.needs}</td>
        <td><Pill tone={f.status === 'ready' ? 'mint' : f.status === 'waiting_model' ? 'amber' : 'gray'}>{f.status === 'waiting_model' ? (f.switches ? 'waiting for its file' : 'waiting for a model') : f.status === 'off' && vision.features[key] === true ? 'its own switch is off' : f.status}</Pill>{f.waits ? <div className="small muted">{f.waits}</div> : null}{f.switches?.map(s => <SwitchHere key={s} k={s} />)}</td>
        <td><Toggle on={vision.features[key] === true} label={f.name} disabled={busy} onClick={() => saveVision({ features: { [key]: !(vision.features[key] === true) } })} /></td></tr>)}</tbody></table>
    </Card>}
    {tab === 'Outreach' && <><RjiOutreachCard /><RjiLeadsCard /></>}
    {tab === 'Insights' && <><RjiInsightsCard /><RjiLessonsCard /></>}
    {tab === 'Business' && <><RajiBusinessCard /><MessagePlansCard /><WinBackCard /><ShopVisitsCard /></>}
    {tab === 'Pets' && <PetCareCard />}
    {tab === 'Pets' && <PetDiet />}
  </>;
}

/** Catch me up, Talk to RAJI and the marketing helper (16 Dec): the admin's limits. The three switches are on the Switches page: rajiCatchUp, rajiTalk, rajiMarketing. */
type Extra = { folders: number; foldersBy: Record<string, number>; papersPerDay: number; screenPerDay: number; screenMinutes: number; catchPerDay: number; catchMin: number; talkMinutes: number; ideasPerDay: number; notAllowed: string[]; addressLimit?: { day: string; times: number }[] };
function RajiExtra() {
  const { Card } = KIT;
  const [x, setX] = useState<Extra | null>(null); const [err, setErr] = useState('');
  useEffect(() => { api<Extra>('/admin/raji/extra').then(setX).catch(e => setErr(e?.message ?? 'Could not load')); }, []);
  const save = (body: Partial<Extra>) => { setErr(''); api<Extra>('/admin/raji/extra', { method: 'PUT', body }).then(setX).catch(e => setErr(e?.message ?? 'Not saved')); };
  const num = (k: 'folders' | 'papersPerDay' | 'screenPerDay' | 'screenMinutes' | 'catchPerDay' | 'catchMin' | 'talkMinutes' | 'ideasPerDay', label: string) => x && <tr><td>{label}</td><td><input key={x[k]} className="narrow" type="number" aria-label={label} defaultValue={x[k]} onBlur={e => Number(e.target.value) !== x[k] && save({ [k]: Number(e.target.value) })} /></td></tr>;
  return <Card title="Catch me up, Talk to RAJI, marketing helper">
    <p className="muted">All three start OFF: switch them on with rajiCatchUp, rajiTalk and rajiMarketing. Folders: rajiFolders. Drafts from a paper: rajiPaperDrafts. Summaries are made on the person's phone; the server never sees a word of them.</p>
    {x ? <table className="tbl"><tbody>{num('catchPerDay', 'Catch me up: uses a day, per person')}{num('catchMin', 'Catch me up: smallest number of unread')}{num('talkMinutes', 'Talk to RAJI: minutes a day, per person')}{num('ideasPerDay', 'Marketing helper: ideas a day')}{num('papersPerDay', 'RAJI reads a paper: papers a day, per person')}{num('folders', 'RAJI folders: how many a person may have')}
      {(['free', 'plus', 'pro', 'business', 'enterprise'] as const).map(t => <tr key={t}><td>RAJI folders with the plan {t[0].toUpperCase() + t.slice(1)} (empty: the number above)</td><td><input key={x.foldersBy[t] ?? ''} className="narrow" type="number" min={1} aria-label={`RAJI folders, plan ${t}`} defaultValue={x.foldersBy[t] ?? ''} onBlur={e => { const { [t]: was, ...rest } = x.foldersBy, n = Number(e.target.value); if (n !== (was ?? 0)) save({ foldersBy: n > 0 ? { ...rest, [t]: n } : rest }); }} /></td></tr>)}
      {num('screenPerDay', 'Show RAJI my screen: questions a day, per person')}{num('screenMinutes', 'Show RAJI my screen: minutes until it ends by itself')}
      <tr><td>Words not allowed in an ad (one on each line)</td><td><textarea key={x.notAllowed.join()} aria-label="words not allowed" rows={4} defaultValue={x.notAllowed.join('\n')} onBlur={e => e.target.value !== x.notAllowed.join('\n') && save({ notAllowed: e.target.value.split('\n') })} /></td></tr>
      <tr><td>Too many questions from one network address (last 7 days)</td><td>{x.addressLimit?.length ? x.addressLimit.map(d => `${d.day}: ${d.times}`).join(', ') : 'Not reached'}<br /><small className="muted">Only a count, no address is kept. Raise the limit under User app settings: “Rate: assistant per IP”.</small></td></tr></tbody></table> : !err && <p className="muted">Loading…</p>}
    {err && <p role="alert">{err}</p>}</Card>;
}
