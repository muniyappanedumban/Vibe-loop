/* Pages for lists that only staff can fill, whose server had no page (vibeloop4, 26 Dec): without them the feature stays empty even when it is on.
   Lift busy hours and hour packages, the circles where Lift may start, festival days and exam weeks of a state, missions, game questions, reuse terms,
   blocked topics, invite points people asked to use, the website's quiet topics, how much a pet eats. Each reads and saves its own address; the server checks everything again. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { codeWord } from '../plainWords';
import { SwitchHere } from '../TurnOn';
import { dayOf, list, msOf, ready, rowsProblem, typed, type Col, type Typed } from '../rows';
import { Got } from './Figures';
import { RowsEdit } from './RowsEdit';
import { useRun, why, With } from './SmallCards';

const useMay = (perm: string) => !!useApi<{ perms: string[] }>('/admin/me/permissions').data?.perms.includes(perm);
const Save = ({ can, busy, stop, go, label = 'Save' }: { can: boolean; busy: boolean; stop?: string; go: () => void; label?: string }) => can ? <div className="row mt"><button className="btn sm" disabled={busy || !!stop} onClick={go}>{label}</button>{stop ? <span className="small muted">{stop}</span> : null}</div> : <p className="small muted">You can read this. Saving needs a role that may change it.</p>;

/* ---- Lift: busy hours, hour packages, where a ride may start ---- */
type Rides = { busy?: { from: number; to: number; pct: number }[]; packages?: { service: string; hours: number; km: number; price: number }[] };
const KINDS: [string, string][] = [['bike', 'Bike'], ['auto', 'Auto'], ['car', 'Car'], ['way', 'On the way'], ['parcel', 'Parcel']];
const BUSY: Col[] = [{ k: 'from', label: 'From hour (0 to 23)', kind: 'number', least: 0, most: 23 }, { k: 'to', label: 'To hour (0 to 24)', kind: 'number', least: 0, most: 24 }, { k: 'pct', label: 'A driver may ask more (%)', kind: 'number', least: 0, most: 100 }];
const PACKS: Col[] = [{ k: 'service', label: 'Kind', kind: 'choice', choices: KINDS }, { k: 'hours', label: 'Hours', kind: 'number', least: 1, most: 24 }, { k: 'km', label: 'Kilometres', kind: 'number', least: 1, most: 500 }, { k: 'price', label: 'Price (₹)', kind: 'number', least: 1, most: 100_000, whole: false }];
export const LiftRides = () => <With perm="config.read"><LiftRidesCard /></With>;
function LiftRidesCard() {
  const { Card } = KIT; const r = useApi<Rides>('/admin/lift/rides'); const { busy, run, said } = useRun(r.reload); const can = useMay('config.write');
  const [h, setH] = useState<Typed[]>([]); const [p, setP] = useState<Typed[]>([]);
  useEffect(() => { if (r.data) { setH((r.data.busy ?? []).map(x => typed(x, BUSY))); setP((r.data.packages ?? []).map(x => typed({ ...x, price: x.price / 100 }, PACKS))); } }, [r.data]);
  const stop = rowsProblem(h, BUSY, 24) || rowsProblem(p, PACKS, 50);
  return <Card title="Lift: busy hours and hour packages"><p className="note">Hours are India time; 22 to 2 goes past midnight. The driver asks, nothing is charged by itself. Drivers and riders see this only while the two switches are on.</p><SwitchHere k={['liftSurge', 'liftHourly']} />{said}
    <Got r={r}>{() => <><h4>Busy hours</h4><RowsEdit rows={h} cols={BUSY} set={setH} name="busy hours" start={{ from: '', to: '', pct: '' }} can={can} most={24} />
      <h4>Hour packages</h4><RowsEdit rows={p} cols={PACKS} set={setP} name="a package" start={{ service: '', hours: '', km: '', price: '' }} can={can} most={50} />
      <Save can={can} busy={busy} stop={stop} go={() => run(async () => { await api('/admin/lift/rides', { method: 'PUT', body: { busy: h.map(x => ready(x, BUSY)), packages: p.map(x => ready(x, PACKS)).map(x => ({ ...x, price: Math.round(Number(x.price) * 100) })) } }); return 'Saved successfully.'; })} /></>}</Got></Card>;
}

