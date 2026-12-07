/* Who sees each help article (HGV2-06): by phone, use, language, place, app version and dates; and what one person would see.
   GET/PUT /admin/help/{slug}/rules, GET /admin/help/preview (content). An article without rules is for everyone. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { toForm, toRules, type Form, type Rules } from '../helpRules';

type Page = { slug: string; title: string; kind: string; published: boolean };
const PHONES = [['android', 'Android'], ['ios', 'iPhone'], ['web', 'Web']] as const; const USES = [['general', 'Personal'], ['professional', 'Professional'], ['company', 'Company']] as const;

function Edit({ page, pages, done }: { page: Page; pages: Page[]; done: () => void }) {
  const { Gate } = KIT; const r = useApi<{ rules: Rules }>(`/admin/help/${encodeURIComponent(page.slug)}/rules`);
  const [edit, setEdit] = useState<Form | null>(null); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  const save = async (body: unknown) => { setBusy(true); setMsg(''); try { await api(`/admin/help/${encodeURIComponent(page.slug)}/rules`, { method: 'PUT', body }); done(); } catch (e) { setMsg((e as Error).message); setBusy(false); } };
  return <Gate rs={[r]}>{() => { const f = edit ?? toForm(r.data!.rules); const set = (x: Partial<Form>) => setEdit({ ...f, ...x });
    const ticks = (k: 'platforms' | 'modes', all: readonly (readonly [string, string])[]) => <div className="row">{all.map(([v, l]) => <label key={v} className="small"><input type="checkbox" checked={f[k].includes(v)} onChange={() => set({ [k]: f[k].includes(v) ? f[k].filter(x => x !== v) : [...f[k], v] })} /> {l}</label>)}</div>;
    const text = (k: 'langs' | 'states' | 'districts' | 'min' | 'max', l: string, ph: string) => <label className="small">{l} <input value={f[k]} placeholder={ph} onChange={e => set({ [k]: e.target.value })} /></label>;
    return <div className="grid mt" style={{ gap: 10 }}><b>Who sees “{page.title}”</b><p className="muted small">Leave a part empty for everyone.</p>
      {ticks('platforms', PHONES)}{ticks('modes', USES)}
      <div className="row">{text('langs', 'Languages', 'ta, hi')}{text('states', 'States', 'TN, KL')}{text('districts', 'Districts', 'Chennai, Madurai')}</div>
      <div className="row">{text('min', 'App version from', '1.2.0')}{text('max', 'to', '2.0')}</div>
      <div className="row"><label className="small">From (India time) <input type="datetime-local" value={f.from} onChange={e => set({ from: e.target.value })} /></label><label className="small">Until <input type="datetime-local" value={f.until} onChange={e => set({ until: e.target.value })} /></label></div>
      <label className="small">Everyone else sees <select value={f.fallback} onChange={e => set({ fallback: e.target.value })}><option value="">nothing in its place</option>{f.fallback && !pages.some(p => p.slug === f.fallback) ? <option value={f.fallback}>{f.fallback}</option> : null}{pages.filter(p => p.slug !== page.slug).map(p => <option key={p.slug} value={p.slug}>{p.title}</option>)}</select></label>
      <div className="row"><button className="btn sm" disabled={busy || !edit} onClick={() => save(toRules(f))}>Save</button><button className="btn sm ghost" disabled={busy} onClick={() => save({})}>Show to everyone</button><button className="btn sm ghost" onClick={done}>Close</button></div>
      {msg ? <p className="small" role="status">{msg}</p> : null}</div>; }}</Gate>;
}

export function HelpRules() {
  const { Card, Gate, Pill } = KIT; const [kind, setKind] = useState('faq'); const pages = useApi<Page[]>(`/admin/pages?kind=${kind}`); const [open, setOpen] = useState<Page | null>(null);
  const [c, setC] = useState<Record<string, string>>({ module: 'hush', platform: 'android', mode: 'general', lang: 'en' });
  const seen = useApi<{ items: (Page & { targeted: boolean; draft: boolean })[] }>(`/admin/help/preview?${new URLSearchParams(Object.fromEntries(Object.entries(c).filter(([, v]) => v.trim())))}`);
  const pick = (k: string, l: string, o: readonly (readonly [string, string])[]) => <select aria-label={l} value={c[k]} onChange={e => setC({ ...c, [k]: e.target.value })}>{o.map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select>;
  return <>
    <Card title="Who sees each article" extra={<select aria-label="Kind" value={kind} onChange={e => { setKind(e.target.value); setOpen(null); }}><option value="faq">Questions</option><option value="guide">Guides</option><option value="page">Pages</option></select>}>
      <Gate rs={[pages]}>{() => pages.data!.length ? <table><tbody>{pages.data!.map(p => <tr key={p.slug}><td><b>{p.title}</b> {p.published ? null : <Pill tone="gray">Draft</Pill>}</td><td className="r"><button className="btn sm ghost" aria-label={`Who sees ${p.title}`} onClick={() => setOpen(p)}>Choose</button></td></tr>)}</tbody></table> : <p className="muted">None yet. Write them in Page Studio.</p>}</Gate>
      {open ? <Edit key={open.slug} page={open} pages={pages.data ?? []} done={() => { setOpen(null); seen.reload(); }} /> : null}
    </Card>
    <Card title="What a person sees">
      <div className="row">{pick('module', 'App', [['hush', 'Hush'], ['glow', 'Glow']])}{pick('platform', 'Phone', PHONES)}{pick('mode', 'Use', USES)}
        {([['lang', 'Language', 'en'], ['state', 'State', 'TN'], ['district', 'District', 'Chennai'], ['appVersion', 'App version', '1.2.0']] as const).map(([k, l, ph]) => <input key={k} aria-label={l} placeholder={`${l}, e.g. ${ph}`} style={{ width: 150 }} value={c[k] ?? ''} maxLength={k === 'state' ? 4 : k === 'lang' ? 8 : 20} onChange={e => setC({ ...c, [k]: e.target.value })} />)}</div>
      <Gate rs={[seen]}>{() => seen.data!.items.length ? <ul>{seen.data!.items.map(p => <li key={p.slug}>{p.title} {p.targeted ? <Pill tone="violet">Only for some</Pill> : null} {p.draft ? <Pill tone="gray">Draft, not shown yet</Pill> : null}</li>)}</ul> : <p className="muted">Nothing.</p>}</Gate>
    </Card>
  </>;
}
