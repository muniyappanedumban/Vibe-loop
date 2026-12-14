// People and money desk (owner 14 Dec; features.peopleDesk, OFF): counts about accounts on one page, read from /admin/people/overview.
// Numbers only. What the server does not collect is shown as "Not counted" with the reason, never as zero. Money totals, tax and support stay on their own pages and are linked.
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi, loadError } from '../api';
import { ask } from '../Ask';
import { RANGES, rangeOf, indiaDay, count, NOT_COUNTED_NAMES, rupees, paiseOf, costTotal, profitOf, SITE_NAMES, daysIn, type Overview, type Visits, type Costs, type Parts } from '../peopleDesk';

const TABS: [string, string][] = [['overview', 'Overview'], ['phones', 'Phones'], ['kinds', 'Kinds of account'], ['parts', 'Glow, Hush and other parts'], ['places', 'Places'], ['payments', 'Payments'], ['web', 'Website visits'], ['profit', 'Profit'], ['later', 'Not counted yet'], ['more', 'Money, tax and help']];
const LINKS: [string, string, string][] = [['users', 'People', 'Find one person by ID, name or phone.'], ['analytics', 'Analytics', 'Who comes back, and how each part of the app is used.'], ['revenue', 'Revenue', 'Sales and income.'],
  ['taxdesk', 'GST & invoices', 'Tax reports and every invoice.'], ['txmon', 'Payment monitor', 'Each payment and where it stands.'], ['supportdesk', 'Support desk', 'Tickets and chats with people.'],
  ['rjiai', 'RAJI', 'Switches, name and version, and what it could not answer.'], ['zones', 'Zones', 'States, districts, zones and sub-zones.'], ['enterprise', 'Enterprise', 'Companies and their limits.']];