type Areas = { areas: { name: string; lat: number; lng: number; km: number; on: boolean }[]; useZones: boolean };
const AREA: Col[] = [{ k: 'name', label: 'Name', least: 1, most: 80, place: 'Coimbatore' }, { k: 'lat', label: 'Latitude', kind: 'number', whole: false, least: 6, most: 38 }, { k: 'lng', label: 'Longitude', kind: 'number', whole: false, least: 68, most: 98 },
  { k: 'km', label: 'Kilometres around it', kind: 'number', whole: false, least: 0.1, most: 500 }, { k: 'on', label: 'On', kind: 'yes' }];
export const LiftAreas = () => <With perm="config.read"><LiftAreasCard /></With>;
function LiftAreasCard() {
  const { Card } = KIT; const r = useApi<Areas>('/admin/map-guard/areas'); const { busy, run, said } = useRun(r.reload); const can = useMay('config.write');
  const [a, setA] = useState<Typed[]>([]); const [zones, setZones] = useState(false);
  useEffect(() => { if (r.data) { setA(r.data.areas.map(x => typed(x, AREA))); setZones(r.data.useZones); } }, [r.data]);
  const stop = rowsProblem(a, AREA, 200);
  return <Card title="Where a Lift may start"><p className="note">A ride that starts outside every circle is refused. With no circle there is no limit, only the state and district rules of Lift. A phone that fakes its place can’t send it.</p><SwitchHere k="mapGuard" />{said}
    <Got r={r}>{() => <><RowsEdit rows={a} cols={AREA} set={setA} name="a circle" start={{ name: '', lat: '', lng: '', km: '', on: true }} can={can} most={200} />
      <label className="row small mt"><input type="checkbox" disabled={!can} checked={zones} onChange={e => setZones(e.target.checked)} /> The places set under Zones count too</label>
      <Save can={can} busy={busy} stop={stop} go={() => run(async () => { await api('/admin/map-guard/areas', { method: 'PUT', body: { areas: a.map(x => ready(x, AREA)), useZones: zones } }); return 'Saved successfully.'; })} /></>}</Got></Card>;
}

/* ---- The season of a state: festival days, exam weeks, first language ---- */
type Season = { festivals: Record<string, string[]>; defaultLangs: Record<string, string>; festival_dates: Record<string, Record<string, string>> | null; exam_weeks: Record<string, { from: string; to: string; label: string }[]> | null; langs: Record<string, string> | null };
const EXAMS: Col[] = [{ k: 'from', label: 'From', kind: 'day' }, { k: 'to', label: 'To', kind: 'day' }, { k: 'label', label: 'What', most: 60, place: 'Class 12 exams' }];
export const StateSeason = () => <With perm="config.read"><StateSeasonCard /></With>;
function StateSeasonCard() {
  const { Card } = KIT; const r = useApi<Season>('/admin/season'); const { busy, run, said } = useRun(r.reload); const can = useMay('config.write'); const d = r.data;
  const [st, setSt] = useState('TN'); const [days, setDays] = useState<Record<string, string>>({}); const [exams, setExams] = useState<Typed[]>([]); const [lang, setLang] = useState('');
  useEffect(() => { if (d) { setDays(d.festival_dates?.[st] ?? {}); setExams((d.exam_weeks?.[st] ?? []).map(x => typed(x, EXAMS))); setLang(d.langs?.[st] ?? ''); } }, [d, st]);
  const back = exams.find(x => String(x.from) > String(x.to)); const stop = rowsProblem(exams, EXAMS, 20) || (back ? 'An exam week ends before it starts.' : '');
  const save = () => run(async () => {      // a state left as it was is sent as it was: the server keeps one list for all states
    const only = (o: Record<string, string>) => Object.fromEntries(Object.entries(o).filter(([, v]) => v)); const langs = { ...(d?.langs ?? {}), [st]: lang.trim() }; if (!lang.trim()) delete langs[st];
    await api('/admin/season', { method: 'PUT', body: { festival_dates: { ...(d?.festival_dates ?? {}), [st]: only(days) }, exam_weeks: { ...(d?.exam_weeks ?? {}), [st]: exams.map(x => ready(x, EXAMS)) }, langs } }); return `Saved for ${st}`; });
  return <Card title="Festivals, exams and first language of a state"><p className="note">Type each year’s days yourself: nothing is guessed. A person can always say “not for me”, and their own language always wins.</p><SwitchHere k={['festivalCalendar', 'examMode', 'motherTongue']} />{said}
    <Got r={r}>{x => { const states = [...new Set([...Object.keys(x.festivals), ...Object.keys(x.defaultLangs)])].sort(); return <>
      <div className="row"><label className="small">State <select aria-label="State" value={st} onChange={e => setSt(e.target.value)}>{states.map(s => <option key={s}>{s}</option>)}</select></label>
        <label className="small">First language <input aria-label="First language" disabled={!can} maxLength={5} style={{ width: 80 }} placeholder={x.defaultLangs[st] ?? ''} value={lang} onChange={e => setLang(e.target.value)} /></label></div>
      {(x.festivals[st] ?? []).length ? <table className="tbl"><tbody>{x.festivals[st].map(f => <tr key={f}><td>{f}</td><td><input type="date" aria-label={`Day of ${f}`} disabled={!can} value={days[f] ?? ''} onChange={e => setDays({ ...days, [f]: e.target.value })} /></td></tr>)}</tbody></table> : <p className="small muted">No festivals are listed for this state.</p>}
      <h4>Exam weeks</h4><RowsEdit rows={exams} cols={EXAMS} set={setExams} name="exam weeks" start={{ from: '', to: '', label: '' }} can={can} most={20} />
      <Save can={can} busy={busy} stop={stop} go={save} /></>; }}</Got></Card>;
}

