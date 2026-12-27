/* R132 (R126 prototype screens 15, 30, 74): Trustcheck page, advertiser type chooser, Studio creatives section and the Trusted
   Business seal. Each is shown only while its admin switch is on (trustModel.ts). Server calls live in trustApi.ts. */
import { useState } from 'react';
import { api, rupees } from './api';
import { Empty, ErrorBox, FormError, Loading, Status, useAction, useLoad } from './ui';
import { ADV_TYPES, STATE_TEXT, STUDIO_TOOLS, SEAL_GREEN, creativeLabels, sizeText, studioCreativesOn, studioFits, docRows, extraNeed, isSlabKey, latestTrustcheck, liveDocIds, mergeSlabs, needsFromServer, slabPricesFromCatalogue, trustcheckBody, vaultFromServer, type AdvType, type SlabKey } from './trustModel';
import { getCatalogue, getChecks, getNeeds, getStudioCreatives, getVaultDocs, setAdvertiserType, startTrustcheck } from './trustApi';

/** Trusted Business seal: a plain shield with a tick, drawn here (no outside artwork). */
export function TrustedSeal({ size = 18 }: { size?: number }) {
  return (
    <span className="seal" title="Trusted Business (passed Trustcheck)">
      <svg width={size} height={size} viewBox="0 0 24 24" role="img" aria-label="Trusted Business">
        <path d="M12 2.5 4 5.6v6.1c0 4.7 3.3 8.6 8 9.8 4.7-1.2 8-5.1 8-9.8V5.6L12 2.5Z" fill={SEAL_GREEN} />
        <path d="m8.2 12.2 2.6 2.6 5-5.2" fill="none" stroke="#fff" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    </span>
  );
}

/** What the business account says (GET /business/account, vibeloop8): read here, never invented. */
export type TrustAccount = { trustedBusiness?: unknown; trustcheckSlab?: unknown; advertiserKind?: unknown };
/** pay: paid checks are switched on for this person. Off: no price and no paid check to start; what was started and the documents stay. */
export function TrustcheckPage({ showType, account, pay }: { showType: boolean; account: TrustAccount; pay: boolean }) {
  const cat = useLoad(getCatalogue, []);
  const vault = useLoad(getVaultDocs, []);
  const needs = useLoad(getNeeds, []);
  const checks = useLoad(getChecks, []);
  const [pick, setPick] = useState<SlabKey | null>(null);
  const [agree, setAgree] = useState(false);
  const a = useAction(); const [msg, setMsg] = useState<string | null>(null);
  const catalogue = cat.data?.available ? cat.data.data : null;
  const slabs = mergeSlabs(slabPricesFromCatalogue(catalogue?.prices));
  const chosen: SlabKey = pick ?? (isSlabKey(account.trustcheckSlab) ? account.trustcheckSlab : 'local');
  const serverDocs = vault.data?.available ? vault.data.data : null;
  const rows = docRows(chosen, serverDocs ? vaultFromServer(serverDocs) : null, needs.data?.available ? needsFromServer(needs.data.data.items) : {});
  const last = checks.data?.available ? latestTrustcheck(checks.data.data) : null;
  const ids = serverDocs ? liveDocIds(serverDocs) : [];
  const priced = slabs.find(s => s.key === chosen)?.price != null;   // never start a check whose price nobody has published
  const canPay = pay || slabs.find(s => s.key === chosen)?.price === 0;
  const canStart = canPay && !!catalogue && !!serverDocs && checks.data?.available === true;
  const start = () => a.run(async () => {
    if (!catalogue) return;
    if (!agree) throw new Error('Please read the notice and agree first.');
    if (!ids.length) throw new Error('Add at least one document to your Trust Vault first.');
    let r;
    try { r = await startTrustcheck(trustcheckBody(chosen, ids, catalogue.notice)); }
    catch (e) { if ((e as { status?: number }).status === 409) { cat.reload(); setAgree(false); } throw e; }   // notice changed: read it again
    setMsg(r.available ? 'Trustcheck started. We will tell you when it is done.' : 'Trustcheck is turned off right now.');
    checks.reload();
  });
  const advType = typeof account.advertiserKind === 'string' && ADV_TYPES.some(x => x.key === account.advertiserKind) ? account.advertiserKind as AdvType : null;
  return (
    <section data-mscreen="Trustcheck" className="page">
      <h1>Trustcheck your business before your first campaign</h1>
      {showType && <AdvertiserTypeChooser current={advType} />}
      {account.trustedBusiness === true && <p><TrustedSeal /> Trusted Business</p>}
      {cat.error ? <ErrorBox error={cat.error} retry={cat.reload} /> : cat.loading && !cat.data ? <Loading rows={2} label="Loading Trustcheck" /> : null}
      {cat.data && !cat.data.available && <p className="notice" role="status">Trustcheck is turned off right now, so you can’t start a check.</p>}
      {last && <p>Your check: <Status s={last.status} />{last.reason ? <span className="muted small"> {last.reason}</span> : null}</p>}
      <div className="cards choice" role="radiogroup" aria-label="Trustcheck slab">{slabs.map(s => (
        <button key={s.key} type="button" role="radio" aria-checked={chosen === s.key} className="card choice__opt" onClick={() => setPick(s.key)}>
          <b>{s.name}</b>{!pay && s.price !== 0 ? null : s.price === null ? <span className="muted">Price not published yet</span> : <span className="choice__price">{rupees(s.price)}</span>}<span className="muted small">{s.note}{pay ? ' · one time · incl. GST' : ''}</span>
        </button>))}</div>
      <h2>Documents (from your Trust Vault)</h2>
      {vault.data && !vault.data.available && <p className="muted small">Trust Vault is turned off right now, so every document shows as not added.</p>}
      {vault.error && <ErrorBox error={vault.error} retry={vault.reload} />}
      {needs.error && <ErrorBox error={needs.error} retry={needs.reload} />}{checks.error && <ErrorBox error={checks.error} retry={checks.reload} />}      {/* without the checks the Start button stays off: say why */}
      <div className="table-wrap"><table><thead><tr><th>Document</th><th>Needed</th><th>Status</th></tr></thead><tbody>
        {rows.map(r => { const [t, tone] = STATE_TEXT[r.state]; return <tr key={r.key}><td>{r.name}</td><td>{r.need === 'needed' ? 'Yes' : 'Optional'}</td><td><span className={`pill pill--${tone}`}>{t}</span></td></tr>; })}
      </tbody></table></div>
      <p className="muted small">GSTIN and Udyam are always optional. Invoices show your GSTIN only if you added one.</p>
      {canStart && catalogue && (<div className="card card--flat">
        {catalogue.noticeText && <p className="small">{catalogue.noticeText}</p>}
        <p className="muted">Trustcheck looks at the documents you give us. It isn’t a government approval and doesn’t guarantee your products or services.</p>
        <label className="check"><input type="checkbox" checked={agree} onChange={e => setAgree(e.target.checked)} /> I agree to this notice and to LoopVib checking these documents</label>
        <p><button className="btn btn--primary" disabled={a.busy || !agree || !priced} aria-busy={a.busy} onClick={start}>Start Trustcheck</button></p>{!priced && <p className="muted small">You can start this check once its price is published.</p>}
      </div>)}
      {msg && <p className="notice" role="status">{msg}</p>}<FormError err={a.err} />
    </section>
  );
}

