import { useEffect, useState, type FormEvent } from 'react';
import { Logo } from './brand';
import { LookPicker } from './looks';
import {
  api, ApiError, download, CATEGORIES, CTAS, FORMATS, TEXT_STYLES, OBJECTIVES, PLACEMENTS, HUSH_PLACEMENTS, WEB_APP_URL, day, fromIstInput, mediaSrc, uploadMedia, num, rupees, saveBlob, setToken, toCsv, toIstInput, when,
  type Advertiser, type Billing, type Campaign, type Creative, type Invoice, type Lead, type Report,
} from './api';
import { Empty, Field, FormError, Gate, Stat, Status, useAction, useLoad } from './ui';
import { HelpCenter } from './help';
import { toXlsx, printPdf } from './exporters';
import { CaptionHelper, SizePicker, cropImage, SIZES, type SizeKey } from './creativeTools';
const dailyRows = (c: { byDay: { day: string; impressions: number; clicks: number; spend: number }[] }) => c.byDay.map(r => ({ day: r.day, impressions: r.impressions, clicks: r.clicks, spend_inr: +(r.spend / 100).toFixed(2) }));
import { LocationPanel, RadiusPicker, TargetingExtra, emptyExtra, extraToTargeting, type ExtraTargeting } from './extra';
import { go } from './router';

const SUPPORT = 'support@dendo.store';

// ================= sign in (shared VibeLoop identity: account · one-time code · Google) =================
type SignInRes = { token?: string; mfaRequired?: boolean; mfaTicket?: string };
declare global { interface Window { google?: any } }   // Google Identity Services, loaded only when the admin switched Google sign-in on

export function SignIn() {
  const [tab, setTab] = useState<'account' | 'otp' | 'google'>('account');
  const [email, setEmail] = useState(''); const [password, setPassword] = useState('');
  const [ident, setIdent] = useState(''); const [otp, setOtp] = useState(''); const [sent, setSent] = useState(false);
  const [ticket, setTicket] = useState<string | null>(null); const [code, setCode] = useState('');
  const [g, setG] = useState<{ enabled: boolean; clientId: string | null } | null>(null); const [gNote, setGNote] = useState<string | null>(null);
  const a = useAction();
  const done = (r: SignInRes) => { if (r.mfaRequired && r.mfaTicket) setTicket(r.mfaTicket); else if (r.token) setToken(r.token); };
  useEffect(() => { api<{ enabled: boolean; clientId: string | null }>('/auth/google/config').then(setG).catch(() => setG({ enabled: false, clientId: null })); }, []);
  useEffect(() => {   // render the official Google button only on the Google tab, only when switched on
    if (tab !== 'google' || !g?.enabled || !g.clientId) return;
    const mount = () => {
      const el = document.getElementById('g-btn'); if (!el || !window.google?.accounts?.id) return;
      window.google.accounts.id.initialize({ client_id: g.clientId, callback: (resp: { credential: string }) => a.run(async () => {
        try { done(await api<SignInRes>('/auth/google', { method: 'POST', body: { idToken: resp.credential } })); }
        catch (e) { if (e instanceof ApiError && e.status === 404) { setGNote('No VibeLoop account uses this Google email yet. Create one in Glow on the web first, then sign in here.'); return; } throw e; }
      }) });
      window.google.accounts.id.renderButton(el, { theme: 'outline', size: 'large', text: 'signin_with', shape: 'pill', width: 300 });
    };
    if (window.google?.accounts?.id) { mount(); return; }
    const s = document.createElement('script'); s.src = 'https://accounts.google.com/gsi/client'; s.async = true; s.onload = mount; document.head.appendChild(s);
  }, [tab, g]);  // eslint-disable-line react-hooks/exhaustive-deps

  const submit = (e: FormEvent) => {
    e.preventDefault();
    a.run(async () => {
      if (ticket) { done(await api<SignInRes>('/auth/mfa/verify', { method: 'POST', body: { ticket, code: code.trim() } })); return; }
      if (tab === 'account') { done(await api<SignInRes>('/auth/login', { method: 'POST', body: { email, password } })); return; }
      if (tab === 'otp' && !sent) { await api('/auth/otp/request', { method: 'POST', body: { identifier: ident.trim() } }); setSent(true); return; }
      if (tab === 'otp') done(await api<SignInRes>('/auth/otp/verify', { method: 'POST', body: { identifier: ident.trim(), code: otp.trim() } }));
    });
  };
  const tabs: [typeof tab, string][] = [['account', 'VibeLoop account'], ['otp', 'One-time code'], ...(g?.enabled ? [['google', 'Google'] as [typeof tab, string]] : [])];
  return (
    <main className="auth" id="main">
      <div className="auth__glow" aria-hidden /><LookPicker />
      <form className="card auth__card rise" onSubmit={submit} aria-labelledby="auth-h">
        <p className="brand brand--lg"><Logo size={36} /> <span>VibeLoop <b>Adforge</b></span></p>
        <h1 id="auth-h"><svg className="signin-lock" width="22" height="22" viewBox="0 0 32 32" aria-hidden="true"><path className="shackle" d="M10 14v-4a6 6 0 0 1 12 0v4" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round"/><rect x="7" y="14" width="18" height="13" rx="3" fill="currentColor" opacity=".85"/></svg>{ticket ? 'Enter your 2-step code' : 'Sign in to advertise on Glow'}</h1>
        <p className="muted">One VibeLoop account for everything. There is no separate advertiser password.</p>
        {!ticket && <div className="tabs" role="tablist" aria-label="How to sign in">{tabs.map(([k, label]) =>
          <button key={k} type="button" role="tab" aria-selected={tab === k} className={'tab' + (tab === k ? ' tab--on' : '')} onClick={() => { setTab(k); a.setErr(null); setGNote(null); }}>{label}</button>)}</div>}
        {ticket ? (
          <Field label="6-digit code or backup code"><input value={code} onChange={e => setCode(e.target.value)} inputMode="numeric" autoComplete="one-time-code" required autoFocus /></Field>
        ) : tab === 'account' ? (<>
          <Field label="Email or @handle"><input value={email} onChange={e => setEmail(e.target.value)} autoComplete="username" required autoFocus /></Field>
          <Field label="Password"><input type="password" value={password} onChange={e => setPassword(e.target.value)} autoComplete="current-password" required /></Field>
        </>) : tab === 'otp' ? (<>
          <Field label="Mobile number (+91) or email" hint="We send a 6-digit code. Indian mobile numbers only."><input value={ident} onChange={e => { setIdent(e.target.value); setSent(false); }} autoComplete="username" inputMode="email" required autoFocus /></Field>
          {sent && <Field label="6-digit code" hint="Didn't get it? Wait a moment, then send again."><input value={otp} onChange={e => setOtp(e.target.value)} inputMode="numeric" autoComplete="one-time-code" maxLength={6} required autoFocus /></Field>}
        </>) : (
          <div className="gbox">{g?.clientId ? <div id="g-btn" /> : <p className="muted">Google sign-in isn't available right now.</p>}
            {gNote && <p className="notice small">{gNote} <a href={`${WEB_APP_URL}?space=glow`}>Open Glow on the web</a></p>}</div>
        )}
        <FormError err={a.err} />
        {tab !== 'google' || ticket ? <button className="btn btn--primary btn--block" disabled={a.busy}>{a.busy ? 'Please wait…' : ticket ? 'Verify' : tab === 'otp' && !sent ? 'Send code' : 'Sign in'}</button> : null}
        {ticket && <button type="button" className="btn btn--link" onClick={() => { setTicket(null); setCode(''); }}>Start again</button>}
        {tab === 'otp' && sent && !ticket && <button type="button" className="btn btn--link" onClick={() => { setSent(false); setOtp(''); }}>Send a new code</button>}
        <p className="muted small">New to VibeLoop, or forgot your password? <a href={`${WEB_APP_URL}?space=glow`}>Open Glow on the web</a> to create an account or reset it, then come back here.
          Ads never appear inside private chats or calls; Hush placements run only where VibeLoop admins switch them on.</p>
      </form>
    </main>
  );
}

// ================= business account =================
const EMPTY_ADV = { businessName: '', legalName: '', email: '', phone: '', category: 'other', website: '', address: '', taxId: '', representative: '' };
export function Onboard({ done }: { done: () => void }) {
  const [f, setF] = useState(EMPTY_ADV); const a = useAction();
  const set = (k: keyof typeof EMPTY_ADV) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  return (
    <section className="page narrow">
      <h1>Create your business account</h1>
      <p className="muted">For adults (18+) only. Staff review your business before you can add funds or submit campaigns. Verification is a review, not a purchase.</p>
      <form className="card grid2" onSubmit={e => { e.preventDefault(); a.run(async () => { await api('/business/account', { method: 'POST', body: f }); done(); }); }}>
        <Field label="Business name *"><input value={f.businessName} onChange={set('businessName')} required minLength={2} maxLength={120} /></Field>
        <Field label="Legal name"><input value={f.legalName} onChange={set('legalName')} maxLength={160} /></Field>
        <Field label="Business email *"><input type="email" value={f.email} onChange={set('email')} required /></Field>
        <Field label="Phone"><input type="tel" value={f.phone} onChange={set('phone')} maxLength={30} /></Field>
        <Field label="Category *"><select value={f.category} onChange={set('category')}>{CATEGORIES.map(c => <option key={c}>{c}</option>)}</select></Field>
        <Field label="Website" hint="https:// only"><input type="url" value={f.website} onChange={set('website')} pattern="https://.*" /></Field>
        <Field label="Address"><input value={f.address} onChange={set('address')} maxLength={300} /></Field>
        <Field label="GSTIN / PAN"><input value={f.taxId} onChange={set('taxId')} maxLength={40} /></Field>
        <Field label="Authorised representative"><input value={f.representative} onChange={set('representative')} maxLength={120} /></Field>
        <div className="span2"><FormError err={a.err} /><button className="btn btn--primary" disabled={a.busy}>{a.busy ? 'Creating…' : 'Create business account'}</button></div>
      </form>
    </section>
  );
}

type Brand = { id: string; name: string; verified?: boolean; status: string; website?: string };
/** Vibe Reach A01 (#490): several brands under one business. Hidden on servers without /business/brands. */
function Brands() {
  const q = useLoad(() => api<Brand[]>('/business/brands').catch(e => { if (e instanceof ApiError && (e.status === 404 || e.status === 405)) return null as unknown as Brand[]; throw e; }), []);
  const a = useAction(); const [name, setName] = useState(''); const [edit, setEdit] = useState<{ id: string; name: string } | null>(null);
  if (q.data === null && !q.loading) return null;
  return (
    <div className="card">
      <h2 style={{ marginTop: 0 }}>Brands</h2>
      <p className="muted small">Run ads under different brand names from this business. “Verified by VibeLoop” appears only after VibeLoop checks a brand — it can't be bought.</p>
      <Gate q={q}>{rows => <>{rows.length ? <ul className="list">{rows.map(b => <li key={b.id}>
        {edit?.id === b.id ? <span className="row"><input value={edit.name} onChange={e => setEdit({ ...edit, name: e.target.value })} aria-label="Brand name" maxLength={120} />
          <button className="btn" disabled={a.busy || edit.name.trim().length < 2} onClick={() => a.run(async () => { await api(`/business/brands/${b.id}`, { method: 'PUT', body: { name: edit.name.trim(), website: b.website ?? '' } }); setEdit(null); q.reload(); })}>Save</button>
          <button className="btn btn--link" onClick={() => setEdit(null)}>Cancel</button></span>
          : <><b>{b.name}</b> {b.verified ? <span className="pill pill--ok">verified by VibeLoop</span> : null} <Status s={b.status} />
            {b.status !== 'archived' && <> <button className="btn btn--link" onClick={() => setEdit({ id: b.id, name: b.name })}>Rename</button>
              <button className="btn btn--link" disabled={a.busy} onClick={() => { if (window.confirm(`Archive brand “${b.name}”? Running campaigns keep their records.`)) a.run(async () => { await api(`/business/brands/${b.id}/archive`, { method: 'POST' }); q.reload(); }); }}>Archive</button></>}</>}
      </li>)}</ul> : <p className="small">No extra brands yet — ads show your business name.</p>}</>}</Gate>
      <form className="row" onSubmit={e => { e.preventDefault(); a.run(async () => { await api('/business/brands', { method: 'POST', body: { name: name.trim() } }); setName(''); q.reload(); }); }}>
        <input value={name} onChange={e => setName(e.target.value)} placeholder="New brand name" aria-label="New brand name" minLength={2} maxLength={120} required />
        <button className="btn" disabled={a.busy}>Add brand</button></form>
      <FormError err={a.err} />
    </div>
  );
}

export function Profile({ adv }: { adv: Advertiser }) {
  return (
    <section className="page">
      <h1>Business profile</h1>
      <div className="card">
        <p><Status s={adv.status} /> {adv.reviewNote && <span className="muted">— {adv.reviewNote}</span>}</p>
        <dl className="dl">
          {([['Business', adv.businessName], ['Legal name', adv.legalName], ['Email', adv.email], ['Phone', adv.phone], ['Category', adv.category], ['Website', adv.website],
            ['Address', adv.address], ['Tax ID', adv.taxId], ['Representative', adv.representative], ['Created', when(adv.at)]] as const).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v || '—'}</dd></div>)}
        </dl>
        {adv.status !== 'verified' && <p className="muted small">Verification is done by VibeLoop staff. To change details or ask about the review, email <a href={`mailto:${SUPPORT}`}>{SUPPORT}</a>.</p>}
      </div>
      <Brands />
    </section>
  );
}

