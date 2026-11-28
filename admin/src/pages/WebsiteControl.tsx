/* #341 Website (Mission Control): the public website at the site origin (/_site).
   Master switch (OFF = maintenance notice only, nothing else), legal-pages exception, per-section switches,
   post/profile display switches, maintenance message, version history + rollback.
   /admin/site/settings (GET config.read, PUT config.write), /admin/site/rollback. Every change is audited and enforced by the server. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';

type S = { enabled: boolean; keepLegal: boolean; message: string; sections: Record<string, boolean>; show: Record<string, boolean>;
  sectionKeys: string[]; showKeys: string[]; theme: string; themes: { key: string; name: string; brand: string; accent: string; bg: string }[]; history: { at: number; by: string; enabled: boolean }[] };
const SECTION_LABEL: Record<string, string> = { glow: 'Glow page', hush: 'Hush page', features: 'Features', safety: 'Safety', about: 'About', help: 'Help centre',
  blog: 'Blog', legal: 'Privacy, Terms & Delete account', search: 'Search', profiles: 'Creator profiles (/@handle)', posts: 'Drops (/p/…)',
  explore: 'Explore — topic shelves (new, starts off)', local: 'Local — city shelves (new, starts off)', creators: 'Creators list (new, starts off)', mood: 'Mood chips on Explore (new, starts off)', shorts: 'Shorts — videos 60 s or shorter get their own shelf and channel tab (new, starts off)' };
const SHOW_LABEL: Record<string, string> = { counts: 'Reaction, comment & follower counts', video: 'Play videos on the web', related: '“More from” related Drops',
  share: 'Share buttons + copy link', report: 'Report link', appPrompt: 'Get-the-app prompt', helpRules: 'Help: posting do & don’t + sizes (new, starts off)', webViews: 'Count website visits in Drop views (one counter with the app; new, starts off)' };
const when = (t: number) => new Date(t).toLocaleString(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

export function WebsiteControl() {
  const { Card, Gate, Toggle, Pill } = KIT;
  const s = useApi<S>('/admin/site/settings');
  const [msg, setMsg] = useState<string | null>(null);
  const run = async (fn: () => Promise<unknown>, ok: string) => { try { await fn(); setMsg(ok); s.reload(); } catch (e) { setMsg((e as Error).message); } };
  const put = (b: Partial<S>, ok = 'Saved — live within 5 minutes (page cache)') => run(() => api('/admin/site/settings', { method: 'PUT', body: b }), ok);
  return <Gate rs={[s]}>{() => { const d = s.data!; return <div className="grid">
    <Card title="Website" extra={d.enabled ? <Pill tone="mint">Online</Pill> : <Pill tone="red">Switched off</Pill>}>
      <p className="note">The public website where anyone can watch public Drops and see creator profiles without installing the app. Hush content is never on the website.</p>
      {msg && <div className="note" role="status">{msg}</div>}
      <div className="row"><Toggle on={d.enabled} label="Website on" onClick={() => {
        if (d.enabled && !confirm('Switch the whole website off? Every page will show only the maintenance message.')) return;
        put({ enabled: !d.enabled }, d.enabled ? 'Website switched off' : 'Website back online'); }} />
        <span><b>Entire website</b> — off shows only the maintenance message: no menu, search, profiles or Drops.</span></div>
      <div className="row"><Toggle on={d.keepLegal} label="Keep legal pages" onClick={() => put({ keepLegal: !d.keepLegal })} />
        <span>While off, keep Privacy, Terms and Delete-account reachable (Google Play needs the deletion page).</span></div>
      <label className="small">Maintenance message
        <textarea maxLength={300} rows={2} defaultValue={d.message} style={{ width: '100%' }}
          onBlur={e => e.target.value.trim() && e.target.value.trim() !== d.message && put({ message: e.target.value.trim() })} /></label>
    </Card>
    <Card title={`Design · ${d.themes.find(t => t.key === d.theme)?.name ?? ''}`}>
      <p className="note">Pick the website’s colour design. Layout and motion stay the same; the change is live within 5 minutes.</p>
      <div className="row wrap">{d.themes.map(t => <button key={t.key} className={'btn sm ' + (t.key === d.theme ? 'prism' : 'ghost')} onClick={() => put({ theme: t.key } as Partial<S>, `Design: ${t.name}`)}
        title={t.name} aria-pressed={t.key === d.theme}><span style={{ display: 'inline-block', width: 14, height: 14, borderRadius: 7, background: `linear-gradient(135deg,${t.brand},${t.accent})`, marginRight: 6, verticalAlign: 'middle' }} />{t.name}</button>)}</div>
    </Card>
    <Card title="Sections" extra={!d.enabled && <Pill tone="gray">Website is off</Pill>}>
      <p className="note">A section that is off answers “not available” and disappears from the menu, footer, search box and sitemap.</p>
      {d.sectionKeys.map(k => <div key={k} className="row"><Toggle on={d.sections[k]} label={SECTION_LABEL[k] ?? k} onClick={() => put({ sections: { [k]: !d.sections[k] } })} /><span>{SECTION_LABEL[k] ?? k}</span></div>)}
    </Card>
    <Card title="What Drop and profile pages show">
      {d.showKeys.map(k => <div key={k} className="row"><Toggle on={d.show[k]} label={SHOW_LABEL[k] ?? k} onClick={() => put({ show: { [k]: !d.show[k] } })} /><span>{SHOW_LABEL[k] ?? k}</span></div>)}
    </Card>
    <Card title="History" extra={d.history.length > 0 && <button className="btn sm" onClick={() => confirm('Restore the previous version?') && run(() => api('/admin/site/rollback', { method: 'POST' }), 'Rolled back')}>Roll back last change</button>}>
      {d.history.length ? <ul className="small">{d.history.map((h, i) => <li key={i}>{when(h.at)} · before a change by {h.by} · website was {h.enabled ? 'on' : 'off'}</li>)}</ul>
        : <p className="note">No changes yet.</p>}
    </Card>
  </div>; }}</Gate>;
}