/* ---- Missions (VibeQuest) ---- */
type Mission = { id: string; title: string; steps: { name: string }[]; active: boolean; from: number; until: number | null };
const MISSION: Col[] = [{ k: 'title', label: 'Mission', least: 2, most: 80, width: 220 }, { k: 'steps', label: 'Places, with commas', least: 2, most: 1000, width: 320, place: 'Marina Beach, Fort St George' }, { k: 'from', label: 'From', kind: 'day', need: false }, { k: 'until', label: 'Last day', kind: 'day', need: false }, { k: 'active', label: 'On', kind: 'yes' }];
const idOf = (title: string, taken: string[]) => { const b = title.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 30) || 'mission'; let n = b.length < 2 ? `${b}-1` : b; for (let i = 2; taken.includes(n); i++) n = `${b}-${i}`; return n; };
export const Missions = () => <With perm="content.read"><MissionsCard /></With>;
function MissionsCard() {
  const { Card } = KIT; const r = useApi<{ items: Mission[] }>('/admin/quests'); const { busy, run, said } = useRun(r.reload); const can = useMay('content.write'); const [m, setM] = useState<Typed[]>([]);
  useEffect(() => { if (r.data) setM(r.data.items.map(x => ({ ...typed({ ...x, steps: x.steps.map(s => s.name).join(', '), from: dayOf(x.from), until: x.until ? dayOf(x.until - 1) : '' }, MISSION), id: x.id }))); }, [r.data]);
  const long = m.findIndex(x => { const n = list(String(x.steps)); return n.length > 10 || n.some(s => s.length < 2 || s.length > 120); });
  const stop = rowsProblem(m, MISSION, 50) || (long >= 0 ? `Row ${long + 1}: at most 10 places, each a name.` : '');
  const save = () => run(async () => { const reason = await why('Why this change? It goes in the audit log.', 5); if (!reason) return; const ids: string[] = m.map(x => String(x.id ?? '')).filter(Boolean);
    const items = m.map(x => { const v = ready(x, MISSION); let id = String(x.id ?? ''); if (!id) { id = idOf(String(v.title), ids); ids.push(id); }
      return { id, title: v.title, steps: list(String(v.steps)).map(name => ({ name })), active: v.active, from: v.from ? msOf(String(v.from)) : 0, until: v.until ? msOf(String(v.until), true) : null }; });
    await api('/admin/quests', { method: 'PUT', body: { items, reason } }); return 'Saved successfully.'; });
  return <Card title="Missions: places to visit"><p className="note">Each mission is a short list of places. Write names, never exact map points.</p><SwitchHere k="vibeQuest" />{said}
    <Got r={r}>{() => <><RowsEdit rows={m} cols={MISSION} set={setM} name="a mission" start={{ title: '', steps: '', from: '', until: '', active: false }} can={can} most={50} /><Save can={can} busy={busy} stop={stop} go={save} /></>}</Got></Card>;
}

