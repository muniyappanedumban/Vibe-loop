// My Day (server: my_day.py). Switches per part, who gets each part, prices and the plan, and the recipes.
// Health data stays on people's phones: nothing on this page shows a person's steps, food, sleep or mood.
import { Many, Pick, PickAll } from './BulkBar';
import { careful, noted } from '../noted';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi, ApprovalPending } from '../api';
import { ask } from '../Ask';
import { MyDayMoves } from './MyDayMoves';
import { codeWord } from '../plainWords';
import { ACCESS_WORDS, PART_NAMES, RECIPE_WORDS, ingredientsOf, ingredientsText, paiseOf, partLine, recipeState, rupeesOf, slugOf, yearlyAfterDiscount,
  type Access, type MyDayCfg, type Part, type Recipe } from '../myDay';

type Center = { items: { id: string; switchOn: boolean }[] };
const typedWhy = (what: string) => ask(`${what}\nWhy? (kept in the history)`);
const why = (what: string) => careful(what) ? typedWhy(what) : noted(what);   // owner, 27 Dec: an everyday on/off asks nothing, the note is written for the history; prices, plans and money still ask for words
const okReason = (r: string | null): r is string => r !== null && r.trim().length >= 5;

function Parts({ d, reload, say }: { d: MyDayCfg; reload: () => void; say: (m: string) => void }) {
  const { Card, Toggle, Pill } = KIT;
  const center = useApi<Center>('/admin/features/center'); const [busy, setBusy] = useState(false);
  const isOn = (k: string) => !!center.data?.items.find(i => i.id === k)?.switchOn;
  const turn = async (k: string, name: string, on: boolean) => {
    const r = await noted(`Turn ${name} ${on ? 'ON' : 'OFF'} for everyone`); if (!okReason(r)) { say('Nothing changed: a reason of 5 letters or more is needed.'); return; }
    setBusy(true);
    try { await api(`/admin/features/center/${k}/switch`, { method: 'PUT', body: { on, reason: r.trim() } }); say('Saved successfully.'); }
    catch (e) { say(e instanceof ApprovalPending ? 'Sent. A second person must approve it in Approvals.' : `Not saved: ${(e as Error).message}`); }
    finally { setBusy(false); center.reload(); }
  };
  const save = async (id: string, p: Partial<Part>, words: string) => {
    const r = await why(`${PART_NAMES[id][0]}: ${words}`); if (!okReason(r)) { say('Nothing changed: a reason of 5 letters or more is needed.'); return; }
    setBusy(true);
    try { await api('/admin/myday/parts', { method: 'PUT', body: { parts: { [id]: p }, reason: r.trim() } }); say('Saved successfully.'); reload(); }
    catch (e) { say(`Not saved: ${(e as Error).message}`); } finally { setBusy(false); }
  };
  const page = isOn(d.switches.myDay);
  return <Card title="The page and its parts" extra={<a href="#/switchdesk">Places, age groups, chosen people →</a>}>
    <div className="easyrow"><div><b>My Day</b><div className="easyline">The whole page in Tools. While this is off, no part is shown, whatever its own switch says.</div></div>
      <Toggle on={page} disabled={busy || !center.data} label="My Day" onClick={() => void turn(d.switches.myDay, 'My Day', !page)} /></div>
    <table><thead><tr><th>Part</th><th>Who gets it</th><th>Free uses a day</th><th>Youngest age</th><th>Switch</th></tr></thead><tbody>
      {Object.keys(d.parts).map(id => { const p = d.parts[id]; const sw = d.switches[id]; const adult = d.adultOnly.includes(id); const on = isOn(sw);
        return <tr key={id}><td><b>{PART_NAMES[id]?.[0] ?? id}</b><div className="muted small">{PART_NAMES[id]?.[1]}</div><div className="small">{partLine(id, p, d.plan)}</div>
            {d.needs[id]?.length ? <div className="muted small">Also needs: {d.needs[id].map(n => n === 'rji' ? 'RAJI' : PART_NAMES[n.replace(/^myDay/, '').replace(/^./, c => c.toLowerCase())]?.[0] ?? n).join(', ')}</div> : null}</td>
          <td><select aria-label={`${PART_NAMES[id]?.[0]}: who gets it`} disabled={busy} value={p.access} onChange={e => void save(id, { access: e.target.value as Access }, `change to "${ACCESS_WORDS[e.target.value as Access]}"?`)}>
            {(Object.keys(ACCESS_WORDS) as Access[]).map(a => <option key={a} value={a}>{ACCESS_WORDS[a]}</option>)}</select></td>
          <td>{p.access === 'paid' ? <select aria-label={`${PART_NAMES[id]?.[0]}: free uses a day`} disabled={busy} value={p.freeUses} onChange={e => void save(id, { freeUses: +e.target.value }, `${e.target.value} free uses a day?`)}>
            {[0, 1, 2, 3, 5, 10, 20, 30, 50].concat([0, 1, 2, 3, 5, 10, 20, 30, 50].includes(p.freeUses) ? [] : [p.freeUses]).map(n => <option key={n} value={n}>{codeWord(n)}</option>)}</select> : <span className="muted">Not counted</span>}</td>
          <td>{adult ? <Pill tone="gray">18+, fixed</Pill> : <select aria-label={`${PART_NAMES[id]?.[0]}: youngest age`} disabled={busy} value={p.minAge} onChange={e => void save(id, { minAge: +e.target.value as 13 | 16 | 18 }, `youngest age ${e.target.value}?`)}>
            {[13, 16, 18].map(a => <option key={a} value={a}>{a}+</option>)}</select>}</td>
          <td><Toggle on={on} disabled={busy || !center.data} label={PART_NAMES[id]?.[0] ?? id} onClick={() => void turn(sw, PART_NAMES[id]?.[0] ?? id, !on)} /></td></tr>; })}
    </tbody></table>
    <p className="note">Every part starts at 18+. Age needs a date of birth on the account: without one, a person is not counted as old enough, and the app asks them to add it. Calories are for adults only and that cannot be changed here.</p>
  </Card>;
}