// ================= dashboard =================
export function Dashboard({ adv }: { adv: Advertiser }) {
  const q = useLoad(() => api<Campaign[]>('/business/campaigns'), []);
  return (
    <section className="page">
      <div className="hero rise">
        <p className="help__eyebrow">Adforge · VibeLoop Ads Manager</p>
        <h1>{adv.businessName}</h1>
        <p className="help__lead">Reach people on Glow near you — pay only for what's delivered, within your budget.</p>
        <div className="hero__tiles">
          {[['/campaigns/new', '🚀', 'New campaign', 'Quick setup in 3 steps'], ['/forms', '📝', 'Get leads', 'Forms, QR and group joins'], ['/analytics', '📊', 'Reports', 'Excel, PDF, CSV'], ['/support', '💡', 'Help', 'Do, don\'t, FAQ, guide']].map(([to, ic, t, d]) =>
            <button key={to} type="button" className="hero__tile" onClick={() => go(to)}><span aria-hidden="true">{ic}</span><b>{t}</b><small>{d}</small></button>)}
        </div>
      </div>
      {adv.status !== 'verified' && <div className="notice">Your business is <b>{adv.status}</b>. You can draft campaigns now; adding funds and submitting wait for staff verification.</div>}
      <Gate q={q}>{cs => {
        const live = cs.filter(c => c.status === 'active' || c.status === 'approved');
        const spent = cs.reduce((s, c) => s + c.spent, 0), imp = cs.reduce((s, c) => s + c.impressions, 0), clk = cs.reduce((s, c) => s + c.clicks, 0);
        return (<>
          <div className="stats">
            <Stat label="Ad wallet" value={rupees(adv.wallet)} note="Prepaid, credited only after the payment provider confirms" />
            <Stat label="Running / scheduled" value={live.length} />
            <Stat label="Total spend" value={rupees(spent)} />
            <Stat label="Impressions" value={num(imp)} note={`Clicks ${num(clk)}${imp ? ` · CTR ${(clk / imp * 100).toFixed(2)}%` : ''}`} />
          </div>
          <h2>Recent campaigns</h2>
          {cs.length ? <CampaignTable cs={cs.slice(0, 5)} /> : <Empty title="No campaigns yet"><p>Create a draft — nothing is charged until it is approved and delivers.</p></Empty>}
        </>);
      }}</Gate>
    </section>
  );
}

// ================= campaigns =================
function CampaignTable({ cs }: { cs: Campaign[] }) {
  return (
    <div className="table-wrap"><table>
      <thead><tr><th scope="col">Campaign</th><th scope="col">Status</th><th scope="col">Budget</th><th scope="col">Spent</th><th scope="col">Impr.</th><th scope="col">CTR</th><th scope="col">Dates (IST)</th></tr></thead>
      <tbody>{cs.map(c => (
        <tr key={c.id}><td><a href={`#/campaigns/${c.id}`}>{c.name}</a><div className="muted small">{c.objective.replace('_', ' ')} · {c.pricing.toUpperCase()}</div></td>
          <td><Status s={c.status} /></td><td>{rupees(c.budget)}</td><td>{rupees(c.spent)}</td><td>{num(c.impressions)}</td>
          <td>{c.ctr == null ? '—' : `${(c.ctr * 100).toFixed(2)}%`}</td><td className="small">{day(c.startAt)} – {day(c.endAt)}</td></tr>))}</tbody>
    </table></div>
  );
}