/* ---- Questions inside games ---- */
type Question = { id?: string; kind: string; level: number; question: string; options: string[]; active: boolean; answer?: number };
const ABOUT: Record<string, string> = { knowledge: 'Knowledge', maths: 'Maths', logic: 'Logic' }; const EMPTY = { kind: 'knowledge', level: 1, question: '', options: '', answer: '' };
export const GameQuestions = () => <With perm="content.read"><GameQuestionsCard /></With>;
function GameQuestionsCard() {
  const { Card } = KIT; const r = useApi<{ items: Question[] }>('/admin/games/rounds'); const { busy, run, said } = useRun(r.reload); const can = useMay('content.write'); const [q, setQ] = useState(''); const [f, setF] = useState(EMPTY);
  const items = r.data?.items ?? []; const opts = list(f.options); const at = opts.findIndex(o => o.toLowerCase() === f.answer.trim().toLowerCase()); const good = f.question.trim().length > 2 && opts.length > 1 && opts.length < 7 && at >= 0;
  const put = (next: Question[], done: string, then = () => {}) => run(async () => { const reason = await why('Why this change? It goes in the audit log.'); if (!reason) return; await api('/admin/games/rounds', { method: 'PUT', body: { items: next, reason } }); then(); return done; });
  const shown = items.filter(x => x.question.toLowerCase().includes(q.trim().toLowerCase()));
  return <Card title="Questions inside games"><p className="note">The right answer is kept locked: it is never shown again, not even here. To change it, take the question out and add it anew.</p><SwitchHere k="gameRounds" />{said}
    <Got r={r}>{() => <><input aria-label="Find a question" placeholder={`Find in ${items.length} questions`} value={q} onChange={e => setQ(e.target.value)} />
      {shown.length ? <div style={{ overflow: 'auto', maxHeight: 420 }}><table className="tbl"><tbody>{shown.slice(0, 100).map(x => <tr key={x.id}><td><b>{x.question}</b><div className="small muted">{ABOUT[x.kind] ?? codeWord(x.kind)} · level {x.level} · {x.options.join(' / ')}</div></td>
        <td className="r">{can ? <div className="row end"><button className="btn sm ghost" disabled={busy} onClick={() => put(items.map(y => (y.id === x.id ? { ...y, active: !y.active } : y)), x.active ? 'Not asked any more' : 'Asked from now on')}>{x.active ? 'Stop asking it' : 'Ask it'}</button><button className="btn sm ghost" disabled={busy} onClick={() => put(items.filter(y => y.id !== x.id), 'Taken out')}>Take out</button></div> : null}</td></tr>)}</tbody></table></div> : <p className="empty">No question matches.</p>}
      {shown.length > 100 ? <p className="small muted">The first 100 of {shown.length}. Search to see the others.</p> : null}
      {can ? <><h4>A new question</h4><div className="row"><select aria-label="Kind of question" value={f.kind} onChange={e => setF({ ...f, kind: e.target.value })}>{Object.entries(ABOUT).map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select>
        <select aria-label="Level" value={f.level} onChange={e => setF({ ...f, level: Number(e.target.value) })}>{[1, 2, 3, 4, 5].map(n => <option key={n} value={n}>Level {n}</option>)}</select></div>
        <input className="mt" aria-label="The question" placeholder="The question" maxLength={300} value={f.question} onChange={e => setF({ ...f, question: e.target.value })} />
        <div className="row mt"><input className="grow" aria-label="Answers to choose from, with commas" placeholder="2 to 6 answers, with commas" value={f.options} onChange={e => setF({ ...f, options: e.target.value })} /><input aria-label="The right answer" placeholder="The right one" value={f.answer} onChange={e => setF({ ...f, answer: e.target.value })} /></div>
        <button className="btn sm mt" disabled={busy || !good} onClick={() => put([...items, { kind: f.kind, level: f.level, question: f.question.trim(), options: opts, answer: at, active: true }], 'Added', () => setF(EMPTY))}>Add the question</button></> : null}</>}</Got></Card>;
}

/* ---- What others may do with a post ---- */
type Term = { id: string; name: string; text: string; on: boolean }; const FIRST = 'all-rights';
const TERM: Col[] = [{ k: 'name', label: 'Name', least: 2, most: 60 }, { k: 'text', label: 'What it means, in plain words', least: 5, most: 400, width: 460 }, { k: 'on', label: 'Can be picked', kind: 'yes' }];
export const ReuseTerms = () => <With perm="config.read"><ReuseTermsCard /></With>;
function ReuseTermsCard() {
  const { Card } = KIT; const r = useApi<{ terms: Term[] }>('/admin/licence-terms'); const { busy, run, said } = useRun(r.reload); const can = useMay('config.write'); const [t, setT] = useState<Typed[]>([]);
  useEffect(() => { if (r.data) setT(r.data.terms.map(x => ({ ...typed(x, TERM), id: x.id }))); }, [r.data]);
  const first = t.find(x => x.id === FIRST); const stop = rowsProblem(t, TERM, 20) || (!first || !first.on ? 'The first one (all rights kept) has to stay, and stay on.' : '');
  const save = () => run(async () => { const reason = await why('Why this change? It goes in the audit log.', 5); if (!reason) return; const ids = t.map(x => String(x.id ?? '')).filter(Boolean);
    const terms = t.map(x => { let id = String(x.id ?? ''); if (!id) { id = idOf(String(x.name), ids); ids.push(id); } return { id, ...ready(x, TERM) }; }); await api('/admin/licence-terms', { method: 'PUT', body: { terms, reason } }); return 'Saved successfully.'; });
  return <Card title="May others use a post? The choices"><p className="note">A post that already carries a choice keeps the words its writer agreed to; a change here is for new choices only. A post with no choice keeps all rights.</p><SwitchHere k="contentLicensing" />{said}
    <Got r={r}>{() => <><RowsEdit rows={t} cols={TERM} set={setT} name="a choice" start={{ name: '', text: '', on: true }} can={can} most={20} /><Save can={can} busy={busy} stop={stop} go={save} /></>}</Got></Card>;
}

/* ---- Topics that never come up by themselves ---- */
type Topics = { blocked: string[]; maxTags: number; minScore: number };
export const TopicRules = () => <With perm="config.read"><TopicRulesCard /></With>;
function TopicRulesCard() {
  const { Card } = KIT; const r = useApi<Topics>('/admin/keywords'); const { busy, run, said } = useRun(r.reload); const can = useMay('config.write'); const [f, setF] = useState({ blocked: '', maxTags: 5, minScore: '0' });
  useEffect(() => { if (r.data) setF({ blocked: r.data.blocked.join(', '), maxTags: r.data.maxTags, minScore: String(r.data.minScore) }); }, [r.data]);
  const n = Number(f.minScore); const words = list(f.blocked); const stop = words.length > 500 ? 'At most 500 words.' : !Number.isFinite(n) || n < 0 || n > 100 ? 'The least fit is 0 to 100.' : '';
  return <Card title="Topics found in a post"><p className="note">The topics of a post are read from its own words. A word you block is never suggested and never counts.</p><SwitchHere k="contentKeywords" />{said}
    <Got r={r}>{() => <><label className="small" style={{ display: 'block' }}>Never use these words (commas between them)<textarea rows={3} disabled={!can} value={f.blocked} onChange={e => setF({ ...f, blocked: e.target.value })} /></label>
      <div className="row"><label className="small">Most topics for a post <select disabled={!can} value={f.maxTags} onChange={e => setF({ ...f, maxTags: Number(e.target.value) })}>{[3, 4, 5].map(x => <option key={x}>{x}</option>)}</select></label>
        <label className="small">Least fit to count (0 to 100) <input inputMode="decimal" style={{ width: 80 }} disabled={!can} value={f.minScore} onChange={e => setF({ ...f, minScore: e.target.value })} /></label></div>
      <Save can={can} busy={busy} stop={stop} go={() => run(async () => { await api('/admin/keywords', { method: 'PUT', body: { blocked: words, maxTags: f.maxTags, minScore: n } }); return 'Saved successfully.'; })} /></>}</Got></Card>;
}

/* ---- Invite points people asked to use: a person gives it, then marks it here ---- */
type AskRow = { key: string; who: string; what: string; cost: number; at: number; done: boolean };
const WHAT: Record<string, string> = { adCredit: 'One ad credit', partyExtra: 'One Party extra' };
export const InviteAsks = () => <With perm="marketing.read"><InviteAsksCard /></With>;
function InviteAsksCard() {
  const { Card, Pill } = KIT; const r = useApi<{ items: AskRow[] }>('/admin/invite-points/asks'); const { busy, run, said } = useRun(r.reload); const can = useMay('marketing.write');
  const mark = (x: AskRow, done: boolean) => run(async () => { const i = x.key.lastIndexOf(':'); await api(`/admin/invite-points/asks/${encodeURIComponent(x.key.slice(0, i))}/${encodeURIComponent(x.key.slice(i + 1))}`, { method: 'POST', body: { done } }); return done ? 'Marked as given' : 'Marked as waiting'; });
  const row = (x: AskRow) => <tr key={x.key}><td><b>{WHAT[x.what] ?? codeWord(x.what)}</b><div className="small muted">{x.who} · {x.cost} points · {new Date(x.at).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata' })}</div></td><td className="r">{x.done ? <Pill tone="mint">given</Pill> : null} {can ? <button className="btn sm ghost" disabled={busy} onClick={() => mark(x, !x.done)}>{x.done ? 'Not given yet' : 'I gave it'}</button> : null}</td></tr>;
  return <Card title="Invite points people want to use"><p className="note">Nothing is given by itself: give it by hand, then mark it here. Points are counted from real invitations.</p><SwitchHere k="invitePoints" />{said}
    <Got r={r}>{d => d.items.length ? <table className="tbl"><tbody>{[...d.items].sort((a, b) => Number(a.done) - Number(b.done) || b.at - a.at).map(row)}</tbody></table> : <p className="empty">Nobody asked yet.</p>}</Got></Card>;
}

/* ---- The website's quiet page ---- */
export const CalmTopics = () => <With perm="config.read"><CalmTopicsCard /></With>;
function CalmTopicsCard() {
  const { Card } = KIT; const r = useApi<{ topics: string[]; choices: string[] }>('/admin/site/calm'); const { busy, run, said } = useRun(r.reload); const can = useMay('config.write'); const [t, setT] = useState<string[]>([]);
  useEffect(() => { if (r.data) setT(r.data.topics); }, [r.data]);
  return <Card title="The website’s quiet page"><p className="note">Which topics the calm page of the website shows. Nothing plays by itself there. Up to 10.</p><SwitchHere k="siteCalm" />{said}
    <Got r={r}>{d => <><div className="row wrap">{d.choices.map(c => <button key={c} aria-pressed={t.includes(c)} disabled={!can || (!t.includes(c) && t.length >= 10)} className={'btn sm ' + (t.includes(c) ? 'ink' : 'ghost')} onClick={() => setT(t.includes(c) ? t.filter(x => x !== c) : [...t, c])}>{c}</button>)}</div>
      <Save can={can} busy={busy} stop={t.length ? '' : 'Choose at least one.'} go={() => run(async () => { await api('/admin/site/calm', { method: 'PUT', body: t }); return 'Saved successfully.'; })} /></>}</Got></Card>;
}

/* ---- How much a pet eats ---- */
type Diet = { species: string; fromKg: number; toKg: number; grams: number; meals: number };
const ANIMALS: [string, string][] = [['dog', 'Dog'], ['cat', 'Cat'], ['bird', 'Bird'], ['fish', 'Fish'], ['rabbit', 'Rabbit'], ['hamster', 'Hamster'], ['reptile', 'Reptile'], ['horse', 'Horse'], ['other', 'Other']];
const DIET: Col[] = [{ k: 'species', label: 'Animal', kind: 'choice', choices: ANIMALS }, { k: 'fromKg', label: 'From (kg)', kind: 'number', whole: false, least: 0, most: 200 }, { k: 'toKg', label: 'Up to (kg)', kind: 'number', whole: false, least: 0.1, most: 200 }, { k: 'grams', label: 'Grams a day', kind: 'number', least: 1, most: 5000 }, { k: 'meals', label: 'Meals a day', kind: 'number', least: 1, most: 6 }];
export const PetDiet = () => <With perm="config.read"><PetDietCard /></With>;
function PetDietCard() {
  const { Card } = KIT; const r = useApi<{ diet: Diet[] }>('/admin/pets/diet'); const { busy, run, said } = useRun(r.reload); const can = useMay('config.write'); const [d, setD] = useState<Typed[]>([]);
  useEffect(() => { if (r.data) setD(r.data.diet.map(x => typed(x, DIET))); }, [r.data]);
  const wrong = d.findIndex(x => Number(x.toKg) <= Number(x.fromKg)); const stop = rowsProblem(d, DIET, 200) || (wrong >= 0 ? `Row ${wrong + 1}: “up to” has to be more than “from”.` : '');
  return <Card title="How much a pet eats"><p className="note">Take the numbers from a vet. The app says they are a guide, not advice for one animal.</p><SwitchHere k="petDiet" />{said}
    <Got r={r}>{() => <><RowsEdit rows={d} cols={DIET} set={setD} name="a weight" start={{ species: '', fromKg: '', toKg: '', grams: '', meals: '2' }} can={can} most={200} /><Save can={can} busy={busy} stop={stop} go={() => run(async () => { await api('/admin/pets/diet', { method: 'PUT', body: { rows: d.map(x => ready(x, DIET)) } }); return 'Saved successfully.'; })} /></>}</Got></Card>;
}