function Prices({ d, reload, say }: { d: MyDayCfg; reload: () => void; say: (m: string) => void }) {
  const { Card, Pill, Toggle } = KIT; const pl = d.plan;
  const [month, setMonth] = useState(pl.month ? String(pl.month / 100) : ''); const [quarter, setQuarter] = useState(pl.quarter ? String(pl.quarter / 100) : ''); const [year, setYear] = useState(pl.year ? String(pl.year / 100) : '');
  const [trial, setTrial] = useState(String(pl.trialDays)); const [disc, setDisc] = useState(String(pl.discountPct)); const [busy, setBusy] = useState(false);
  const [price, setPrice] = useState<Record<string, string>>({});
  const send = async (body: object, words: string) => {
    const r = await typedWhy(words); if (!okReason(r)) { say('Nothing changed: a reason of 5 letters or more is needed.'); return; }
    setBusy(true);
    try { await api('/admin/myday/prices', { method: 'PUT', body: { ...body, reason: r.trim() } }); say('Saved successfully.'); reload(); }
    catch (e) { say(`Not saved: ${(e as Error).message}`); } finally { setBusy(false); }
  };
  const savePlan = () => {
    const m = month.trim() ? paiseOf(month) : 0; const q = quarter.trim() ? paiseOf(quarter) : 0; const y = year.trim() ? paiseOf(year) : 0; const t = +trial; const dp = +disc;
    if (m === null || q === null || y === null) { say('Write the price in rupees, like 99 or 99.50.'); return; }
    if (!Number.isInteger(t) || t < 0 || t > 90 || !Number.isInteger(dp) || dp < 0 || dp > 90) { say('Trial days and discount are whole numbers from 0 to 90.'); return; }
    void send({ plan: { month: m, quarter: q, year: y, trialDays: t, discountPct: dp } }, `My Day plan: ${m ? rupeesOf(m) : 'no price'} a month, ${q ? rupeesOf(q) : 'no price'} for 3 months, ${y ? rupeesOf(y) : 'no price'} a year, ${dp}% off the year, ${t} trial days?`);
  };
  const paid = Object.keys(d.parts).filter(id => d.parts[id].access === 'paid');
  return <Card title="Prices and the plan" extra={<Pill tone={d.paymentsOpen ? "amber" : "gray"}>{d.paymentsOpen ? 'Payments are open' : 'Payments are closed: nobody can be charged'}</Pill>}>
    <div className="easyrow"><div><b>My Day plan</b><div className="easyline">One plan that opens every part. {pl.on ? 'It is offered to people.' : 'It is not offered.'} Staff accounts are always free. Nothing renews by itself.</div></div>
      <Toggle on={pl.on} disabled={busy} label="Offer the My Day plan" onClick={() => void send({ plan: { on: !pl.on } }, pl.on ? 'Stop offering the My Day plan? People who paid keep it until their end date.' : 'Offer the My Day plan to people?')} /></div>
    <form className="row" style={{ gap: 10, flexWrap: 'wrap', alignItems: 'flex-end' }} onSubmit={e => { e.preventDefault(); savePlan(); }}>
      <label>Rupees a month<input inputMode="decimal" maxLength={10} value={month} onChange={e => setMonth(e.target.value)} placeholder="Not set" /></label>
      <label>Rupees for 3 months<input inputMode="decimal" maxLength={10} value={quarter} onChange={e => setQuarter(e.target.value)} placeholder="Not set" /></label>
      <label>Rupees a year<input inputMode="decimal" maxLength={10} value={year} onChange={e => setYear(e.target.value)} placeholder="Not set" /></label>
      <label>Off the year, %<input inputMode="numeric" maxLength={2} value={disc} onChange={e => setDisc(e.target.value)} /></label>
      <label>Trial days<input inputMode="numeric" maxLength={2} value={trial} onChange={e => setTrial(e.target.value)} /></label>
      <button className="btn" disabled={busy}>Review and save</button></form>
    {pl.year && pl.discountPct ? <p className="muted small">People pay {rupeesOf(yearlyAfterDiscount(pl))} for a year.</p> : null}
    <h4>Parts with a price</h4>
    {paid.length ? <table><thead><tr><th>Part</th><th>Now</th><th>Rupees for one day</th><th /></tr></thead><tbody>{paid.map(id => <tr key={id}>
      <td><b>{PART_NAMES[id]?.[0] ?? id}</b></td><td>{d.parts[id].price ? rupeesOf(d.parts[id].price) : <span className="muted">Not set</span>}</td>
      <td><input aria-label={`${PART_NAMES[id]?.[0]}: rupees for one day`} inputMode="decimal" maxLength={10} value={price[id] ?? ''} onChange={e => setPrice({ ...price, [id]: e.target.value })} placeholder="Rupees" /></td>
      <td><button className="btn sm" disabled={busy || !(price[id] ?? '').trim()} onClick={() => { const p = paiseOf(price[id] ?? ''); if (p === null) { say('Write the price in rupees, like 9 or 9.50.'); return; }
        void send({ parts: { [id]: { price: p } } }, `${PART_NAMES[id]?.[0]}: ${rupeesOf(p)} for one day after the free uses?`); }}>Review and save</button></td></tr>)}</tbody></table>
      : <p className="muted">No part is set to "Free uses, then a price". Choose that in the table above to give a part a price.</p>}
    <p className="note">No price is built in: every amount is typed here. A new price never changes what somebody has already paid for. No ads are shown in My Day, and health data never chooses an ad.</p>
  </Card>;
}

