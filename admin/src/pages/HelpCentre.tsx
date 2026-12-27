/* EM-06/08 Help centre (content perm): support hours + live availability preview, categories, welcome message,
   verified contact channels, and article stats (views, votes, unanswered searches). Backed by help_center.py and
   support_help.py. Articles themselves are written in Page Studio (kinds faq / guide). */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { HelpRules } from './HelpRules';

type Avail = { status: string; opens?: string | null; closes?: string | null; nextOpen?: string | null; ai: boolean; estimatedResponseHours: number; message?: string; timezone: string };
type Cat = { id: string; name: string; names?: Record<string, string>; icon?: string; feature?: string | null };
type Stats = { month: string; articles: { slug: string; title: string | null; views?: number; helpful?: number; unhelpful?: number }[]; unansweredSearches: { q: string; n: number }[] };
const CH = ['hush', 'glow', 'professional', 'grievance', 'general', 'privacy', 'business', 'messaging_calls', 'account_privacy', 'content_creator', 'moderation', 'website'];
const TONE: Record<string, string> = { available: 'mint', limited: 'amber', closed: 'gray', holiday: 'blue', temporarily_closed: 'red' };

export function HelpCentre() {
  const { Card } = KIT;
  const [tab, setTab] = useState<'hours' | 'content' | 'rules' | 'contacts' | 'stats'>('hours'); const [msg, setMsg] = useState<string | null>(null);
  const go = async (fn: () => Promise<unknown>, ok: string, after?: () => void) => { try { await fn(); setMsg(ok); after?.(); } catch (e) { setMsg((e as Error).message); } };
  return <div className="grid">
    <Card title="Help centre" extra={<div className="row">{(['hours', 'content', 'rules', 'contacts', 'stats'] as const).map(t =>
      <button key={t} className={'btn sm ' + (tab === t ? 'prism' : 'ghost')} aria-pressed={tab === t} onClick={() => setTab(t)}>{{ hours: 'Support hours', content: 'Categories & welcome', rules: 'Who sees it', contacts: 'Contacts', stats: 'Stats' }[t]}</button>)}</div>}>
      <p className="note">Write articles in Page Studio (FAQ / guide). Choose who sees each one under Who sees it.</p>
      {msg && <p className="small" role="status">{msg}</p>}
    </Card>
    {tab === 'hours' && <Hours go={go} />}{tab === 'content' && <Content go={go} />}{tab === 'rules' && <HelpRules />}{tab === 'contacts' && <Contacts go={go} />}{tab === 'stats' && <StatsView />}
  </div>;
}
type Go = (fn: () => Promise<unknown>, ok: string, after?: () => void) => Promise<void>;

function Hours({ go }: { go: Go }) {
  const { Card, Gate, Pill } = KIT;
  const h = useApi<Record<string, unknown>>('/admin/support/hours'); const av = useApi<Avail>('/support/availability');
  const [text, setText] = useState<string | null>(null);
  return <Gate rs={[h, av]}>{() => { const a = av.data!; return <>
    <Card title="Right now" extra={<Pill tone={TONE[a.status] ?? 'gray'}>{a.status.replace('_', ' ')}</Pill>}>
      <p className="small">{a.message ?? (a.opens ? `Today ${a.opens}–${a.closes}` : 'Closed today')} · {a.nextOpen ? `next opening ${a.nextOpen.replace('T', ' ')}` : ''} · replies in about {a.estimatedResponseHours} h · AI help {a.ai ? 'on' : 'off'} · {a.timezone}</p>
    </Card>
    <Card title="Schedule">
      <p className="note">Days: mon…sun · times HH:MM in the time zone below. Groups <code>departments / langs / states / cities</code> have hours of their own; <code>holidays</code> [{'{'}date, name, kind{'}'}], <code>special</code> [{'{'}date, open, close, note{'}'}], <code>closure</code> {'{'}from, to, message{'}'}.</p>
      <textarea rows={18} style={{ width: '100%', fontFamily: 'monospace' }} aria-label="Help centre text" value={text ?? JSON.stringify(h.data, null, 2)} onChange={e => setText(e.target.value)} />
      <button className="btn prism" disabled={text == null} onClick={() => { let body: unknown; try { body = JSON.parse(text!); } catch { return void go(() => Promise.reject(new Error('That isn’t valid JSON')), ''); }
        go(() => api('/admin/support/hours', { method: 'PUT', body }), 'Saved successfully.', () => { setText(null); h.reload(); av.reload(); }); }}>Save schedule</button>
    </Card></>; }}</Gate>;
}

