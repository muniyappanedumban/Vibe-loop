// People and money desk (owner 14 Dec; features.peopleDesk, OFF): counts about accounts on one page, read from /admin/people/overview.
// Numbers only. What the server does not collect is shown as "Not counted" with the reason, never as zero. Money totals, tax and support stay on their own pages and are linked.
import { useState } from 'react';
import { KIT } from '../App';
import { useApi, loadError } from '../api';
import { RANGES, rangeOf, indiaDay, count, NOT_COUNTED_NAMES, type Overview } from '../peopleDesk';

const TABS: [string, string][] = [['overview', 'Overview'], ['phones', 'Phones'], ['kinds', 'Kinds of account'], ['places', 'Places'], ['payments', 'Payments'], ['later', 'Not counted yet'], ['more', 'Money, tax and help']];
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
    {tab !== 'more' && tab !== 'later' ? <div className="row" style={{ flexWrap: 'wrap' }}>
      <label className="small">Days <select value={kind} onChange={e => setKind(e.target.value)}>{RANGES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
      {kind === 'custom' ? <><label className="small">From <input type="date" max={today} value={a} onChange={e => setA(e.target.value)} /></label><label className="small">To <input type="date" max={today} value={b} onChange={e => setB(e.target.value)} /></label></> : null}
      <label className="small">State <select value={state} onChange={e => setState(e.target.value)}><option value="">All of India</option>{states.map(s => <option key={s} value={s}>{s}</option>)}</select></label>
      <span className="muted small">{r.first === r.last ? r.first : `${r.first} to ${r.last}`}{state ? ` · ${state}` : ''}</span>
    </div> : null}
    {badDates ? <p className="small" role="alert">Choose a first and a last day, not after today and at most a year apart. Showing the last 30 days until then.</p> : null}
    {res.error ? <p className="errbox" role="alert">{loadError(new Error(res.error))}</p> : !d ? <p className="muted">Loading…</p> : d.tooSmall ? <p className="note" role="status">Fewer than {d.floor} accounts here, so no numbers are shown for it by itself. They are counted under Other in Places and in the all-India numbers.</p> : <>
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
          {Object.keys(d.places).length === 0 ? <tr><td colSpan={2}>No state has enough people to show yet.</td></tr> : null}</tbody></table></div></Card> : <p className="muted">Choose "All of India" to compare states.</p>) : null}
      {tab === 'payments' ? <>{tiles([['Paid and active now', d.payments.paidActive], ['Plan ends in 7 days', d.payments.ending7], ['Paid in the chosen days', d.payments.paidInRange], ['Started paying, did not finish', d.payments.startedNotFinished, 'in the chosen days'], ['Payment failed', d.payments.failed, 'in the chosen days']])}
        <Card title="Money"><p className="note">Test payments are left out. Amounts, refunds and tax are on <a className="link" href="#/revenue">Revenue</a> and <a className="link" href="#/taxdesk">GST & invoices</a>. <b>Profit:</b> {d.notCounted.profit}</p></Card></> : null}
      {tab === 'later' ? <Card title="Not counted yet"><p className="note">These are asked for but the server has nothing to count them from today. They are never shown as zero.</p>
        {Object.entries(d.notCounted).map(([k, why]) => <div key={k} className="frow"><div className="grow"><b>{NOT_COUNTED_NAMES[k] ?? k}</b><small>{why}</small></div></div>)}</Card> : null}
      {tab === 'more' ? <Card title="Money, tax and help"><p className="note">These pages already hold the rest; they are not repeated here.</p>
        {LINKS.map(([k, l, why]) => <div key={k} className="frow"><div className="grow"><b>{l}</b><small>{why}</small></div><a className="btn sm ghost" href={`#/${k}`}>Open</a></div>)}</Card> : null}
    </>}
  </div>;
}
