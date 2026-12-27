/* Our apps (owner request 28 Nov 2026): the "Our apps" section on Glow Home and LoopVib's own update info.
   Every edit is a proposed change; a different staff member approves it (the owner's own changes too, unless the owner turned that rule off) before users see anything.
   Per app: on/off, name, tagline, icon, order, Android / iOS / web links (each switchable), where it shows
   (everywhere or chosen states/cities). The LoopVib row holds latest + minimum version per platform for the update note. */
import { ask } from '../Ask';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi, uploadFile, API_URL } from '../api';
import { Off } from '../TurnOn';
import { codeWord } from '../plainWords';
import { PageActions } from '../PageHead';

type Link = { url: string; enabled: boolean; appUrl?: string; latestVersion?: string; minVersion?: string; kind?: string };
type App = { name: string; tagline?: string; iconUrl?: string; enabled: boolean; order: number; selfApp?: boolean; people?: 'everyone' | 'stores' | 'drivers'; android: Link; ios: Link; web: Link;
  where?: { scope: 'global' | 'regions'; states: string[]; cities: string[] }; updateMessage?: string; product?: { langs?: string[]; screenshots?: string[]; [k: string]: unknown } | null };
type Section = { enabled: boolean; title: string; subtitle: string; placement?: 'home' | 'top' | 'both'; style?: 'cards' | 'icons'; topIcon?: string; topImageUrl?: string; topLabel?: string; showTagline?: boolean; openLabel?: string };
type View = { live: { section: Section; apps: Record<string, App> }; pending: any[]; history: any[]; taps: Record<string, number>; secondPerson: boolean; canSwitchSecondPerson: boolean; confirmOff: string; me: string };
const KIND: Record<string, string> = { play_store: 'Android app page', app_store: 'iPhone app page', link: 'Web link', none: '—' };
const when = (t?: number) => (t ? new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '—');
const blank = (): App => ({ name: '', tagline: '', iconUrl: '', enabled: false, order: 10, android: { url: '', enabled: true }, ios: { url: '', enabled: true }, web: { url: '', enabled: false }, where: { scope: 'global', states: [], cities: [] } });

const img = (u?: string): string => {   // CodeQL xss-through-dom: our /media/ behind the API address, or a parsed https link rebuilt behind a fixed "https://"
  if (!u) return '';
  const path = (p: string) => p.split('/').map(x => encodeURIComponent(decodeURIComponent(x))).join('/');
  try {
    if (u.startsWith('/media/')) return API_URL + '/media/' + path(u.slice(7));
    const x = new URL(u); if (x.protocol !== 'https:' || x.username || x.password) return '';
    const q = [...x.searchParams].map(([k, v]) => encodeURIComponent(k) + '=' + encodeURIComponent(v)).join('&');
    return 'https://' + encodeURIComponent(x.hostname) + path(x.pathname) + (q ? '?' + q : '');
  } catch { return ''; }
};   // CodeQL xss-through-dom: only our /media/ or https
function LogoField({ label, value, onChange }: { label: string; value?: string; onChange: (u: string) => void }) {
  const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  const pick = async (f?: File | null) => { if (!f) return; setBusy(true); setErr(null);
    try { const r = await uploadFile(f); onChange(r.url); } catch (e) { setErr((e as Error).message); } finally { setBusy(false); } };
  return <label>{label}
    <div className="row" style={{ gap: 8, alignItems: 'center' }}>
      {value ? <img src={img(value)} alt="" style={{ width: 40, height: 40, borderRadius: 10, objectFit: 'cover', background: '#0E1838', border: '1px solid #e2e6f0' }} /> : <span className="small muted">none</span>}
      <input type="file" accept="image/png,image/jpeg,image/webp" aria-label={`Upload ${label}`} onChange={e => pick(e.target.files?.[0])} disabled={busy} />
      {value ? <button className="btn sm ghost" onClick={() => onChange('')}>Remove</button> : null}
    </div>
    <input aria-label="…or paste an https image link" placeholder="…or paste an https image link" value={value?.startsWith('/media/') ? '' : value ?? ''} onChange={e => onChange(e.target.value.trim())} />
    {busy ? <span className="small">Uploading…</span> : err ? <span className="small" style={{ color: '#c0392b' }}>{err}</span> : <span className="small muted">Optional · PNG/JPG/WebP, square works best</span>}
  </label>;
}