function AdvertiserTypeChooser({ current }: { current: AdvType | null }) {
  const [t, setT] = useState<AdvType | null>(current);
  const a = useAction(); const [msg, setMsg] = useState<string | null>(null);
  const sel = ADV_TYPES.find(x => x.key === t);
  const choose = (k: AdvType) => { setT(k); a.run(async () => { const r = await setAdvertiserType(k); setMsg(r.available ? null : 'Your choice couldn’t be saved. It’s shown here only.'); }); };
  return (
    <div data-mscreen="AdvertiserType">
      <h2>Who is advertising?</h2>
      <div className="cards choice" role="radiogroup" aria-label="Advertiser type">{ADV_TYPES.map(x => (
        <button key={x.key} type="button" role="radio" aria-checked={t === x.key} className="card choice__opt" onClick={() => choose(x.key)}>
          <b>{x.name}</b><span className="muted small">{x.check}</span></button>))}</div>
      {sel && extraNeed(sel.key) && <p className="notice" role="note">{sel.needs}</p>}
      {msg && <p className="muted small" role="status">{msg}</p>}<FormError err={a.err} />
    </div>
  );
}

/** Puts a finished Studio file into a new ad (screen 74). Nothing is asked or shown while the switch is off. */
export function StudioPick({ format, taken, add }: { format: string; taken: string[]; add: (m: { id: string; url: string; name: string }) => void }) {
  const q = useLoad(async () => { const c = await api<{ features?: Record<string, unknown> }>('/app-config'); if (!studioCreativesOn(c.features)) return []; const r = await getStudioCreatives(); return r.available ? r.data : []; }, []);
  const can = studioFits(q.data ?? [], format).filter(c => !taken.includes(c.mediaId!));
  return can.length ? <label className="field"><span className="field__label">Or use one you made in Studio</span>
    <select value="" onChange={e => { const c = can.find(x => x.id === e.target.value); if (c) add({ id: c.mediaId!, url: '', name: c.title }); }}><option value="">Choose…</option>{can.map(c => <option key={c.id} value={c.id}>{c.title} · {sizeText(c.size)}</option>)}</select></label> : null;
}
export function StudioCreatives() {
  const q = useLoad(getStudioCreatives, []);
  if (q.data && !q.data.available) return null;      // nothing to show or pick from
  return (
    <div data-mscreen="StudioCreatives" className="studio">
      <h2>Make an ad with free Studio tools</h2>
      <p className="muted small">Make these in the Studio app; finished creatives show up here.</p>
      <div className="cards">{STUDIO_TOOLS.map(([n, d]) => <div key={n} className="card card--flat"><b>{n}</b><br /><span className="muted small">{d}</span></div>)}</div>
      {q.error ? <ErrorBox error={q.error} retry={q.reload} /> : q.loading && !q.data ? <Loading rows={2} label="Loading Studio creatives" />
      : !q.data?.available ? null : !q.data.data.length ? <Empty title="No Studio creatives yet">Ads you make with Studio tools appear here.</Empty>
      : <div className="table-wrap"><table><thead><tr><th>Creative</th><th>Made with</th><th>Size</th><th>Status</th></tr></thead><tbody>
          {q.data.data.map(c => <tr key={c.id}><td>{c.title}{creativeLabels(c).map(l => <span key={l} className="pill pill--muted ai-label" aria-label={l}> {l}</span>)}</td><td>{c.madeWith}</td><td>{sizeText(c.size)}</td><td><Status s={c.status} /></td></tr>)}
        </tbody></table></div>}
      <p className="muted small">Ad videos follow the same safety and ASCI rules; AI-made ads keep the “Made with AI” label, and it can’t be removed.</p>
    </div>
  );
}