function Content({ go }: { go: Go }) {
  const { Card, Gate } = KIT;
  const c = useApi<Cat[]>('/admin/help/categories'); const [cats, setCats] = useState<string | null>(null);
  const now = useApi<Record<string, string>>('/admin/help/welcome'), [typed, setTyped] = useState<Record<string, string>>({}), w: Record<string, string> = { en: '', ta: '', hi: '', ...now.data, ...typed };
  return <Gate rs={[c, now]}>{() => <>
    <Card title="Categories"><p className="note">One per line, in display order: <code>id, Name, தமிழ் name (optional)</code></p>
      <textarea rows={8} style={{ width: '100%' }} aria-label="Categories" value={cats ?? c.data!.map(x => [x.id, x.name, x.names?.ta ?? ''].join(', ').replace(/, $/, '')).join('\n')} onChange={e => setCats(e.target.value)} />
      <button className="btn prism" disabled={cats == null} onClick={() => go(() => api('/admin/help/categories', { method: 'PUT', body: cats!.split('\n').filter(l => l.trim()).map(l => {
        const [id, name, ta] = l.split(',').map(s => s.trim()), old = c.data!.find(x => x.id === id), { ta: _, ...rest } = old?.names ?? {}; return { ...old, id, name, names: { ...rest, ...(ta ? { ta } : {}) } }; }) }), 'Saved successfully.', () => { setCats(null); c.reload(); })}>Save</button></Card>
    <Card title="Welcome message">
      {(['en', 'ta', 'hi'] as const).map(l => <div key={l} className="row"><label style={{ width: 40 }}>{l}</label><input style={{ flex: 1 }} maxLength={300} aria-label={l} value={w[l]} onChange={e => setTyped({ ...typed, [l]: e.target.value })} /></div>)}
      <button className="btn prism" disabled={!w.en.trim() || !Object.keys(typed).length} onClick={() => go(() => api('/admin/help/welcome', { method: 'PUT', body: Object.fromEntries(Object.entries(w).filter(([, v]) => v.trim())) }), 'Saved successfully.', () => { setTyped({}); now.reload(); })}>Save</button></Card>
  </>}</Gate>;
}

function Contacts({ go }: { go: Go }) {
  const { Card, Gate } = KIT;
  const r = useApi<{ contacts: Record<string, { email?: string; phone?: string; url?: string; hours?: string; verified?: boolean }> }>('/admin/support/contacts');
  const [edit, setEdit] = useState<Record<string, { email?: string; phone?: string; url?: string; hours?: string; verified?: boolean }> | null>(null);
  return <Gate rs={[r]}>{() => { const v = edit ?? r.data!.contacts; const set = (k: string, f: string, x: string | boolean) => setEdit({ ...v, [k]: { ...(v[k] ?? {}), [f]: x === '' ? undefined : x } });
    return <Card title="Contact channels"><p className="note">Only channels marked verified are shown to people. Never enter a number or address you haven’t confirmed.</p>
      <table className="tbl"><thead><tr><th>Channel</th><th>Email</th><th>Phone</th><th>Link</th><th>Hours</th><th>Verified</th></tr></thead><tbody>
        {CH.map(k => <tr key={k}><td>{k.replace('_', ' & ')}</td>
          {(['email', 'phone', 'url', 'hours'] as const).map(f => <td key={f}><input aria-label={f} value={(v[k]?.[f] as string) ?? ''} onChange={e => set(k, f, e.target.value)} /></td>)}
          <td><input type="checkbox" checked={!!v[k]?.verified} onChange={e => set(k, 'verified', e.target.checked)} /></td></tr>)}
      </tbody></table>
      <button className="btn prism" disabled={!edit} onClick={() => go(() => api('/admin/support/contacts', { method: 'PUT', body: Object.fromEntries(Object.entries(v).filter(([, x]) => x && (x.email || x.phone || x.url))) }), 'Saved successfully.', () => { setEdit(null); r.reload(); })}>Save</button>
    </Card>; }}</Gate>;
}

function StatsView() {
  const { Card, Gate } = KIT;
  const s = useApi<Stats>('/admin/help/stats');
  return <Gate rs={[s]}>{() => <>
    <Card title={`Articles · ${s.data!.month}`}><table className="tbl"><thead><tr><th>Article</th><th>Views</th><th>Helpful</th><th>Not helpful</th></tr></thead><tbody>
      {s.data!.articles.map(a => <tr key={a.slug}><td>{a.title ?? a.slug}</td><td>{a.views ?? 0}</td><td>{a.helpful ?? 0}</td><td>{a.unhelpful ?? 0}</td></tr>)}</tbody></table></Card>
    <Card title="Searches with no answer"><p className="note">Write an article for the common ones.</p>
      {s.data!.unansweredSearches.length === 0 ? <p className="muted">None this month.</p> : <ul>{s.data!.unansweredSearches.map(x => <li key={x.q}>“{x.q}” · {x.n}</li>)}</ul>}</Card>
  </>}</Gate>;
}
