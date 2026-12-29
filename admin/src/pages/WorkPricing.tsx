/* vlq #322 · Work pricing (owner spec 28 Nov "India pricing", lane vibeloop5): service fees, verification fee, meetings,
   lead pricing — one admin view over the ONE canonical price book (#278: GET/PUT /admin/prices, publish, versions, rollback).
   No second price table: every edit is a price-book draft, published as a new book version (maker-checker on the server).
   Approved live amounts only (spec): professional service fee ₹1–₹9 · company review ₹49 (refundable) · prepaid packs ₹10–₹1,000.
   §12 historical lines (install targets, lead bundles, ₹19+ job/meeting fees) are reference only and must stay disabled.
   Candidates never pay: there is no candidate fee SKU, and the page says so. If the price book isn't deployed (404) the page says that. */
import { sure } from '../Ask';
import { Fragment, useCallback, useEffect, useMemo, useState } from 'react';
import { api, ApiError, ApprovalPending } from '../api';
import { KIT } from '../App';
import { oneByOne } from '../bulkRun';
import { Many, Pick, PickAll } from './BulkBar';
import { BulkPanel } from './BulkPanel';
import { PendingPublish, PriceLine, type Slab } from './PriceParts';

export type PriceRow = { code: string; section: string; audience: string; name: string; price: number; refundable: boolean; note?: string | null;
  slab?: Slab; active: boolean; draft: { price?: number; active?: boolean; name?: string; slab?: Slab | null } | null; draftBy?: string | null };
type Book = { version: number; sections: string[]; items: PriceRow[]; drafts: number };
type Ver = { version: number; note: string; by: string; at: number; items: number };

/** Work sections this page covers (the rest of the price book — credit packs, installs — lives on other finance pages). */
export const WORK_SECTIONS: [string, string][] = [
  ['jobs', 'Professional job & service posts'], ['meetings', 'Professional meetings'], ['verification', 'Company verification'],
  ['company_jobs', 'Employer job posts'], ['company_meetings', 'Employer meetings & interviews'], ['leads', 'Lead forms & campaigns'], ['lead_packs', 'Lead bundles'],
  ['sites', 'LoopVib Sites: downloads'],
];
const SERVICE = new Set(['jobs', 'meetings', 'company_jobs', 'company_meetings', 'leads']);
const REFERENCE_ONLY = new Set(['lead_packs', 'installs', 'company_installs']);  // §12: reference only, always disabled

/** Why a price can't be live under the approved ranges, or null when it can. Paise in. */
export function outOfRange(section: string, paise: number, code = ''): string | null {
  if (REFERENCE_ONLY.has(section)) return 'Reference only (§12): keep disabled';
  if (section === 'verification') return paise === 4900 ? null : 'Company review must be ₹49';
  if (section === 'credit_packs') return paise >= 1000 && paise <= 100000 ? null : 'Packs must be ₹10–₹1,000';
  if (code === 'jobs.professional_verification_review') return paise >= 100 && paise <= 4900 ? null : 'This check must be ₹1–₹49';      // owner, 29 Dec 2026 (price_book.py CODE_RANGE)
  if (section === 'sites') return paise >= 100 && paise <= 1000000 ? null : 'A site download must be ₹1–₹10,000';
  if (SERVICE.has(section)) return paise >= 100 && paise <= 900 ? null : 'Service fees must be ₹1–₹9';
  return 'Not an approved amount: keep disabled';
}
const rs = (p: number) => `₹${(p / 100).toLocaleString('en-IN')}`;
const ist = (ms: number) => new Date(ms).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' });