export function Campaigns() {
  const q = useLoad(() => api<Campaign[]>('/business/campaigns'), []);
  const [filter, setFilter] = useState('all');
  return (
    <section className="page">
      <div className="page__head"><h1>Campaigns</h1><button className="btn btn--primary" onClick={() => go('/campaigns/new')}>New campaign</button></div>
      <div className="tabs" role="tablist" aria-label="Filter campaigns">
        {['all', 'draft', 'pending', 'active', 'paused', 'completed'].map(s => <button key={s} role="tab" aria-selected={filter === s} className={filter === s ? 'on' : ''} onClick={() => setFilter(s)}>{s === 'pending' ? 'in review' : s}</button>)}
      </div>
      <Gate q={q}>{cs => {
        const rows = filter === 'all' ? cs : cs.filter(c => c.status === filter || (filter === 'active' && c.status === 'approved') || (filter === 'draft' && (c.status === 'changes' || c.status === 'rejected')));
        return rows.length ? <CampaignTable cs={rows} /> : <Empty title={filter === 'all' ? 'No campaigns yet' : 'Nothing here'} />;
      }}</Gate>
    </section>
  );
}

type Draft = { name: string; type: string; objective: string; postId: string; url: string; pricing: string; budget: string; dailyCap: string; start: string; end: string;
  countries: string; interests: string; adultsOnly: boolean; placements: string[]; extra: ExtraTargeting; androidUrl: string; iosUrl: string; brandId: string };
const toDraft = (c?: Campaign): Draft => {
  const now = Date.now() + 3600_000;
  const qs = new URLSearchParams(location.hash.split('?')[1] ?? '');
  return { name: c?.name ?? '', type: c?.type ?? (qs.get('post') ? 'sponsored_post' : 'profile_promotion'), objective: c?.objective ?? qs.get('objective') ?? 'reach', postId: c?.postId ?? qs.get('post') ?? '', url: String(c?.creative?.url ?? ''),
    pricing: c?.pricing ?? 'cpm', budget: c ? String(c.budget / 100) : '500', dailyCap: c?.dailyCap ? String(c.dailyCap / 100) : '',
    start: toIstInput(c?.startAt ?? now), end: toIstInput(c?.endAt ?? now + 7 * 86_400_000),
    countries: ((c?.targeting?.countries as string[]) ?? ['IN']).join(', '), interests: ((c?.targeting?.interests as string[]) ?? []).join(', '),
    adultsOnly: Boolean(c?.targeting?.adultsOnly), placements: c?.placements ?? ['feed'], extra: emptyExtra(c?.targeting),
    androidUrl: String(c?.creative?.androidUrl ?? ''), iosUrl: String(c?.creative?.iosUrl ?? ''), brandId: String(c?.creative?.brandId ?? '') };
};
const STEPS = ['Objective', 'Audience', 'Budget & schedule', 'Review'] as const;