function Editor({ id, app, onDone }: { id: string; app: App; onDone: () => void }) {
  const { Card, Toggle } = KIT;
  const [a, setA] = useState<App>(JSON.parse(JSON.stringify({ ...blank(), ...app })));
  const [aid, setAid] = useState(id); const [reason, setReason] = useState(''); const [msg, setMsg] = useState<string | null>(null);
  const link = (p: 'android' | 'ios' | 'web', k: keyof Link, v: any) => setA({ ...a, [p]: { ...a[p], [k]: v } });
  const save = async () => {
    try {
      const { selfApp, ...body } = a as any;
      for (const p of ['android', 'ios', 'web']) delete body[p].kind;
      await api(`/admin/app-family/apps/${aid}`, { method: 'PUT', body: { ...body, reason } }); setMsg('Sent for approval'); onDone();
    } catch (e) { setMsg((e as Error).message); }
  };
  return <Card title={a.selfApp ? 'LoopVib — update info' : id ? `Edit ${a.name}` : 'Add an app'}>
    <div className="grid oaf" style={{ gridTemplateColumns: 'repeat(auto-fit,minmax(220px,1fr))', gap: 10 }}>
      {!id ? <label>App id<input value={aid} onChange={e => setAid(e.target.value.toLowerCase())} placeholder="e.g. nxaride" /></label> : null}
      <label>Name<input value={a.name} onChange={e => setA({ ...a, name: e.target.value })} /></label>
      {!a.selfApp ? <><label>Tagline<input value={a.tagline} onChange={e => setA({ ...a, tagline: e.target.value })} /></label>
        <LogoField label="Logo" value={a.iconUrl} onChange={u => setA({ ...a, iconUrl: u })} />
        <label>Order<input type="number" value={a.order} onChange={e => setA({ ...a, order: Number(e.target.value) })} /></label></> :
        <label>Update message<input value={a.updateMessage ?? ''} onChange={e => setA({ ...a, updateMessage: e.target.value })} /></label>}
    </div>
    {!a.selfApp ? <div className="row mt" style={{ gap: 8, alignItems: "center" }}><Toggle label="Show this app" on={a.enabled} onClick={() => setA({ ...a, enabled: !a.enabled })} /><span className="small">Show this app to users</span></div> : null}
    <table className="mt"><thead><tr><th>Platform</th><th>Link (app store page or any https link)</th>{!a.selfApp ? <th>Open the installed app (optional)</th> : null}<th>On</th>{a.selfApp ? <><th>Latest version</th><th>Minimum version</th></> : null}<th>Detected</th></tr></thead><tbody>
      {(['android', 'ios', 'web'] as const).map(p => <tr key={p}>
        <td><b>{p === 'android' ? 'Android' : p === 'ios' ? 'iPhone' : 'Web'}</b></td>
        <td><input aria-label="https://…" style={{ width: '100%' }} value={a[p].url} onChange={e => link(p, 'url', e.target.value.trim())} placeholder="https://…" /></td>
        {!a.selfApp ? <td>{p === 'web' ? <span className="small muted">—</span> : <input style={{ width: '100%' }} aria-label="App store link" value={a[p].appUrl ?? ''} onChange={e => link(p, 'appUrl', e.target.value.trim())} placeholder={p === 'android' ? 'nxaride://home or intent://…' : 'nxaride://home'} />}</td> : null}
        <td><input type="checkbox" aria-label={`${p} link on`} checked={a[p].enabled} onChange={e => link(p, 'enabled', e.target.checked)} /></td>
        {a.selfApp ? <><td><input aria-label="2.4.0" style={{ width: 90 }} value={a[p].latestVersion ?? ''} onChange={e => link(p, 'latestVersion', e.target.value)} placeholder="2.4.0" /></td>
          <td><input aria-label="2.0.0" style={{ width: 90 }} value={a[p].minVersion ?? ''} onChange={e => link(p, 'minVersion', e.target.value)} placeholder="2.0.0" /></td></> : null}
        <td className="small">{KIND[/^https:\/\/play\.google\.com\//.test(a[p].url) ? 'play_store' : /^https:\/\/(apps|itunes)\.apple\.com\//.test(a[p].url) ? 'app_store' : a[p].url ? 'link' : 'none']}</td>
      </tr>)}</tbody></table>
    {!a.selfApp ? <label className="mt">Who gets it <select value={a.people ?? 'everyone'} onChange={e => setA({ ...a, people: e.target.value as App['people'] })}>
      <option value="everyone">Everyone</option><option value="stores">Stores only (partner app)</option><option value="drivers">Drivers only (partner app)</option></select></label> : null}
    {!a.selfApp ? <div className="mt">
      <div className="row">{(['global', 'regions'] as const).map(s => <button key={s} className={'btn sm ' + (a.where?.scope === s ? 'prism' : 'ghost')} aria-pressed={a.where?.scope === s} onClick={() => setA({ ...a, where: { ...a.where!, scope: s } })}>{s === 'global' ? 'Everywhere' : 'Only in chosen states / cities'}</button>)}</div>
      {a.where?.scope === 'regions' ? <div className="grid mt oaf" style={{ gridTemplateColumns: '1fr 1fr', gap: 10 }}>
        <label>States (codes or names, comma separated)<input value={a.where.states.join(', ')} onChange={e => setA({ ...a, where: { ...a.where!, states: e.target.value.split(',').map(x => x.trim()).filter(Boolean) } })} placeholder="TN, Karnataka" /></label>
        <label>Cities (comma separated)<input value={a.where.cities.join(', ')} onChange={e => setA({ ...a, where: { ...a.where!, cities: e.target.value.split(',').map(x => x.trim()).filter(Boolean) } })} placeholder="Dharmapuri, Chennai" /></label>
      </div> : null}
    </div> : null}
    {a.product ? <div className="mt"><label>Languages this app is promoted in, with commas (empty = all)<input defaultValue={(a.product.langs ?? []).join(', ')} placeholder="en, ta, hi" onBlur={e => setA({ ...a, product: { ...a.product, langs: e.target.value.split(',').map(x => x.trim().toLowerCase()).filter(Boolean) } })} /></label>
      <p className="small">Pictures of the app (up to 8)</p><div className="row wrap">{(a.product.screenshots ?? []).map((u, i) => <span key={u + i}><img src={img(u)} alt={`Picture ${i + 1}`} style={{ height: 120, borderRadius: 8 }} /><button className="btn sm ghost" onClick={() => setA({ ...a, product: { ...a.product, screenshots: a.product!.screenshots!.filter((_, j) => j !== i) } })}>Remove</button></span>)}</div>
      {(a.product.screenshots ?? []).length < 8 ? <LogoField key={(a.product.screenshots ?? []).length} label="Add a picture" onChange={u => { if (/^(https:\/\/|\/media\/)/.test(u)) setA(v => ({ ...v, product: { ...v.product, screenshots: [...(v.product?.screenshots ?? []), u] } })); }} /> : null}</div> : null}
    <div className="row mt" style={{ gap: 8, alignItems: 'center' }}>
      <input aria-label="Reason" placeholder="Reason for this change (required)" value={reason} onChange={e => setReason(e.target.value)} style={{ minWidth: 280 }} />
      <button className="btn prism" disabled={reason.trim().length < 3 || !a.name || !aid} onClick={save}>Send for approval</button>
      <button className="btn ghost" onClick={onDone}>Cancel</button>{msg ? <span className="small">{msg}</span> : null}
    </div>
  </Card>;
}

export function AppFamily() {
  const { Card, Pill, Toggle } = KIT;
  const v = useApi<View>('/admin/app-family'); const [edit, setEdit] = useState<string | null>(null); const [msg, setMsg] = useState<string | null>(null);
  const [sec, setSec] = useState<(Section & { reason: string }) | null>(null);
  if (v.error) return <Off r={v} />;
  if (!v.data) return <p className="muted">Loading…</p>;
  const { live, pending, history, taps, secondPerson, canSwitchSecondPerson, confirmOff, me } = v.data;
  const own = (c: any) => c.byId === me; const canSelf = (c: any) => !secondPerson && c.needsSecond === false;
  const switchSecond = async () => { const on = !secondPerson;
    const confirm = on ? '' : await ask(`With this off, one person can put an Our Apps change live alone. Changes already waiting still need a second person. Type ${confirmOff} to turn it off.`); if (confirm === null) return;
    const reason = await ask('Reason (kept in the audit trail)'); if (!reason) return;
    try { await api('/admin/app-family/second-person', { method: 'PUT', body: { on, reason, confirm } }); setMsg(on ? 'A second person must approve again' : 'Second person is off for Our Apps'); v.reload(); } catch (e) { setMsg((e as Error).message); } };
  const decide = async (cid: string, d: 'approve' | 'reject' | 'withdraw') => { try { const body = { note: '' }; await (d === 'approve' ? api(`/admin/app-family/changes/${cid}/approve`, { method: 'POST', body }) : d === 'reject' ? api(`/admin/app-family/changes/${cid}/reject`, { method: 'POST', body }) : api(`/admin/app-family/changes/${cid}/withdraw`, { method: 'POST', body })); setMsg(d === 'approve' ? 'Approved — live now' : d === 'withdraw' ? 'Withdrawn' : 'Rejected'); v.reload(); } catch (e) { setMsg((e as Error).message); } };
  const cur = (): Section & { reason: string } => sec ?? { ...v.data!.live.section, reason: '' };
  const patch = (x: Partial<Section & { reason: string }>) => setSec({ ...cur(), ...x });
  const proposeSection = async (enabled: boolean) => { const s = cur();
    try { const { reason, ...rest } = s; await api('/admin/app-family/section', { method: 'PUT', body: { ...rest, enabled, reason: reason || (enabled ? 'show section' : 'hide section') } }); setMsg('Sent for approval'); setSec(null); v.reload(); } catch (e) { setMsg((e as Error).message); } };
  const remove = async (id: string) => { const r = await ask(`Reason for removing ${id}?`); if (!r) return; try { await api(`/admin/app-family/apps/${id}?reason=${encodeURIComponent(r)}`, { method: 'DELETE' }); setMsg('Removal sent for approval'); v.reload(); } catch (e) { setMsg((e as Error).message); } };
  const links = async (id: string) => { setMsg('Checking the links…'); try { const r = await api<{ items: { platform: string; ok: boolean; why: string }[] }>(`/admin/app-family/apps/${id}/links`); setMsg(r.items.length ? r.items.map(x => `${x.platform === 'ios' ? 'iPhone' : x.platform === 'web' ? 'Web' : 'Android'}: ${x.ok ? 'opens' : x.why}`).join(' · ') : 'No links saved for this app'); } catch (e) { setMsg((e as Error).message); } };
  const apps = Object.entries(live.apps).sort((a, b) => (a[1].order ?? 99) - (b[1].order ?? 99));
  return <div className="grid">
    {msg ? <p className="small">{msg}</p> : null}
    <Card title="Section & layout" extra={<Toggle label="Section visible" on={live.section.enabled} onClick={() => proposeSection(!live.section.enabled)} />}>
      <div className="grid oaf" style={{ gridTemplateColumns: 'repeat(auto-fit,minmax(220px,1fr))', gap: 10 }}>
        <label>Title<input value={cur().title} onChange={e => patch({ title: e.target.value })} /></label>
        <label>Subtitle<input value={cur().subtitle} onChange={e => patch({ subtitle: e.target.value })} /></label>
        <label>Where it appears<select value={cur().placement ?? 'home'} onChange={e => patch({ placement: e.target.value as any })}>
          <option value="home">Section in the Home feed</option><option value="top">Icon in the top corner (opens a sheet)</option><option value="both">Both</option></select></label>
        <label>Style<select value={cur().style ?? 'cards'} onChange={e => patch({ style: e.target.value as any })}><option value="cards">Cards (logo, name, tagline, button)</option><option value="icons">Icon grid (logo + name)</option></select></label>
        <label>Top-corner icon<select value={cur().topIcon ?? 'library'} onChange={e => patch({ topIcon: e.target.value })}>{['library', 'spark', 'home', 'plus', 'loops', 'film', 'bell', 'user'].map(i => <option key={i} value={i}>{codeWord(i)}</option>)}</select></label>
        <LogoField label="Top-corner image (replaces the icon)" value={cur().topImageUrl} onChange={u => patch({ topImageUrl: u })} />
        <label>Top-corner label (screen readers)<input value={cur().topLabel ?? ''} onChange={e => patch({ topLabel: e.target.value })} /></label>
        <label>Button text (blank = "Get the Android app" / "Get the iPhone app")<input value={cur().openLabel ?? ''} onChange={e => patch({ openLabel: e.target.value })} /></label>
      </div>
      <div className="row mt" style={{ gap: 8, alignItems: 'center' }}>
        <label className="row" style={{ gap: 6 }}><input type="checkbox" checked={cur().showTagline !== false} onChange={e => patch({ showTagline: e.target.checked })} /> Show taglines</label>
        <input aria-label="Reason" placeholder="Reason (required)" value={cur().reason} onChange={e => patch({ reason: e.target.value })} style={{ minWidth: 240 }} />
        <button className="btn sm prism" disabled={!sec || cur().reason.trim().length < 3} onClick={() => proposeSection(live.section.enabled)}>Send layout for approval</button>
      </div>
      <p className="muted small">The switch hides the whole thing (section and top-corner icon). {secondPerson ? 'Every change goes live only after a second person approves.' : 'Second person is off: whoever proposes a change can approve it, as a separate step.'}</p>
    </Card>
    <Card title="Second person must approve" extra={canSwitchSecondPerson ? <Toggle label="Second person must approve" on={secondPerson} onClick={switchSecond} /> : <Pill tone={secondPerson ? 'green' : 'amber'}>{secondPerson ? 'on' : 'off'}</Pill>}>
      <p className="muted small">Only the owner can change this, and every change is kept in the history. It covers Our Apps only: prices and price rules always need a second person.</p>
    </Card>
    <Card title={`Waiting for approval (${pending.length})`}>
      {!pending.length ? <p className="muted">Nothing waiting.</p> : <table><thead><tr><th>Change</th><th>By</th><th>Reason</th><th>When</th><th /></tr></thead><tbody>
        {pending.map(c => <tr key={c.id}><td><b>{codeWord(c.kind)}</b> {c.target}{c.payload?.enabled !== undefined ? <span className="small muted"> · {c.payload.enabled ? 'on' : 'off'}</span> : null}</td>
          <td className="small">{c.by}</td><td className="small">{c.reason}</td><td className="small">{when(c.at)}</td>
          <td className="row" style={{ gap: 6 }}>{!own(c) || canSelf(c) ? <button className="btn sm prism" onClick={() => decide(c.id, 'approve')}>{own(c) ? 'Approve my own change' : 'Approve'}</button> : <span className="small muted">Needs another person</span>}{!own(c) ? <button className="btn sm ghost" onClick={() => decide(c.id, 'reject')}>Reject</button> : <button className="btn sm ghost" onClick={() => decide(c.id, 'withdraw')}>Withdraw</button>}</td></tr>)}
      </tbody></table>}
    </Card>
    {edit !== null ? <Editor id={edit} app={edit ? live.apps[edit] : blank()} onDone={() => { setEdit(null); v.reload(); }} /> : null}
    <Card title="Apps" extra={<PageActions><button className="btn sm prism" onClick={() => setEdit('')}>Add an app</button></PageActions>}>
      <table><thead><tr><th>App</th><th>Shown</th><th>Android</th><th>iPhone</th><th>Web</th><th>Where</th><th>Taps</th><th /></tr></thead><tbody>
        {apps.map(([id, a]) => <tr key={id}>
          <td><b>{a.name}</b>{a.selfApp ? <div className="small muted">update info · latest {a.android?.latestVersion || '—'} / {a.ios?.latestVersion || '—'}</div> : <div className="small muted">{a.tagline}</div>}</td>
          <td>{a.selfApp ? <Pill tone="amber">not a card</Pill> : <Pill tone={a.enabled ? 'green' : 'red'}>{a.enabled ? 'on' : 'off'}</Pill>}</td>
          {(['android', 'ios', 'web'] as const).map(p => <td key={p} className="small">{a[p]?.url ? <>{KIND[a[p].kind ?? 'link']}{a[p].enabled ? '' : ' (off)'}</> : '—'}</td>)}
          <td className="small">{a.selfApp ? '—' : a.where?.scope === 'regions' ? [...(a.where.states ?? []), ...(a.where.cities ?? [])].join(', ') : 'Everywhere'}</td>
          <td className="small">{['android', 'ios', 'web'].map(p => taps[`${id}:${p}`] ?? 0).reduce((x, y) => x + y, 0)}</td>
          <td className="row" style={{ gap: 6 }}><button className="btn sm ghost" onClick={() => setEdit(id)}>Edit</button><button className="btn sm ghost" onClick={() => void links(id)}>Check links</button>{!a.selfApp ? <button className="btn sm ghost" onClick={() => remove(id)}>Remove</button> : null}</td>
        </tr>)}</tbody></table>
    </Card>
    <Card title="Recent decisions">{!history.length ? <p className="muted">None yet.</p> : <ul className="small">{history.slice(0, 15).map(c => <li key={c.id}>{when(c.decidedAt)} · {codeWord(c.kind)} {c.target} · <b>{codeWord(c.status)}</b> by {c.decidedBy} (proposed by {c.by}){c.selfApproved ? <b> · self-approved</b> : null}</li>)}</ul>}</Card>
  </div>;
}