export function WorkPricing() {
  const { Card, Pill, Kpi } = KIT;
  const [book, setBook] = useState<Book | null>(null); const [vers, setVers] = useState<Ver[]>([]);
  const [err, setErr] = useState<string | null>(null); const [missing, setMissing] = useState(false);
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [stop, setStop] = useState(false); const [edit, setEdit] = useState<Record<string, string>>({}); const [note, setNote] = useState(''); const [pub, setPub] = useState(0); const [open, setOpen] = useState<string | null>(null);
  const load = useCallback(async () => {
    try { setBook(await api<Book>('/admin/prices')); setVers(await api<Ver[]>('/admin/prices/versions').catch(() => [])); setErr(null); }
    catch (e) { if (e instanceof ApiError && (e.status === 404 || e.status === 405)) setMissing(true); else setErr((e as Error).message); }
  }, []);
  useEffect(() => { load(); }, [load]);
  const run = async (f: () => Promise<unknown>, ok: string) => {
    setBusy(true); setMsg(null);
    try { const r = await f() as { status?: string; requestId?: string } | undefined; setMsg(r?.requestId ? 'Sent for approval (maker-checker)' : ok); await load(); }
    catch (e) { setMsg((e as Error).message); if (e instanceof ApprovalPending) await load(); } finally { setBusy(false); setPub(n => n + 1); }
  };
  const rows = useMemo(() => (book?.items ?? []).filter(i => WORK_SECTIONS.some(([s]) => s === i.section)), [book]);
  // what would be live after publishing: the draft over the current value
  const eff = (i: PriceRow) => ({ price: i.draft?.price ?? i.price, active: i.draft?.active ?? i.active });
  const bad = rows.filter(i => eff(i).active && outOfRange(i.section, eff(i).price, i.code));
  const draft = (code: string, body: object) => run(() => api(`/admin/prices/${encodeURIComponent(code)}`, { method: 'PUT', body }), 'Draft saved — publish to apply');

  if (missing) return <Card title="Work pricing"><p className="muted">The price book isn't on this server yet, so there is nothing to edit. Candidate fees are always ₹0.</p></Card>;
  if (!book) return <Card title="Work pricing"><p className="muted">{err ?? 'Loading…'}</p></Card>;
  return (
    <div className="grid">
      <div className="kpis">
        <Kpi label="Price book" value={`v${book.version}`} sub={`${book.drafts} unpublished draft${book.drafts === 1 ? '' : 's'}`} />
        <Kpi label="Prices in use" value={String(rows.filter(i => i.active).length)} sub={`of ${rows.length}`} />
        <Kpi label="Outside approved range" value={String(bad.length)} sub={bad.length ? 'turn these off before launch' : 'none'} tone={bad.length ? 'bad' : 'good'} />
        <Kpi label="Candidate fee" value="₹0" sub="Always: people looking for work never pay" tone="good" />
      </div>
      {msg ? <p className="small">{msg}</p> : null}
      {bad.length ? <Card title="Needs attention">
        <p className="note">These would be live at amounts the owner hasn't approved (service ₹1–₹9, company review ₹49, packs ₹10–₹1,000; §12 lines stay off).</p>
        <button className="btn sm prism" disabled={busy} onClick={() => setStop(true)}>Draft: disable all {bad.length}</button>
        {stop ? <BulkPanel verb="Draft: disable" rows={bad.map(i => ({ id: i.code, label: i.name ?? i.code, note: rs(eff(i).price) }))} note="Drafts only: publish to apply."
          send={ids => oneByOne(ids, code => api(`/admin/prices/${encodeURIComponent(code)}`, { method: 'PUT', body: { active: false } }))} onClose={changed => { setStop(false); if (changed) { void load(); setPub(n => n + 1); } }} /> : null}
      </Card> : null}
      {WORK_SECTIONS.map(([s, title]) => {
        const list = rows.filter(i => i.section === s); if (!list.length) return null;
        return <Card key={s} title={title} extra={REFERENCE_ONLY.has(s) ? <Pill tone="gray">reference only</Pill> : undefined}>
          <Many ids={list.map(i => i.code)} name={id => list.find(i => i.code === id)?.name ?? id} done={() => { void load(); setPub(n => n + 1); }} acts={[
            ...([[false, 'Draft: disable'], [true, 'Draft: enable']] as const).map(([v, n]) => ({ key: String(v), name: n, plain: true, note: 'Drafts only. Nothing is live before a second person says yes.', no: (id: string) => { const i = list.find(x => x.code === id)!; return eff(i).active === v ? 'Already so' : v ? outOfRange(i.section, eff(i).price, i.code) || null : null; }, each: (id: string) => api(`/admin/prices/${encodeURIComponent(id)}`, { method: 'PUT', body: { active: v } }) })),
            { key: 'drop', name: 'Drop drafts', danger: true, plain: true, note: 'The live prices stay as they are.', no: id => (list.find(x => x.code === id)?.draft ? null : 'It has no draft'), each: id => api(`/admin/prices/${encodeURIComponent(id)}/draft`, { method: 'DELETE' }) }]}>{pk => <table><thead><tr><PickAll p={pk} /><th>Item</th><th>Payer</th><th>Live</th><th>Draft</th><th>Status</th><th /></tr></thead><tbody>
            {list.map(i => { const e = eff(i); const why = outOfRange(i.section, e.price, i.code); const v = edit[i.code];
              return <Fragment key={i.code}><tr><Pick p={pk} id={i.code} name={i.name ?? i.code} />
                <td>{i.name}{i.refundable ? <> <Pill tone="mint">refundable</Pill></> : null}</td>
                <td>{i.audience}</td>
                <td>{rs(i.price)} {i.active ? <Pill tone="mint">on</Pill> : <Pill tone="gray">off</Pill>}</td>
                <td>{i.draft ? <>{i.draft.price != null ? rs(i.draft.price) : ''} {i.draft.active != null ? (i.draft.active ? 'on' : 'off') : ''} <small className="muted">by {i.draftBy}</small></> : '—'}</td>
                <td>{e.active && why ? <Pill tone="red">{why}</Pill> : why ? <small className="muted">{why}</small> : <Pill tone="mint">approved range</Pill>}</td>
                <td className="row">
                  <input type="number" min={1} step={1} style={{ width: 70 }} aria-label={`${i.name} price in rupees`} placeholder="₹" value={v ?? ''} onChange={ev => setEdit({ ...edit, [i.code]: ev.target.value })} />
                  <button className="btn sm ghost" disabled={busy || !v || +v < 1} onClick={() => { draft(i.code, { price: Math.round(+v * 100) }); setEdit({ ...edit, [i.code]: '' }); }}>Set</button>
                  {e.active ? <button className="btn sm ghost" disabled={busy} onClick={() => draft(i.code, { active: false })}>Disable</button>
                    : <button className="btn sm ghost" disabled={busy || !!why} title={why ?? ''} onClick={() => draft(i.code, { active: true })}>Enable</button>}
                  {i.draft ? <button className="btn sm ghost" disabled={busy} onClick={() => run(() => api(`/admin/prices/${encodeURIComponent(i.code)}/draft`, { method: 'DELETE' }), 'Draft dropped')}>Drop draft</button> : null}
                  <button className="btn sm ghost" aria-expanded={open === i.code} onClick={() => setOpen(open === i.code ? null : i.code)}>Tiers, rules, history</button>
                </td></tr>{open === i.code ? <tr><td colSpan={6}><PriceLine key={`${book.version} ${JSON.stringify(i.draft?.slab)}`} code={i.code} name={i.name} slab={i.slab} draft={i.draft?.slab} busy={busy} saveDraft={b => draft(i.code, b)} onChanged={load} /></td></tr> : null}</Fragment>; })}
          </tbody></table>}</Many></Card>;
      })}
      <Card title="Not in the price book">
        <p className="note">Candidate application and interview fees: none, ever (₹0). Employer plans: none yet — plans and entitlements come from the plans lane (§3), not a separate fee table here.</p>
      </Card>
      <Card title="Publish">
        <p className="note">Publishing applies every draft in the whole price book as a new version (always needs a second person, the owner included: this sends the request, and drafts stay until it is approved). Quotes made on an older version are refused at checkout.</p>
        <div className="row"><input aria-label="Note (what changed and why)" placeholder="Note (what changed and why)" value={note} maxLength={300} onChange={e => setNote(e.target.value)} />
          <button className="btn sm prism" disabled={busy || !book.drafts} onClick={() => run(() => api('/admin/prices/publish', { method: 'POST', body: { note } }), 'Sent for a second person to approve. Nothing is live yet')}>Ask to publish {book.drafts} draft{book.drafts === 1 ? '' : 's'}</button></div>
        <PendingPublish key={pub} version={book.version} onChanged={load} />
        {vers.length ? <table className="mt"><thead><tr><th>Version</th><th>Note</th><th>By</th><th>When (IST)</th><th /></tr></thead><tbody>
          {vers.slice(0, 10).map(x => <tr key={x.version}><td>v{x.version}</td><td>{x.note}</td><td>{x.by}</td><td>{ist(x.at)}</td>
            <td>{x.version !== book.version ? <button className="btn sm ghost" disabled={busy} onClick={async () => await sure(`Ask a second person to roll the whole price book back to v${x.version}? Unpublished drafts are dropped when it is approved.`) && run(() => api('/admin/prices/rollback', { method: 'POST', body: { version: x.version } }), `Sent for a second person to approve. Nothing is live yet`)}>Roll back</button> : <Pill tone="mint">current</Pill>}</td></tr>)}
        </tbody></table> : null}
      </Card>
    </div>
  );
}