export function CampaignWizard({ existing, adv, copyOf }: { existing?: Campaign; adv: Advertiser; copyOf?: Campaign }) {
  const [d, setD] = useState<Draft>(() => { const x = toDraft(existing ?? copyOf); return copyOf ? { ...x, name: `${copyOf.name} (copy)`.slice(0, 120) } : x; });
  const [step, setStep] = useState(0); const a = useAction();
  // Vibe Reach §06: Quick = objective → budget → review (audience defaults: India, 18+ off, feed); Advanced = every step
  const [mode, setMode] = useState<'quick' | 'advanced'>(existing || copyOf ? 'advanced' : 'quick');
  const order = mode === 'quick' ? [0, 2, 3] : [0, 1, 2, 3];
  const nextStep = () => setStep(order[Math.min(order.indexOf(step) + 1, order.length - 1)]);
  // HGV2-25 (#313) helpers — optional: older servers answer 404 and the wizard works without them
  const tpl = useLoad(() => api<{ templates: { objective: string; name: string; pricing: string; placements: string[]; targeting: Record<string, unknown> }[] }>('/business/campaigns/templates').catch(() => ({ templates: [] })), []);
  const aud = useLoad(() => api<{ id: string; name: string; targeting: Record<string, unknown> }[]>('/business/audiences').catch(() => []), []);
  const brands = useLoad(() => api<Brand[]>('/business/brands').then(r => r.filter(b => b.status !== 'archived')).catch(() => [] as Brand[]), []);  // Vibe Reach A01 (#490)
  const [est, setEst] = useState<{ estimate: number | null; atLeast: string | null; note: string } | null>(null);
  const set = <K extends keyof Draft>(k: K, v: Draft[K]) => setD({ ...d, [k]: v });
  const list = (s: string) => s.split(',').map(x => x.trim()).filter(Boolean);
  const budget = Math.round(Number(d.budget) * 100), cap = d.dailyCap ? Math.round(Number(d.dailyCap) * 100) : null;
  const body = () => ({ name: d.name.trim(), type: d.type, objective: d.objective, postId: d.type === 'sponsored_post' ? d.postId.trim() || null : null,
    creative: { ...(d.url ? { url: d.url.trim() } : {}), ...(d.brandId ? { brandId: d.brandId } : {}), ...(d.objective === 'app_installs' ? { ...(d.androidUrl ? { androidUrl: d.androidUrl.trim() } : {}), ...(d.iosUrl ? { iosUrl: d.iosUrl.trim() } : {}) } : {}) }, pricing: d.pricing, budget, dailyCap: cap, startAt: fromIstInput(d.start), endAt: fromIstInput(d.end),
    targeting: { countries: list(d.countries).map(x => x.toUpperCase()), interests: list(d.interests), adultsOnly: d.adultsOnly, ...extraToTargeting(d.extra) }, placements: d.placements });
  const save = () => a.run(async () => {
    // Vibe Reach §06: a material change to a campaign that was reviewed goes back to review; show the money difference first
    if (existing && (budget !== existing.budget || (cap ?? null) !== (existing.dailyCap ?? null))) {
      const diff = budget - existing.budget;
      if (!window.confirm(`Budget ${rupees(existing.budget)} → ${rupees(budget)} (${diff >= 0 ? '+' : '−'}${rupees(Math.abs(diff))})${(cap ?? null) !== (existing.dailyCap ?? null) ? `, daily cap ${rupees(existing.dailyCap)} → ${rupees(cap)}` : ''}.\n\nNothing is charged now. When you resubmit, the new budget must be available in your wallet, and you're only charged for real delivery. Continue?`)) return;
    }
    const c = existing ? await api<Campaign>(`/business/campaigns/${existing.id}`, { method: 'PUT', body: body() }) : await api<Campaign>('/business/campaigns', { method: 'POST', body: body() });
    go(`/campaigns/${c.id}`);
  });
  const minBudget = adv.policy?.minBudget;
  return (
    <section className="page narrow">
      <h1>{existing ? `Edit “${existing.name}”` : 'New campaign'}</h1>
      {!existing && <div className="tabs" role="tablist" aria-label="Setup mode">{(['quick', 'advanced'] as const).map(m => <button key={m} type="button" role="tab" aria-selected={mode === m} className={mode === m ? 'on' : ''} onClick={() => { setMode(m); if (m === 'quick' && step === 1) setStep(2); }}>{m === 'quick' ? 'Quick setup' : 'Advanced'}</button>)}</div>}
      <ol className="steps" aria-label="Steps">{STEPS.map((s, i) => !order.includes(i) ? null : <li key={s} aria-current={i === step ? 'step' : undefined} className={i === step ? 'on' : i < step ? 'done' : ''}><button type="button" onClick={() => setStep(i)}>{i + 1}. {s}</button></li>)}</ol>
      <form className="card" onSubmit={e => { e.preventDefault(); if (step < STEPS.length - 1) nextStep(); else save(); }}>
        {step === 0 && <>
          {!existing && tpl.data?.templates.length ? <div className="row" style={{ marginBottom: 12 }}>{tpl.data.templates.map(t => <button type="button" key={t.objective} className="btn" onClick={() => setD({ ...d, objective: t.objective, pricing: t.pricing, placements: t.placements, countries: ((t.targeting.countries as string[]) ?? ['IN']).join(', ') })}>{t.name}</button>)}</div> : null}
          {brands.data?.length ? <Field label="Brand" hint="Shown as the advertiser on the ad. Leave as your business if unsure."><select value={d.brandId} onChange={e => set('brandId', e.target.value)}><option value="">{adv.businessName}</option>{brands.data.map(b => <option key={b.id} value={b.id}>{b.name}{b.verified ? ' ✓' : ''}</option>)}</select></Field> : null}
          <Field label="Campaign name *"><input value={d.name} onChange={e => set('name', e.target.value)} required minLength={2} maxLength={120} /></Field>
          <Field label="What are you promoting?"><select value={d.type} onChange={e => set('type', e.target.value)}><option value="profile_promotion">Your Glow profile</option><option value="sponsored_post">One of your Glow posts</option></select></Field>
          {d.type === 'sponsored_post' && <Field label="Post ID *" hint="Open the post in Glow → Share → Copy ID. It must be your own visible post."><input value={d.postId} onChange={e => set('postId', e.target.value)} required maxLength={40} /></Field>}
          {mode === 'quick' && <div className="card card--flat"><LocationPanel x={d.extra} set={x => set('extra', x)} />{!d.extra.polygon && <RadiusPicker r={d.extra.radius} set={r => set('extra', { ...d.extra, radius: r })} />}</div>}
          <Field label="Objective"><select value={d.objective} onChange={e => set('objective', e.target.value)}>{OBJECTIVES.map(o => <option key={o} value={o}>{o.replace('_', ' ')}</option>)}</select></Field>
          <details className="more" open={mode === 'advanced' || !!d.url}><summary>More options <span className="muted small">(optional)</span></summary>
          <Field label="Landing page (optional)" hint="https:// only; checked by review"><input type="url" value={d.url} onChange={e => set('url', e.target.value)} pattern="https://.*" /></Field>
          </details>
          {d.objective === 'app_installs' && <div className="grid2">
            <Field label="Google Play link" hint="https://play.google.com/store/apps/details?id=…"><input type="url" value={d.androidUrl} onChange={e => set('androidUrl', e.target.value)} pattern="https://play\.google\.com/.*" /></Field>
            <Field label="App Store link" hint="https://apps.apple.com/…"><input type="url" value={d.iosUrl} onChange={e => set('iosUrl', e.target.value)} pattern="https://apps\.apple\.com/.*" /></Field>
          </div>}
        </>}
        {step === 1 && <>
          {aud.data?.length ? <Field label="Saved audiences"><select defaultValue="" onChange={e => { const p = aud.data!.find(x => x.id === e.target.value); if (p) setD({ ...d, countries: ((p.targeting.countries as string[]) ?? []).join(', '), interests: ((p.targeting.interests as string[]) ?? []).join(', '), adultsOnly: !!p.targeting.adultsOnly }); }}><option value="">Choose…</option>{aud.data.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></Field> : null}
          <Field label="Countries" hint="ISO codes, comma separated, e.g. IN"><input value={d.countries} onChange={e => set('countries', e.target.value)} /></Field>
          <Field label="Interests (max 10)" hint="Matches interests people chose themselves. Messages, moods, health and other sensitive data are never used."><input value={d.interests} onChange={e => set('interests', e.target.value)} /></Field>
          <label className="check"><input type="checkbox" checked={d.adultsOnly} onChange={e => set('adultsOnly', e.target.checked)} /> Adults (18+) only</label>
          {/* Hush placements are listed only when VibeLoop has switched at least one on (approved Hush ad-free policy otherwise) */}
          {(([['Glow', PLACEMENTS.map(p => [p, p])]] as [string, (readonly [string, string])[]][]).concat(HUSH_PLACEMENTS.some(([p]) => (adv.policy?.placements ?? []).includes(p)) ? [['Hush', HUSH_PLACEMENTS.map(x => [x[0], x[1]] as const)]] : [])).map(([app, opts]) => (
            <fieldset key={app} className="field"><legend className="field__label">{app} placements</legend>
              {opts.map(([p, label]) => { const on = (adv.policy?.placements ?? ['feed', 'explore']).includes(p);  // admin policy decides what's offered
                return <label key={p} className="check" style={on ? undefined : { opacity: 0.6 }}><input type="checkbox" disabled={!on} checked={on && d.placements.includes(p)} onChange={e => set('placements', e.target.checked ? [...d.placements, p] : d.placements.filter(x => x !== p))} /> {label}{on ? '' : ' — Turned off by VibeLoop'}</label>; })}
            </fieldset>))}
          <TargetingExtra x={d.extra} set={x => set('extra', x)} />
          <p className="muted small">Ads never appear inside conversations, calls or locked chats, and never use messages, contacts or other private data. Hush placements are billed and reported separately. Under-18s never see ads targeted to them.</p>
          <div className="row">
            <button type="button" className="btn" onClick={() => api<typeof est>('/business/campaigns/estimate', { method: 'POST', body: { targeting: { countries: list(d.countries).map(x => x.toUpperCase()), interests: list(d.interests), adultsOnly: d.adultsOnly } } }).then(setEst).catch(() => setEst({ estimate: null, atLeast: null, note: 'Estimates are not available on this server yet.' }))}>Estimate audience</button>
            <button type="button" className="btn btn--link" onClick={() => { const name = window.prompt('Name this audience'); if (name && name.trim().length >= 2) api('/business/audiences', { method: 'POST', body: { name: name.trim(), targeting: { countries: list(d.countries).map(x => x.toUpperCase()), interests: list(d.interests), adultsOnly: d.adultsOnly } } }).then(aud.reload).catch(() => undefined); }}>Save as audience</button>
          </div>
          {est ? <p className="small" role="status">{est.estimate != null ? `About ${num(est.estimate)} accounts match today.` : est.atLeast ? `Fewer than ${est.atLeast.replace(/^fewer than /, '')} accounts match — too few to show.` : ''} <span className="muted">{est.note}</span></p> : null}
        </>}
        {step === 2 && <>
          <Field label="Total budget (₹) *" hint={minBudget ? `Minimum ${rupees(minBudget)}` : undefined}><input type="number" min={1} step="0.01" value={d.budget} onChange={e => set('budget', e.target.value)} required /></Field>
          <details className="more" open={mode === 'advanced'}><summary>More options <span className="muted small">(optional — pricing, daily cap, dates; sensible defaults are already set)</span></summary>
          <Field label="Pricing"><select value={d.pricing} onChange={e => set('pricing', e.target.value)}><option value="cpm">Pay per 1,000 impressions (CPM)</option><option value="fixed">Fixed budget</option></select></Field>
          <Field label="Daily cap (₹, optional)"><input type="number" min={1} step="0.01" value={d.dailyCap} onChange={e => set('dailyCap', e.target.value)} /></Field>
          <div className="grid2">
            <Field label="Starts (IST)"><input type="datetime-local" value={d.start} onChange={e => set('start', e.target.value)} required /></Field>
            <Field label="Ends (IST)" hint="At most 90 days"><input type="datetime-local" value={d.end} onChange={e => set('end', e.target.value)} required /></Field>
          </div>
          </details>
        </>}
        {step === 3 && <div>
          <h2>Review</h2>
          <dl className="dl">
            <div><dt>Name</dt><dd>{d.name || '—'}</dd></div><div><dt>Promoting</dt><dd>{d.type === 'sponsored_post' ? `Post ${d.postId}` : 'Your profile'}</dd></div>
            <div><dt>Objective</dt><dd>{d.objective}</dd></div><div><dt>Placements</dt><dd>{d.placements.join(', ') || '—'}</dd></div>
            <div><dt>Audience</dt><dd>{d.countries || 'any'}{d.interests && ` · ${d.interests}`}{d.adultsOnly && ' · 18+'}</dd></div>
            <div><dt>Budget</dt><dd>{rupees(budget)} {d.pricing.toUpperCase()}{cap ? ` · daily cap ${rupees(cap)}` : ''}</dd></div>
            <div><dt>Schedule</dt><dd>{d.start.replace('T', ' ')} → {d.end.replace('T', ' ')} IST</dd></div>
          </dl>
          <div className="notice">Saving creates a <b>draft</b> — nothing is charged. When you submit, the budget must be available in your ad wallet; spend is charged only for real, valid delivery, and unspent budget stays in your wallet. Reach and clicks are estimates, never guaranteed. The CPM rate is locked when staff approve.</div>
        </div>}
        <FormError err={a.err} />
        <div className="row">
          {step > 0 && <button type="button" className="btn" onClick={() => setStep(order[Math.max(order.indexOf(step) - 1, 0)])}>Back</button>}
          <span className="grow" />
          <button type="button" className="btn btn--link" onClick={() => go(existing ? `/campaigns/${existing.id}` : '/campaigns')}>Cancel</button>
          <button className="btn btn--primary" disabled={a.busy}>{step < STEPS.length - 1 ? 'Next' : a.busy ? 'Saving…' : existing ? 'Save changes' : 'Save draft'}</button>
        </div>
      </form>
    </section>
  );
}

/** Vibe Reach §06 duplicate: a new draft with the same settings (creatives are copied from the library separately). */
export function CampaignDuplicate({ id, adv }: { id: string; adv: Advertiser }) {
  const q = useLoad(() => api<Report>(`/business/campaigns/${id}/report`), [id]);
  return <Gate q={q}>{c => <CampaignWizard adv={adv} copyOf={c} />}</Gate>;
}

export function CampaignEdit({ id, adv }: { id: string; adv: Advertiser }) {
  const q = useLoad(() => api<Report>(`/business/campaigns/${id}/report`), [id]);
  return <Gate q={q}>{c => ['draft', 'changes', 'rejected'].includes(c.status) ? <CampaignWizard existing={c} adv={adv} />
    : <section className="page"><Empty title="This campaign can’t be edited">Only drafts or campaigns sent back for changes can be edited. Pause it, or create a new one.</Empty></section>}</Gate>;
}

export function CampaignDetail({ id }: { id: string }) {
  const q = useLoad(() => api<Report>(`/business/campaigns/${id}/report`), [id]);
  const a = useAction();
  const act = (action: string) => a.run(async () => { await api(`/business/campaigns/${id}/${action}`, { method: 'POST' }); q.reload(); });
  return (
    <Gate q={q}>{c => (
      <section className="page">
        <p><a href="#/campaigns">← Campaigns</a> · <a href={`#/campaigns/${c.id}/preview`}>Full-screen preview</a></p>
        <div className="page__head"><h1>{c.name} <Status s={c.status} /></h1>
          <div className="row">
            <button className="btn" onClick={() => go(`/campaigns/${id}/duplicate`)}>Duplicate</button>
            {['draft', 'changes', 'rejected'].includes(c.status) && <><button className="btn" onClick={() => go(`/campaigns/${id}/edit`)}>Edit</button><button className="btn btn--primary" disabled={a.busy} onClick={() => act('submit')}>Submit for review</button></>}
            {['approved', 'active'].includes(c.status) && <button className="btn" disabled={a.busy} onClick={() => act('pause')}>Pause</button>}
            {c.status === 'paused' && <button className="btn btn--primary" disabled={a.busy} onClick={() => act('resume')}>Resume</button>}
            {!['completed', 'cancelled'].includes(c.status) && <button className="btn btn--danger" disabled={a.busy} onClick={() => { if (window.confirm('Stop this campaign for good? Unspent budget stays in your wallet.')) act('cancel'); }}>Stop</button>}
          </div>
        </div>
        <FormError err={a.err} />
        {c.reviewNote && <div className="notice">Reviewer note: {c.reviewNote}</div>}
        <div className="stats">
          <Stat label="Spent" value={rupees(c.spent)} note={`of ${rupees(c.budget)} · ${rupees(c.remaining)} left`} />
          <Stat label="Impressions" value={num(c.impressions)} />
          <Stat label="Unique reach" value={num(c.reach)} note={c.reachNote} />
          <Stat label="Clicks" value={num(c.clicks)} note={c.ctr == null ? undefined : `CTR ${(c.ctr * 100).toFixed(2)}%`} />
          {c.refunded > 0 && <Stat label="Refunded" value={rupees(c.refunded)} />}
        </div>
        <h2>By day (IST)</h2>
        {c.byDay.length ? (<>
          <div className="table-wrap"><table><thead><tr><th scope="col">Day</th><th scope="col">Impressions</th><th scope="col">Clicks</th><th scope="col">Spend</th></tr></thead>
            <tbody>{c.byDay.map(r => <tr key={r.day}><td>{r.day}</td><td>{num(r.impressions)}</td><td>{num(r.clicks)}</td><td>{rupees(r.spend)}</td></tr>)}</tbody></table></div>
          <button className="btn" onClick={() => download(`/business/campaigns/${c.id}/report.csv`, `campaign-${c.id}-report.csv`).catch(() => undefined)}>Full report CSV</button>
          <button className="btn" onClick={() => saveBlob(new Blob([toCsv(c.byDay.map(r => ({ ...r, spend_inr: (r.spend / 100).toFixed(2), spend: undefined })))], { type: 'text/csv' }), `campaign-${c.id}-daily.csv`)}>Export CSV</button>
          <button className="btn" onClick={() => saveBlob(toXlsx(dailyRows(c), 'Daily'), `campaign-${c.id}-daily.xlsx`)}>Excel</button>
          <button className="btn" onClick={() => printPdf(`Campaign report — ${c.name}`, dailyRows(c), `Unique reach ${c.reach}`)}>PDF</button>
        </>) : <Empty title="No delivery yet">Numbers appear once the campaign is approved and starts showing.</Empty>}
        {(c as any).devices && <div className="card card--flat"><h3>Reached people by device</h3><div className="stats">
          {(['android', 'ios', 'web', 'unknown'] as const).map(k => <Stat key={k} label={{ android: 'Android', ios: 'iPhone', web: 'Web', unknown: 'Unknown' }[k]} value={num((c as any).devices[k] ?? 0)} />)}</div>
          <p className="muted small">{(c as any).devicesNote}</p></div>}
        {(c as any).conversions && Object.keys((c as any).conversions).length > 0 && <div className="card card--flat"><h3>Measured results</h3><div className="stats">
          {Object.entries((c as any).conversions as Record<string, number>).map(([k, v]) => <Stat key={k} label={k.replace('_', ' ')} value={num(v)} />)}</div>
          <p className="muted small">{(c as any).conversionsNote}</p></div>}
        <DeliveryCard id={c.id} />
        <p className="muted small">{c.metricsNote}</p>
        <Creatives campaign={c} />
        <Versions id={c.id} />
        <h2>Settings</h2>
        <dl className="dl">
          <div><dt>Schedule</dt><dd>{when(c.startAt)} → {when(c.endAt)}</dd></div><div><dt>Placements</dt><dd>{c.placements.join(', ')}</dd></div>
          <div><dt>Pricing</dt><dd>{c.pricing.toUpperCase()}{c.cpmRate ? ` · locked CPM ${rupees(c.cpmRate)}` : ''}{c.dailyCap ? ` · daily cap ${rupees(c.dailyCap)}` : ''}</dd></div>
          <div><dt>Audience</dt><dd>{((c.targeting.countries as string[]) ?? []).join(', ') || 'Any country'}{((c.targeting.interests as string[]) ?? []).length ? ` · ${(c.targeting.interests as string[]).join(', ')}` : ''}{c.targeting.adultsOnly ? ' · 18+ only' : ''}</dd></div>
        </dl>
      </section>
    )}</Gate>
  );
}

/** HGV2-25 (#313): what changed, when and by whom. Hidden on servers without it. */
function Versions({ id }: { id: string }) {
  const q = useLoad(() => api<{ n: number; action: string; by: string; note: string; at: number }[]>(`/business/campaigns/${id}/versions`).catch(() => []), [id]);
  if (!q.data?.length) return null;
  return (<>
    <h2>History</h2>
    <div className="table-wrap"><table><thead><tr><th scope="col">#</th><th scope="col">What</th><th scope="col">Who</th><th scope="col">When (IST)</th><th scope="col">Note</th></tr></thead>
      <tbody>{q.data.map(v => <tr key={v.n}><td>{v.n}</td><td>{v.action}</td><td>{v.by}</td><td>{when(v.at)}</td><td className="small">{v.note || '—'}</td></tr>)}</tbody></table></div>
  </>);
}

/** HGV2-25 (#313) creative library: every creative across your campaigns; copy one into another campaign (it's reviewed again). */
export function Library() {
  const q = useLoad(() => api<Creative[]>('/business/creatives').catch(e => { if (e instanceof ApiError && (e.status === 404 || e.status === 405)) return [] as Creative[]; throw e; }), []);
  const cs = useLoad(() => api<Campaign[]>('/business/campaigns'), []);
  const a = useAction(); const [msg, setMsg] = useState<string | null>(null);
  return (
    <section className="page">
      <h1>Creative library</h1>
      <Gate q={q}>{list => !list.length ? <Empty title="No creatives yet">Creatives you add to campaigns appear here.</Empty> : (
        <div className="cards">{list.map(cr => (
          <article key={cr.id} className="card creative">
            <div className="creative__preview"><span className="sponsored">Sponsored</span>{cr.media?.[0]?.url && <img src={mediaSrc(cr.media[0].url)} alt="" loading="lazy" />}<b>{cr.title || '(no headline)'}</b><p>{cr.body}</p></div>
            <p><Status s={cr.status} /> <span className="muted small">{cr.format.replace('_', ' ')}</span></p>
            <Field label="Use in campaign"><select defaultValue="" onChange={e => { const cid = e.target.value; if (cid) a.run(async () => { await api(`/business/creatives/${cr.id}/copy`, { method: 'POST', body: { campaignId: cid } }); setMsg('Copied as a draft — submit it for review in that campaign.'); }); }}>
              <option value="">Choose a campaign…</option>{(cs.data ?? []).filter(c => ['draft', 'changes', 'rejected', 'approved', 'active', 'paused'].includes(c.status)).map(c => <option key={c.id} value={c.id}>{c.name}</option>)}</select></Field>
          </article>))}</div>)}</Gate>
      {msg && <p className="notice" role="status">{msg}</p>}<FormError err={a.err} />
    </section>
  );
}

// ================= creatives =================
function Creatives({ campaign }: { campaign: Campaign }) {
  const q = useLoad(() => api<Creative[] | { creatives: Creative[] }>(`/business/campaigns/${campaign.id}/creatives`).then(r => Array.isArray(r) ? r : r.creatives ?? []), [campaign.id]);
  const [open, setOpen] = useState(false);
  const a = useAction();
  const editable = !['completed', 'cancelled'].includes(campaign.status);
  return (<>
    <div className="page__head"><h2>Creatives</h2>{editable && <button className="btn" onClick={() => setOpen(!open)}>{open ? 'Close' : 'Add creative'}</button>}</div>
    {open && <CreativeForm cid={campaign.id} done={() => { setOpen(false); q.reload(); }} />}
    <FormError err={a.err} />
    <Gate q={q}>{list => list.length ? (
      <div className="cards">{list.map(cr => (
        <article key={cr.id} className="card creative">
          <div className="creative__preview" aria-label="Preview">
            <span className="sponsored">Sponsored</span>
            {cr.media?.[0]?.url && <img src={mediaSrc(cr.media[0].url)} alt="" loading="lazy" />}
            <b>{cr.title || '(no headline)'}</b><p>{cr.body}</p><span className="cta">{cr.cta}</span>
          </div>
          <p><Status s={cr.status} /> <span className="muted small">{cr.format.replace('_', ' ')}</span></p>
          {cr.reviewNote && <p className="small">Reviewer: {cr.reviewNote}</p>}
          <div className="row">
            {['draft', 'rejected', 'changes'].includes(cr.status) && <button className="btn" disabled={a.busy} onClick={() => a.run(async () => { await api(`/business/creatives/${cr.id}/submit`, { method: 'POST' }); q.reload(); })}>Submit for review</button>}
            <button className="btn btn--link" disabled={a.busy} onClick={() => { if (window.confirm('Delete this creative?')) a.run(async () => { await api(`/business/creatives/${cr.id}`, { method: 'DELETE' }); q.reload(); }); }}>Delete</button>
          </div>
        </article>))}</div>
    ) : <Empty title="No creatives">Without creatives the campaign shows your post or profile as-is.</Empty>}</Gate>
  </>);
}

function CreativeForm({ cid, done, business = 'We' }: { cid: string; done: () => void; business?: string }) {
  const [size, setSize] = useState<SizeKey>('1:1');
  const [f, setF] = useState<{ format: string; title: string; body: string; cta: string; url: string; media: { id: string; url: string; name: string }[]; fields: string[]; privacyUrl: string; style: string }>({ format: 'click_to_chat', title: '', body: '', cta: 'Message us', url: '', media: [], fields: ['name', 'phone'], privacyUrl: '', style: 'classic' });
  const a = useAction();
  const up = useAction(); const many = f.format === 'carousel' || f.format === 'audio'; const isText = f.format === 'text'; const isAudio = f.format === 'audio';
  const needsUrl = ['image', 'video', 'carousel'].includes(f.format);
  return (
    <form className="card" onSubmit={e => { e.preventDefault(); a.run(async () => {
      await api(`/business/campaigns/${cid}/creatives`, { method: 'POST', body: { format: f.format, title: f.title, body: f.body, cta: f.cta, url: f.url,
        media: f.media.map(m => ({ mediaId: m.id })), leadForm: f.format === 'lead_form' ? { fields: f.fields, privacyUrl: f.privacyUrl } : null, style: isText ? f.style : null } });
      done();
    }); }}>
      <div className="grid2">
        <Field label="Format"><select value={f.format} onChange={e => setF({ ...f, format: e.target.value, cta: e.target.value === 'click_to_chat' ? 'Message us' : f.cta })}>{FORMATS.map(x => <option key={x} value={x}>{x.replace('_', ' ')}</option>)}</select></Field>
        <Field label="Button" hint={f.format === 'click_to_chat' ? 'Click-to-chat ads always use “Message us”.' : undefined}><select value={f.cta} disabled={f.format === 'click_to_chat'} onChange={e => setF({ ...f, cta: e.target.value })}>{CTAS.map(x => <option key={x}>{x}</option>)}</select></Field>
        <Field label="Headline"><input value={f.title} onChange={e => setF({ ...f, title: e.target.value })} maxLength={80} /></Field>
        <Field label={needsUrl ? 'Landing page *' : 'Landing page'} hint="https:// only"><input type="url" required={needsUrl} value={f.url} onChange={e => setF({ ...f, url: e.target.value })} pattern="https://.*" /></Field>
      </div>
      <Field label="Text"><textarea value={f.body} onChange={e => setF({ ...f, body: e.target.value })} maxLength={500} rows={3} /></Field>
      <CaptionHelper business={business} title={f.title} body={f.body} cta={f.cta} setTitle={t => setF(cur => ({ ...cur, title: t }))} setBody={b => setF(cur => ({ ...cur, body: b }))} />
      {!isText && !isAudio && <SizePicker value={size} set={setSize} />}
      {isText && <Field label="Text style" hint="A professional layout for a text-only ad"><div className="row">{TEXT_STYLES.map(x => <label key={x} className="check"><input type="radio" name="style" checked={f.style === x} onChange={() => setF({ ...f, style: x })} /> {x}</label>)}</div></Field>}
      {isText && (f.title || f.body) && <div className={`textad textad--${f.style}`} aria-label="Preview"><b>{f.title}</b><p>{f.body}</p>{f.url && <span className="btn btn--primary">{f.cta}</span>}</div>}
      {!isText && <Field label={isAudio ? 'Sound (MP3/M4A/WAV, up to 60 s) * + optional cover photo' : many ? 'Images (2–10) *' : f.format === 'video' || f.format === 'flick' ? 'Video *' : 'Image or video *'} hint="JPEG, PNG, WebP, GIF up to 5 MB, or MP4/MOV/WebM up to 50 MB. Files are safety-scanned and location data is removed.">
        <input type="file" accept={isAudio ? 'audio/mpeg,audio/mp4,audio/x-m4a,audio/wav,audio/ogg,image/jpeg,image/png,image/webp' : 'image/jpeg,image/png,image/webp,image/gif,video/mp4,video/quicktime,video/webm'} multiple={many} disabled={up.busy}
          onChange={e => { const files = [...(e.target.files ?? [])]; e.target.value = ''; up.run(async () => {
            const done: typeof f.media = []; const ratio = SIZES.find(x => x[0] === size)![1]; for (const fl0 of files) { const fl = fl0.type.startsWith('image/') && !fl0.type.includes('gif') ? await cropImage(fl0, ratio) : fl0; const r = await uploadMedia(fl); done.push({ id: r.id, url: r.url, name: fl.name }); }
            setF(cur => ({ ...cur, media: many ? [...cur.media, ...done].slice(0, isAudio ? 2 : 10) : done.slice(0, 1) }));
          }); }} />
      </Field>}
      {up.busy && <p className="muted small" role="status">Uploading…</p>}<FormError err={up.err} />
      {f.media.length > 0 && <ul className="thumbs">{f.media.map(m => <li key={m.id}><span>{m.name}</span><button type="button" className="btn btn--link" onClick={() => setF(cur => ({ ...cur, media: cur.media.filter(x => x.id !== m.id) }))}>Remove<span className="sr"> {m.name}</span></button></li>)}</ul>}
      {f.format === 'lead_form' && <fieldset className="field"><legend className="field__label">Fields people are asked for (each person reviews and consents before sending)</legend>
        {['name', 'phone', 'email', 'city'].map(x => <label key={x} className="check"><input type="checkbox" checked={f.fields.includes(x)} onChange={e => setF({ ...f, fields: e.target.checked ? [...f.fields, x] : f.fields.filter(y => y !== x) })} /> {x}</label>)}
        <Field label="Your privacy policy URL *"><input type="url" value={f.privacyUrl} onChange={e => setF({ ...f, privacyUrl: e.target.value })} pattern="https://.*" required /></Field>
      </fieldset>}
      <FormError err={a.err} />
      <button className="btn btn--primary" disabled={a.busy || up.busy}>{a.busy ? 'Saving…' : 'Save creative'}</button>
    </form>
  );
}

// ================= leads =================
export function Leads() {
  const q = useLoad(() => api<{ leads: Lead[]; retentionDays: number }>('/business/leads'), []);
  return (
    <section className="page">
      <h1>Leads</h1>
      <p className="muted">Only people who chose to send you their details through your own lead form. VibeLoop never sells or shares personal data. Every view and export is logged.</p>
      <Gate q={q}>{r => r.leads.length ? (<>
        <div className="row"><span className="muted small">{r.leads.length} leads · deleted automatically after {r.retentionDays} days</span><span className="grow" />
          <button className="btn" onClick={() => saveBlob(new Blob([toCsv(r.leads.map(l => ({ id: l.id, campaign: l.campaignId, received_ist: when(l.at), ...l.fields })))], { type: 'text/csv' }), 'leads.csv')}>Export CSV</button>
          <button className="btn" onClick={() => saveBlob(toXlsx(r.leads.map(l => ({ id: l.id, campaign: l.campaignId, received_ist: when(l.at), ...l.fields })), 'Leads'), 'leads.xlsx')}>Excel</button>
          <button className="btn" onClick={() => printPdf('Leads', r.leads.map(l => ({ received_ist: when(l.at), campaign: l.campaignId, ...l.fields })), `Deleted after ${r.retentionDays} days`)}>PDF</button></div>
        <div className="table-wrap"><table><thead><tr><th scope="col">Received (IST)</th><th scope="col">Campaign</th><th scope="col">Details</th></tr></thead>
          <tbody>{r.leads.map(l => <tr key={l.id}><td>{when(l.at)}</td><td><a href={`#/campaigns/${l.campaignId}`}>{l.campaignId.slice(0, 8)}</a></td>
            <td>{Object.entries(l.fields).map(([k, v]) => <div key={k}><span className="muted">{k}:</span> {v}</div>)}</td></tr>)}</tbody></table></div>
      </>) : <Empty title="No leads yet">Add a lead-form creative to a campaign to collect consented enquiries.</Empty>}</Gate>
    </section>
  );
}

// ================= billing, wallet, invoices =================
export function BillingPage({ adv, refresh }: { adv: Advertiser; refresh: () => void }) {
  const b = useLoad(() => api<Billing>('/business/billing'), []);
  const [amt, setAmt] = useState(String((adv.policy?.minTopup ?? 50000) / 100));
  const top = useAction(); const save = useAction();
  const [gstin, setGstin] = useState<string | null>(null);
  const topup = () => top.run(async () => {
    const r = await api<{ orderId: string; payUrl: string | null; testMode?: boolean }>('/business/wallet/topup', { method: 'POST', body: { amount: Math.round(Number(amt) * 100) } });
    try { sessionStorage.setItem('vibeloop.adworks.pendingOrder', r.orderId); } catch { /* ignore */ }
    // Checkout opens in a new tab; this tab waits on the result page, which asks the server (never the redirect) whether it was paid.
    if (r.payUrl) {
      const w = window.open(r.payUrl, '_blank');  // ('noopener' would make open() return null, so detach the opener by hand)
      if (!w) { window.location.assign(r.payUrl); return; }
      w.opener = null;
    }
    go(`/billing/result?order=${encodeURIComponent(r.orderId)}`);
  });
  return (
    <section className="page">
      <h1>Billing &amp; wallet</h1>
      <div className="stats"><Stat label="Ad wallet" value={rupees(adv.wallet)} />{b.data && <Stat label="Spendable" value={rupees(b.data.spendable)} note="Wallet plus any approved credit line" />}</div>
      <div className="card">
        <h2>Add funds</h2>
        <p className="muted small">Prepaid ad credit for your own Glow campaigns only — not transferable and can’t be cashed out. Your wallet is credited only after the payment provider confirms the payment to our server (closing the payment page doesn’t charge twice; retrying reuses nothing that was paid). Test mode until VibeLoop enables live payments.</p>
        <div className="row">
          <Field label="Amount (₹)" hint={adv.policy ? `Minimum ${rupees(adv.policy.minTopup)}` : undefined}><input type="number" min={1} step="1" value={amt} onChange={e => setAmt(e.target.value)} /></Field>
          <button className="btn btn--primary" disabled={top.busy || adv.status !== 'verified'} onClick={topup}>{top.busy ? 'Opening checkout…' : `Pay ${rupees(Math.round(Number(amt) * 100) || 0)}`}</button>
        </div>
        {adv.status !== 'verified' && <p className="small">Available once your business is verified.</p>}
        <FormError err={top.err} />
      </div>
      <Gate q={b}>{bd => (
        <form className="card" onSubmit={e => { e.preventDefault(); save.run(async () => {
          b.setData(await api<Billing>('/business/billing', { method: 'PUT', body: { gstin: gstin ?? bd.gstin ?? '', stateCode: bd.stateCode ?? '', spendLimitMonth: bd.spendLimitMonth ?? null,
            rechargeOn: false, rechargeBelow: 0, rechargeAmount: 0 } }));
        }); }}>
          <h2>Tax details</h2>
          <Field label="GSTIN (optional)" hint="Add it to get GST tax invoices with input credit."><input value={gstin ?? bd.gstin ?? ''} onChange={e => setGstin(e.target.value.toUpperCase())} maxLength={15} /></Field>
          <p className="muted small">Automatic recharge is off at launch — you always choose when to pay.</p>
          <FormError err={save.err} />
          <button className="btn" disabled={save.busy}>{save.busy ? 'Saving…' : 'Save'}</button>
        </form>
      )}</Gate>
      <h2>Wallet history</h2>
      {adv.walletHistory?.length ? (
        <div className="table-wrap"><table><thead><tr><th scope="col">When (IST)</th><th scope="col">Type</th><th scope="col">Amount</th><th scope="col">Note</th></tr></thead>
          <tbody>{adv.walletHistory.map((e, i) => <tr key={i}><td>{when(e.at)}</td><td>{e.kind}</td><td className={e.amount < 0 ? 'neg' : 'pos'}>{rupees(e.amount)}</td>
            <td className="small">{e.campaignId ? <a href={`#/campaigns/${e.campaignId}`}>campaign</a> : e.note || '—'}</td></tr>)}</tbody></table></div>
      ) : <Empty title="No wallet activity yet" />}
      <button className="btn btn--link" onClick={refresh}>Refresh balance</button>
      <Refunds adv={adv} />
    </section>
  );
}

/** Refund requests for wallet top-ups (PR #340 /me/refund-requests). Finance reviews each one; spent budget can't be refunded.
 *  Hidden on servers without the endpoint. */
const REASONS: [string, string][] = [['duplicate_charge', 'Charged twice'], ['accidental', 'Paid by mistake'], ['cancelled_service', 'Stopped advertising'], ['not_received', 'Money not added'], ['other', 'Something else']];
function Refunds({ adv }: { adv: Advertiser }) {
  const q = useLoad(() => api<unknown>('/me/refund-requests').then(r => (Array.isArray(r) ? r : (r as { requests?: unknown[] }).requests ?? []) as { id: string; ticket: string; orderId: string; orderAmount: number | null; reason: string; status: string; refund: { amount: number } | null }[]).catch(e => { if (e instanceof ApiError && (e.status === 404 || e.status === 405)) return null; throw e; }), []);
  const [order, setOrder] = useState(''); const [reason, setReason] = useState('duplicate_charge'); const [note, setNote] = useState(''); const a = useAction();
  if (q.data === null && !q.loading && !q.error) return null;  // older server
  const topups = (adv.walletHistory ?? []).filter(e => e.kind === 'topup' && e.orderId);
  return (<>
    <h2>Refunds</h2>
    <form className="card" onSubmit={e => { e.preventDefault(); a.run(async () => { await api('/me/refund-requests', { method: 'POST', body: { orderId: order, reason, note } }); setOrder(''); setNote(''); q.reload(); }); }}>
      <p className="muted small">Ask for a refund of a wallet top-up. Finance reviews each request (usually within 3 working days); budget already spent on delivered ads can’t be refunded. Requests are accepted for a limited time after payment.</p>
      <div className="grid2">
        <Field label="Top-up"><select value={order} onChange={e => setOrder(e.target.value)} required><option value="">Choose…</option>{topups.map(t => <option key={t.orderId!} value={t.orderId!}>{rupees(t.amount)} · {day(t.at)}</option>)}</select></Field>
        <Field label="Reason"><select value={reason} onChange={e => setReason(e.target.value)}>{REASONS.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></Field>
      </div>
      <Field label="Details (optional)"><textarea value={note} onChange={e => setNote(e.target.value)} maxLength={1000} rows={2} /></Field>
      <FormError err={a.err} /><button className="btn" disabled={a.busy || !order}>{a.busy ? 'Sending…' : 'Request refund'}</button>
    </form>
    <Gate q={q}>{rs => rs && rs.length ? <div className="table-wrap"><table><thead><tr><th scope="col">Ticket</th><th scope="col">Order</th><th scope="col">Reason</th><th scope="col">Status</th><th scope="col">Refunded</th></tr></thead>
      <tbody>{rs.map(r => <tr key={r.id}><td>{r.ticket}</td><td className="small">{r.orderId.slice(0, 10)} · {rupees(r.orderAmount)}</td><td>{r.reason.replace(/_/g, ' ')}</td><td><Status s={r.status} /></td><td>{r.refund ? rupees(r.refund.amount) : '—'}</td></tr>)}</tbody></table></div> : null}</Gate>
  </>);
}

/** Shown after returning from the provider. It never trusts the redirect: it re-reads the wallet from the server. */
export function PaymentResult({ refresh, adv }: { refresh: () => void; adv: Advertiser }) {
  const order = new URLSearchParams(location.hash.split('?')[1] ?? '').get('order') ?? (() => { try { return sessionStorage.getItem('vibeloop.adworks.pendingOrder'); } catch { return null; } })();
  // Server-side order status (GET /me/orders/{id}, PR for vlq #249). Older servers answer 404 → fall back to the wallet entry.
  const q = useLoad(() => order ? api<{ status: string; amount: number; canRetry: boolean }>(`/me/orders/${encodeURIComponent(order)}`).catch(() => null) : Promise.resolve(null), [order]);
  const retry = useAction();
  const credited = adv.walletHistory?.some(e => e.orderId === order && e.kind === 'topup');
  const status = credited ? 'paid' : q.data?.status ?? 'pending';
  const again = () => { refresh(); q.reload(); };
  const reopen = () => retry.run(async () => {
    const r = await api<{ payUrl: string }>(`/me/orders/${encodeURIComponent(order ?? '')}/retry`, { method: 'POST' });
    const w = window.open(r.payUrl, '_blank'); if (w) w.opener = null; else window.location.assign(r.payUrl);
  });
  return (
    <section className="page narrow">
      <div className="card" role="status" aria-live="polite">
        {status === 'paid' ? <><h1>Payment confirmed</h1><p>{rupees(adv.walletHistory?.find(e => e.orderId === order)?.amount ?? q.data?.amount)} {credited ? 'was added to your ad wallet.' : 'is confirmed; your wallet updates in a moment.'}</p>
            {!credited && <button className="btn" onClick={again}>Refresh wallet</button>}</>
          : status === 'failed' || status === 'expired' || status === 'cancelled' ? <><h1>Payment {status === 'failed' ? 'failed' : status}</h1><p>Nothing was charged for this attempt. If money left your account, your bank returns it automatically — or contact support with the reference below.</p>
            <div className="row"><button className="btn btn--primary" onClick={() => go('/billing')}>Try again</button></div></>
          : <><h1>Waiting for confirmation</h1><p>We add funds only after the payment provider confirms it to our server. This usually takes a few seconds. If you closed the payment page you can reopen it — you won’t be charged twice.</p>
            <div className="row"><button className="btn btn--primary" onClick={again}>Check again</button>
              {q.data?.canRetry && <button className="btn" disabled={retry.busy} onClick={reopen}>Open payment again</button>}
              <button className="btn" onClick={() => go('/billing')}>Back to billing</button></div><FormError err={retry.err} /></>}
        {order && <p className="muted small">Order reference: <code>{order}</code>. Questions? <a href={`mailto:${SUPPORT}?subject=${encodeURIComponent(`Ad wallet payment ${order}`)}`}>{SUPPORT}</a></p>}
      </div>
    </section>
  );
}

export function Invoices() {
  const q = useLoad(() => api<{ invoices: Invoice[] }>('/business/invoices'), []);
  return (
    <section className="page">
      <h1>Invoices</h1>
      <p className="muted">Monthly invoices for ad spend (tax invoices when GST applies, credit notes for refunds).</p>
      <Gate q={q}>{r => r.invoices.length ? (
        <div className="table-wrap"><table><thead><tr><th scope="col">Number</th><th scope="col">Month</th><th scope="col">Type</th><th scope="col">Taxable</th><th scope="col">Tax</th><th scope="col">Total</th></tr></thead>
          <tbody>{r.invoices.map(i => <tr key={i.id}><td><a href={`#/invoices/${i.id}`}>{i.number}</a></td><td>{i.month}</td><td>{i.kind.replace('_', ' ')}</td><td>{rupees(i.taxable)}</td><td>{rupees(i.tax)}</td><td>{rupees(i.gross)}</td></tr>)}</tbody></table></div>
      ) : <Empty title="No invoices yet">Invoices are issued after a month with ad spend.</Empty>}</Gate>
    </section>
  );
}

export function InvoiceDetail({ id }: { id: string }) {
  const q = useLoad(() => api<Invoice>(`/business/invoices/${id}`), [id]);
  return (
    <Gate q={q}>{i => (
      <section className="page narrow">
        <p className="noprint"><a href="#/invoices">← Invoices</a></p>
        <article className="card invoice">
          <h1>{i.taxInvoice ? 'Tax invoice' : i.kind === 'credit_note' ? 'Credit note' : 'Invoice'} {i.number}</h1>
          <div className="grid2">
            <div><h3>From</h3><p>{i.seller?.legalName}<br />{i.seller?.address}{i.seller?.gstin && <><br />GSTIN {i.seller.gstin}</>}</p></div>
            <div><h3>To</h3><p>{i.buyer?.name}<br />{i.buyer?.address}{i.buyer?.gstin && <><br />GSTIN {i.buyer.gstin}</>}</p></div>
          </div>
          <p className="small">Month {i.month} · FY {i.fy} · Place of supply {i.placeOfSupply || '—'} · SAC {i.sac} · Issued {day(i.at)}</p>
          <table><thead><tr><th scope="col">Description</th><th scope="col">Taxable</th></tr></thead>
            <tbody>{i.lines?.map((l, k) => <tr key={k}><td>{l.description}{l.rateBps ? ` (GST ${l.rateBps / 100}%)` : ''}</td><td>{rupees(l.taxable)}</td></tr>)}</tbody>
            <tfoot>
              {i.cgst > 0 && <tr><td>CGST</td><td>{rupees(i.cgst)}</td></tr>}{i.sgst > 0 && <tr><td>SGST</td><td>{rupees(i.sgst)}</td></tr>}{i.igst > 0 && <tr><td>IGST</td><td>{rupees(i.igst)}</td></tr>}
              <tr><th scope="row">Total</th><th>{rupees(i.gross)}</th></tr>
            </tfoot></table>
          <button className="btn noprint" onClick={() => window.print()}>Print / save as PDF</button>
        </article>
      </section>
    )}</Gate>
  );
}

// ================= settings & support =================
export function Settings({ signOut }: { signOut: () => void }) {
  const a = useAction();
  return (
    <section className="page narrow">
      <h1>Settings</h1>
      <div className="card"><h2>Security</h2>
        <p className="muted small">2-step verification, devices and password are managed in your VibeLoop account (shared with the app). This tab keeps you signed in only until you close it.</p>
        <div className="row"><a className="btn" href={`${WEB_APP_URL}?space=glow`}>Open account settings</a>
          <button className="btn btn--danger" disabled={a.busy} onClick={() => a.run(async () => { await api('/auth/logout-all', { method: 'POST' }).catch(() => undefined); signOut(); })}>Sign out everywhere</button></div>
        <FormError err={a.err} />
      </div>
    </section>
  );
}

export function Support() { return <HelpCenter />; }

export const isNoAccount = (e: unknown) => e instanceof ApiError && e.status === 404;


/** vlq #363: why your ad did or didn't show — measured auction outcomes per day (GET /business/campaigns/{id}/delivery). */
type Delivery = { days: { date: string; won: number; outranked: number; freqCapped: number; pacedOut: number; belowFloor: number }[]; totals: Record<string, number>; auctions: number; winRate: number | null; tips: string[]; note: string };
function DeliveryCard({ id }: { id: string }) {
  const d = useLoad<Delivery>(() => api<Delivery>(`/business/campaigns/${id}/delivery?days=7`), [id]);
  if (!d.data) return null;
  const t = d.data.totals;
  return <div className="card card--flat"><h3>Why your ad did or didn&apos;t show (7 days)</h3>
    <div className="stats">
      <Stat label="Auctions entered" value={num(d.data.auctions)} note={d.data.winRate == null ? undefined : `won ${(d.data.winRate * 100).toFixed(1)}%`} />
      <Stat label="Won" value={num(t.won)} /><Stat label="Outranked" value={num(t.outranked)} />
      <Stat label="Budget paced" value={num(t.pacedOut)} /><Stat label="Frequency limit" value={num(t.freqCapped)} /><Stat label="Below floor" value={num(t.belowFloor)} />
    </div>
    <ul className="small">{d.data.tips.map(x => <li key={x}>{x}</li>)}</ul>
    <p className="muted small">{d.data.note}</p></div>;
}