const EMPTY = { title: '', diet: 'veg', region: '', minutes: '20', servings: '2', goals: [] as string[], ingredients: '', steps: '', energyLow: '', energyHigh: '', energySource: '' };

function Recipes({ say, done }: { say: (m: string) => void; done: () => void }) {
  const { Card, Pill } = KIT;
  const list = useApi<{ items: Recipe[]; diets: string[]; goals: string[] }>('/admin/myday/recipes'); const [f, setF] = useState(EMPTY); const [slug, setSlug] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [check, setCheck] = useState({ name: '', role: '' });
  const run = async (fn: () => Promise<unknown>, ok: string) => { setBusy(true); try { await fn(); say(ok); list.reload(); done(); } catch (e) { say(`Not saved: ${(e as Error).message}`); } finally { setBusy(false); } };
  const edit = (r: Recipe) => { setSlug(r.slug); setF({ title: r.title, diet: r.diet, region: r.region, minutes: String(r.minutes), servings: String(r.servings), goals: r.goals, ingredients: ingredientsText(r), steps: r.steps.join('\n'),
    energyLow: r.energyLow == null ? '' : String(r.energyLow), energyHigh: r.energyHigh == null ? '' : String(r.energyHigh), energySource: r.energySource }); };
  const save = () => {
    const s = slug ?? slugOf(f.title); if (s.length < 3) { say('Give the recipe a name of 3 letters or more.'); return; }
    const body = { title: f.title.trim(), diet: f.diet, region: f.region.trim(), minutes: +f.minutes, servings: +f.servings, goals: f.goals, ingredients: ingredientsOf(f.ingredients), steps: f.steps.split('\n').map(x => x.trim()).filter(Boolean),
      energyLow: f.energyLow.trim() ? +f.energyLow : null, energyHigh: f.energyHigh.trim() ? +f.energyHigh : null, energySource: f.energySource.trim() };
    void run(() => api(`/admin/myday/recipes/${s}`, { method: 'PUT', body }), 'Saved. It is hidden until a named person has checked it.').then(() => { setSlug(null); setF(EMPTY); });
  };
  const items = list.data?.items ?? [];
  return <Card title="Recipes" extra={<span className="muted small">Our own words and pictures only. Nothing copied.</span>}>
    {list.error ? <KIT.ApiErr msg={list.error} retry={list.reload} /> : null}
    {items.length ? <Many ids={items.map(r => r.slug)} name={id => items.find(r => r.slug === id)?.title ?? id} done={list.reload} acts={[{ key: 'del', name: 'Delete', danger: true, plain: true, no: id => items.find(r => r.slug === id)?.published ? 'People see it now. Hide it first' : null, each: id => api(`/admin/myday/recipes/${id}`, { method: 'DELETE' }) }]}>{pk => <table><thead><tr><PickAll p={pk} /><th>Recipe</th><th>Kind</th><th>State</th><th>Checked by</th><th /></tr></thead><tbody>{items.map(r => { const st = recipeState(r);
      return <tr key={r.slug}><Pick p={pk} id={r.slug} name={r.title} /><td><b>{r.title}</b><div className="muted small">{r.minutes} min · serves {r.servings}{r.energyLow != null ? ` · ${r.energyLow} to ${r.energyHigh} kcal a serving (estimate)` : ''}</div></td>
        <td>{r.diet}{r.region ? ` · ${r.region}` : ''}</td><td><Pill tone={st === "shown" ? "mint" : st === "checked" ? "amber" : "gray"}>{RECIPE_WORDS[st]}</Pill></td>
        <td>{r.checkedBy?.name ? `${r.checkedBy.name}, ${r.checkedBy.role}` : <span className="muted">Nobody yet</span>}</td>
        <td className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
          <button className="btn sm ghost" disabled={busy} onClick={() => edit(r)}>Change</button>
          {st !== 'waiting' ? <button className="btn sm" disabled={busy} onClick={() => void run(() => api(`/admin/myday/recipes/${r.slug}/publish`, { method: 'POST', body: { on: !r.published } }), r.published ? 'Taken off.' : 'Now shown to people.')}>{r.published ? 'Take off' : 'Show to people'}</button> : null}
          {st === 'waiting' ? <button className="btn sm" disabled={busy || check.name.trim().length < 3 || check.role.trim().length < 3} onClick={() => void run(() => api(`/admin/myday/recipes/${r.slug}/check`, { method: 'POST', body: check }), 'Check recorded.')}>Record the check</button> : null}
          {!r.published ? <button className="btn sm ghost" disabled={busy} onClick={async () => { if (await ask(`Delete "${r.title}"? Type yes to delete.`) === 'yes') void run(() => api(`/admin/myday/recipes/${r.slug}`, { method: 'DELETE' }), 'Deleted.'); }}>Delete</button> : null}</td></tr>; })}</tbody></table>}</Many>
      : <div className="empty"><b>No recipes yet.</b> Add the first one below. People see a recipe only after a named person has checked it and you choose "Show to people".</div>}
    <div className="row" style={{ gap: 10, flexWrap: 'wrap', margin: '10px 0' }}>
      <label>Who checked it (full name)<input maxLength={80} value={check.name} onChange={e => setCheck({ ...check, name: e.target.value })} placeholder="Name of the person" /></label>
      <label>What they are<input maxLength={60} value={check.role} onChange={e => setCheck({ ...check, role: e.target.value })} placeholder="Nutritionist, cook" /></label>
      <span className="muted small" style={{ alignSelf: 'flex-end' }}>The check is recorded by a different staff member than the one who last changed the recipe.</span></div>
    <h4>{slug ? `Change: ${slug}` : 'Add a recipe'}</h4>
    <form className="grid" style={{ gap: 10, maxWidth: 720 }} onSubmit={e => { e.preventDefault(); save(); }}>
      <label>Name<input required maxLength={80} value={f.title} onChange={e => setF({ ...f, title: e.target.value })} /></label>
      <div className="row" style={{ gap: 10, flexWrap: 'wrap' }}>
        <label>Kind<select value={f.diet} onChange={e => setF({ ...f, diet: e.target.value })}><option value="veg">Veg</option><option value="egg">Egg</option><option value="nonveg">Non-veg</option><option value="jain">Jain</option></select></label>
        <label>Region<input maxLength={40} value={f.region} onChange={e => setF({ ...f, region: e.target.value })} placeholder="Tamil Nadu" /></label>
        <label>Minutes<input inputMode="numeric" maxLength={3} value={f.minutes} onChange={e => setF({ ...f, minutes: e.target.value })} /></label>
        <label>Serves<input inputMode="numeric" maxLength={2} value={f.servings} onChange={e => setF({ ...f, servings: e.target.value })} /></label></div>
      <div className="row" style={{ gap: 12, flexWrap: 'wrap' }}>{(list.data?.goals ?? []).map(g => <label key={g} className="row" style={{ gap: 6 }}><input type="checkbox" checked={f.goals.includes(g)} onChange={e => setF({ ...f, goals: e.target.checked ? [...f.goals, g] : f.goals.filter(x => x !== g) })} /> {g === 'protein' ? 'More protein' : g === 'vegetables' ? 'More vegetables' : g === 'light' ? 'Light' : 'Balanced'}</label>)}</div>
      <label>Ingredients, one on each line (amount, unit, name: "1 cup Raw rice"; or just the name)<textarea rows={5} value={f.ingredients} onChange={e => setF({ ...f, ingredients: e.target.value })} /></label>
      <label>Steps, one on each line<textarea rows={5} value={f.steps} onChange={e => setF({ ...f, steps: e.target.value })} /></label>
      <div className="row" style={{ gap: 10, flexWrap: 'wrap' }}>
        <label>Energy for one serving, from (kcal)<input inputMode="numeric" maxLength={4} value={f.energyLow} onChange={e => setF({ ...f, energyLow: e.target.value })} placeholder="Leave empty if not worked out" /></label>
        <label>to (kcal)<input inputMode="numeric" maxLength={4} value={f.energyHigh} onChange={e => setF({ ...f, energyHigh: e.target.value })} /></label>
        <label>Where the numbers come from<input maxLength={120} value={f.energySource} onChange={e => setF({ ...f, energySource: e.target.value })} placeholder="Worked out from the ingredients" /></label></div>
      <div className="row" style={{ gap: 8 }}><button className="btn" disabled={busy}>{slug ? 'Save the change' : 'Add the recipe'}</button>{slug ? <button type="button" className="btn ghost" onClick={() => { setSlug(null); setF(EMPTY); }}>Cancel</button> : null}</div>
      <p className="muted small">Saving a change removes the check, so the recipe is hidden until it is checked again. A recipe may not say it cures or treats anything. Energy is always a range and is shown to adults only.</p>
    </form>
  </Card>;
}

export function MyDayPage() {
  const { Card, Kpi, ApiErr } = KIT;
  const d = useApi<MyDayCfg>('/admin/myday'); const [msg, setMsg] = useState<string | null>(null);
  if (d.error) return <ApiErr msg={d.error} off={d.off} retry={d.reload} />;
  if (!d.data) return <Card title="My Day"><p className="muted">Loading…</p></Card>;
  const say = (m: string) => setMsg(m);
  return <>
    <p className="note">{d.data.note}</p>
    {msg ? <p role="status" className="note"><b>{msg}</b></p> : null}
    <div className="kpis"><Kpi label="Recipes shown to people" value={String(d.data.recipes.shown)} /><Kpi label="Waiting for a check" value={String(d.data.recipes.waiting)} /><Kpi label="Ads in My Day" value="None" /></div>
    <Parts d={d.data} reload={d.reload} say={say} />
    <Prices key={JSON.stringify(d.data.plan)} d={d.data} reload={d.reload} say={say} />
    <Recipes say={say} done={d.reload} />
    <MyDayMoves kind="workouts" title="Workouts" who="Trainer, physiotherapist" say={say} /><MyDayMoves kind="yoga" title="Yoga" who="Yoga teacher" say={say} />
  </>;
}