export function PeopleDesk() {
  const { Card, Kpi } = KIT; const today = indiaDay(Date.now());
  const [tab, setTab] = useState('overview'); const [kind, setKind] = useState('month'); const [a, setA] = useState(''); const [b, setB] = useState(''); const [state, setState] = useState('');
  const r = rangeOf(kind, today, a, b) ?? rangeOf('month', today)!; const badDates = kind === 'custom' && !rangeOf(kind, today, a, b);
  const res = useApi<Overview>(`/admin/people/overview?first=${r.first}&last=${r.last}${state ? `&state=${encodeURIComponent(state)}` : ''}`);
  const d = res.data; const all = useApi<Overview>(`/admin/people/overview?first=${today}&last=${today}`);   // the list of states comes from the all-India answer
  const states = Object.keys(all.data?.places ?? {}).filter(k => k !== 'other').sort();
  const tiles = (rows: [string, number | null | undefined, string?][]) => <div className="kpis">{rows.map(([l, v, s]) => <Kpi key={l} label={l} value={count(v)} sub={s} />)}</div>;
  return <div className="grid" style={{ gap: 14 }}>
    <div className="row" role="tablist" aria-label="People and money">{TABS.map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} className={'btn sm' + (tab === k ? '' : ' ghost')} onClick={() => setTab(k)}>{l}</button>)}</div>
    {tab !== 'more' && tab !== 'later' && tab !== 'profit' ? <div className="row" style={{ flexWrap: 'wrap' }}>
      <label className="small">Days <select value={kind} onChange={e => setKind(e.target.value)}>{RANGES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
      {kind === 'custom' ? <><label className="small">From <input type="date" max={today} value={a} onChange={e => setA(e.target.value)} /></label><label className="small">To <input type="date" max={today} value={b} onChange={e => setB(e.target.value)} /></label></> : null}
      {tab === 'web' ? null : <label className="small">State <select value={state} onChange={e => setState(e.target.value)}><option value="">All of India</option>{states.map(s => <option key={s} value={s}>{s}</option>)}</select></label>}
      <span className="muted small">{r.first === r.last ? r.first : `${r.first} to ${r.last}`}{state && tab !== 'web' ? ` · ${state}` : ''}</span>
    </div> : null}
    {badDates ? <p className="small" role="alert">Choose a first and a last day, not after today and at most a year apart. Showing the last 30 days until then.</p> : null}
    {tab === 'web' ? <WebVisits first={r.first} last={r.last} /> : tab === 'parts' ? <PartsTab r={r} state={state} /> : tab === 'profit' ? <Profit /> : res.error ? <p className="errbox" role="alert">{loadError(new Error(res.error))}</p> : !d ? <p className="muted">Loading…</p> : d.tooSmall ? <p className="note" role="status">Fewer than {d.floor} accounts here, so no numbers are shown for it by itself. They are counted under Other in Places and in the all-India numbers.</p> : <>
      {tab === 'overview' ? <>
        {tiles([['All accounts', d.accounts.all], ['New today', d.accounts.newToday], ['New in 7 days', d.accounts.new7], ['New in 30 days', d.accounts.new30], ['New in the chosen days', d.accounts.newInRange],
          ['Using the app now', d.active.now, 'last 5 minutes'], ['Active today', d.active.today], ['Active in 7 days', d.active.last7], ['Active in 30 days', d.active.last30], ['Active in the chosen days', d.active.inRange],
          ['Last active 7 to 30 days ago', d.active.quiet7to30], ['Not seen for 30 days or more', d.active.quiet30], ['Never signed in after joining', d.active.never], ['Suspended', d.accounts.suspended]])}
        <Card title="Day by day"><p className="note">{d.notes.days} {d.notes.active}</p>
          <div style={{ overflowX: 'auto' }}><table><thead><tr><th>Day</th><th>New accounts</th><th>Active people</th></tr></thead>
            <tbody>{[...d.series].reverse().map(x => <tr key={x.day}><td>{x.day}</td><td>{count(x.new)}</td><td>{count(x.active)}</td></tr>)}</tbody></table></div></Card>
      </> : null}
      {tab === 'phones' ? <>{tiles([['Android phones', d.phones.android], ['iPhones', d.phones.ios], ['Phone number checked', d.accounts.phoneChecked], ['Email checked', d.accounts.emailChecked]])}
        <Card title="How phones are counted"><p className="note">{d.notes.phones}</p><p className="note"><b>Play Store and App Store installs:</b> {d.notCounted.storeInstalls}</p><p className="note"><b>Opened but never signed up:</b> {d.notCounted.firstOpens}</p></Card></> : null}
      {tab === 'kinds' ? (d.kinds ? <>{tiles([['Personal', d.kinds.personal], ['Professional', d.kinds.professional], ['Organisation', d.kinds.organisation], ['Advertisers (Ads Manager)', d.kinds.advertisers], ['Enterprise companies', d.kinds.enterpriseCompanies],
          ['Accounts sharing an email', d.kinds.sharedEmailAccounts, 'more than one account'], ['Closing (asked to delete)', d.kinds.closing, 'still inside the waiting days'], ['Suspended', d.accounts.suspended]])}
        <Card title="Erased accounts"><p className="note">{d.notCounted.erased}</p></Card></> : <p className="muted">Kinds of account are counted for all of India. Choose "All of India" to see them.</p>) : null}
      {tab === 'places' ? (d.places ? <Card title="Accounts by state"><p className="note">A state with very few people is not shown by itself; it is counted under Other. Numbers are rounded. {count(d.placeUnknown)} accounts have no state yet. Districts, zones and sub-zones are set up in <a className="link" href="#/zones">Zones</a>.</p>
        <div style={{ overflowX: 'auto' }}><table><thead><tr><th>State</th><th>Accounts</th></tr></thead><tbody>{Object.entries(d.places).sort((x, y) => y[1] - x[1]).map(([k, v]) => <tr key={k}><td>{k === 'other' ? 'Other' : k}</td><td>{count(v)}</td></tr>)}
          {Object.keys(d.places).length === 0 ? <tr><td colSpan={2}>No state has enough people to show yet.</td></tr> : null}</tbody></table></div></Card> : d.districts ? <Card title={`Accounts by district in ${state}`}><p className="note">From the district people chose in their profile. {count(d.districtUnknown)} accounts here have not chosen one. A district with very few people is counted under Other; numbers are rounded. {d.notCounted.subZones}</p>
        <div style={{ overflowX: 'auto' }}><table><thead><tr><th>District</th><th>Accounts</th></tr></thead><tbody>{Object.entries(d.districts).sort((x, y) => y[1] - x[1]).map(([k, v]) => <tr key={k}><td>{k === 'other' ? 'Other' : k}</td><td>{count(v)}</td></tr>)}
          {Object.keys(d.districts).length === 0 ? <tr><td colSpan={2}>No district has enough people to show yet.</td></tr> : null}</tbody></table></div></Card> : null) : null}
      {tab === 'places' && d.zones ? <Card title="Accounts by zone"><p className="note">A zone is a group of states, set up in <a className="link" href="#/zones">Zones</a>. Choose a state above to see its districts.</p>
        <div style={{ overflowX: 'auto' }}><table><thead><tr><th>Zone</th><th>Accounts</th></tr></thead><tbody>{d.zones.map(z => <tr key={z.zone}><td>{z.name}</td><td>{count(z.accounts)}</td></tr>)}
          {d.zones.length === 0 ? <tr><td colSpan={2}>No zone has enough people to show yet.</td></tr> : null}</tbody></table></div></Card> : null}
      {tab === 'payments' ? <>{tiles([['Paid and active now', d.payments.paidActive], ['Plan ends in 7 days', d.payments.ending7], ['Paid in the chosen days', d.payments.paidInRange], ['Started paying, did not finish', d.payments.startedNotFinished, 'in the chosen days'], ['Payment failed', d.payments.failed, 'in the chosen days']])}
        <Card title="Money"><p className="note">Test payments are left out. Amounts, refunds and tax are on <a className="link" href="#/revenue">Revenue</a> and <a className="link" href="#/taxdesk">GST & invoices</a>. Profit is on the Profit tab.</p></Card></> : null}
      {tab === 'later' ? <Card title="Not counted yet"><p className="note">These are asked for but the server has nothing to count them from today. They are never shown as zero.</p>
        {Object.entries(d.notCounted).map(([k, why]) => <div key={k} className="frow"><div className="grow"><b>{NOT_COUNTED_NAMES[k] ?? k}</b><small>{why}</small></div></div>)}</Card> : null}
      {tab === 'more' ? <Card title="Money, tax and help"><p className="note">These pages already hold the rest; they are not repeated here.</p>
        {LINKS.map(([k, l, why]) => <div key={k} className="frow"><div className="grow"><b>{l}</b><small>{why}</small></div><a className="btn sm ghost" href={`#/${k}`}>Open</a></div>)}</Card> : null}
    </>}
  </div>;
}

function WebVisits({ first, last }: { first: string; last: string }) {
  const { Card, Kpi } = KIT; const v = useApi<Visits>(`/admin/site/visits?first=${first}&last=${last}`); const d = v.data;
  if (v.error) return <p className="errbox" role="alert">{loadError(new Error(v.error))}{/switched off/.test(loadError(new Error(v.error))) ? ' The switch is "Website visit counter".' : ''}</p>;
  if (!d) return <p className="muted">Loading…</p>;
  return <>
    <div className="kpis"><Kpi label="Landing website: pages opened" value={count(d.total.landing)} /><Kpi label="Ads Manager website: pages opened" value={count(d.total.ads)} /></div>
    <Card title="Pages opened"><p className="note">{d.note}</p>
      <div style={{ overflowX: 'auto' }}><table><thead><tr><th>Website</th><th>Page</th><th>Opened</th></tr></thead>
        <tbody>{d.pages.map(p => <tr key={p.site + p.page}><td>{SITE_NAMES[p.site] ?? p.site}</td><td>{p.page === 'other' ? 'Other pages' : p.page}</td><td>{count(p.opens)}</td></tr>)}
          {d.pages.length === 0 ? <tr><td colSpan={3}>No page was opened in these days.</td></tr> : null}</tbody></table></div></Card>
    <Card title="Day by day"><div style={{ overflowX: 'auto' }}><table><thead><tr><th>Day</th><th>Landing website</th><th>Ads Manager website</th></tr></thead>
      <tbody>{[...d.days].reverse().map(x => <tr key={x.day}><td>{x.day}</td><td>{count(x.landing)}</td><td>{count(x.ads)}</td></tr>)}</tbody></table></div></Card>
  </>;
}

function Profit() {
  const { Card } = KIT; const inc = useApi<{ byMonth: { month: string; total: number }[] }>('/admin/finance/income?months=12'); const costs = useApi<Costs>('/admin/people/costs');
  const [month, setMonth] = useState<string | null>(null); const [typed, setTyped] = useState<Record<string, string>>({}); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const err = inc.error ?? costs.error; if (err) return <p className="errbox" role="alert">{loadError(new Error(err))}</p>;
  if (!inc.data || !costs.data) return <p className="muted">Loading…</p>;
  const months = [...inc.data.byMonth].reverse(); const kinds = Object.entries(costs.data.kinds);
  const open = (m: string) => { setMonth(m); setMsg(null); setTyped(Object.fromEntries(kinds.map(([k]) => [k, costs.data!.months[m]?.[k] ? String(costs.data!.months[m][k] / 100) : '']))); };
  const parsed = Object.fromEntries(kinds.map(([k]) => [k, paiseOf(typed[k] ?? '')])); const bad = kinds.filter(([k]) => parsed[k] === null).map(([, l]) => l);
  const save = async () => { if (!month || bad.length || busy) return; const why = await ask(`Costs for ${month}\nWhy? (kept in the history)`); if (!why || why.trim().length < 5) { setMsg('Not saved: a reason of at least 5 letters is needed.'); return; }
    setBusy(true); try { await api(`/admin/people/costs/${month}`, { method: 'PUT', body: { costs: Object.fromEntries(Object.entries(parsed).filter(([, v]) => v)), reason: why.trim() } }); setMsg(`Costs for ${month} saved.`); setMonth(null); costs.reload(); }
    catch (e) { setMsg(`Not saved: ${(e as Error).message}`); } finally { setBusy(false); } };
  return <>
    <Card title="Profit, month by month"><p className="note">Income comes from the books, as on Revenue; test payments are left out. Costs are typed in below by staff with the finance permission. A month without costs shows no profit, because it is not known.</p>
      {msg ? <p className="small" role="status">{msg}</p> : null}
      <div style={{ overflowX: 'auto' }}><table><thead><tr><th>Month</th><th>Income</th><th>Costs</th><th>Profit</th><th></th></tr></thead>
        <tbody>{months.map(m => { const c = costs.data!.months[m.month]; const p = profitOf(m.total, c); return <tr key={m.month}><td>{m.month}</td><td>{rupees(m.total)}</td><td>{c && Object.keys(c).length ? rupees(costTotal(c)) : 'Not entered'}</td>
          <td>{p === null ? 'Not known' : p < 0 ? `Loss of ${rupees(-p)}` : rupees(p)}</td><td><button className="btn sm ghost" onClick={() => open(m.month)}>{c && Object.keys(c).length ? 'Change costs' : 'Enter costs'}</button></td></tr>; })}</tbody></table></div></Card>
    {month ? <Card title={`Costs for ${month}`}><p className="note">In rupees. Leave a line empty for nothing. Saving replaces the whole month.</p>
      {kinds.map(([k, l]) => <div key={k} className="frow"><div className="grow"><b>{l}</b></div><input aria-label={`${l}, rupees`} inputMode="decimal" style={{ width: 140 }} value={typed[k] ?? ''} onChange={e => setTyped({ ...typed, [k]: e.target.value })} /></div>)}
      {bad.length ? <p className="small" role="alert">Not an amount: {bad.join(', ')}. Use numbers such as 12500 or 12500.50.</p> : null}
      <p className="small">Total: <b>{bad.length ? '–' : rupees(costTotal(Object.fromEntries(Object.entries(parsed).map(([k, v]) => [k, v ?? 0]))))}</b></p>
      <div className="row"><button className="btn sm" disabled={busy || bad.length > 0} onClick={save}>Save costs</button><button className="btn sm ghost" onClick={() => setMonth(null)}>Cancel</button></div></Card> : null}
  </>;
}

function PartsTab({ r, state }: { r: { first: string; last: string }; state: string }) {
  const { Card } = KIT; const long = daysIn(r) > 31;
  const v = useApi<Parts>(long ? '/admin/people/parts' : `/admin/people/parts?first=${r.first}&last=${r.last}${state ? `&state=${encodeURIComponent(state)}` : ''}`); const d = v.data;
  if (v.error) return <p className="errbox" role="alert">{loadError(new Error(v.error))}</p>;
  if (!d) return <p className="muted">Loading…</p>;
  if (d.tooSmall) return <p className="note" role="status">Fewer than {d.floor} accounts here, so no numbers are shown for it by itself.</p>;
  return <Card title="People who used each part">{long ? <p className="small" role="status">This table covers 31 days at most, so it shows the last 30 days.</p> : null}
    <p className="note">Now: {d.first} to {d.last}. Before: {d.beforeFirst} to {d.beforeLast}, the same number of days just earlier. One person is counted once per row. {d.notCounted}</p>
    <div style={{ overflowX: 'auto' }}><table><thead><tr><th>Part</th><th>What is counted</th><th>People now</th><th>People before</th><th>Change</th></tr></thead>
      <tbody>{d.rows.map(x => <tr key={x.key}><td>{x.part}</td><td>{x.what}</td><td>{count(x.now)}</td><td>{count(x.before)}</td><td>{x.now === x.before ? 'Same' : x.now > x.before ? `${count(x.now - x.before)} more` : `${count(x.before - x.now)} fewer`}</td></tr>)}</tbody></table></div></Card>;
}
