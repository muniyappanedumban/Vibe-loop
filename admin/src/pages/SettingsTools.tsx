/* Settings tools (R67, audit rows 56–59). Three things the server already did and the panel had no screen for:
   1. What one person gets for a setting, and which layer decided it   GET /admin/config/effective (the look is written to the audit log)
   2. The control tree: module → features, read-only                   GET /admin/config/tree
   3. A change saved as a draft, reviewed, then published with a reason PUT …/draft · POST …/publish, for everyone, one person,
      a role, a city or a kind of phone (a person's own layer can only switch things off). */
import { noted } from '../noted';
import { useEffect, useMemo, useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { was, withTag } from '../settingsTag';
import { WHO, DEVICES, layerKey, withSwitch, changes, say, personProblem, type Layer, type WhoKind } from '../settingsTools';
import { codeWord } from '../plainWords';

type Eff = { path: string; value: unknown; decidedBy: string; layersAsked: string[] };
type Tree = { modules: { module: string; on: boolean; features: { key: string; on: boolean; dependsOn: string[]; sides: string[] }[] }[] };
type Layers = { layers: Record<string, Layer>; tags: Record<string, string> };
const errText = (e: unknown) => e instanceof Error ? e.message : 'The server refused.';
const show = (v: unknown) => v === null || v === undefined ? 'Nothing is set' : v === true ? 'On' : v === false ? 'Off' : typeof v === 'object' ? JSON.stringify(v) : String(v);
const decided = (d: string) => d === 'default' ? 'The app default (no layer sets it)' : d === 'base' ? 'The settings for everyone' : d.startsWith('user:') ? 'This person\'s own layer' : d.includes('/') ? 'A hold, schedule, rollout or release lock' : `The layer ${d}`;

function OnePerson() {
  const { Card } = KIT;
  const [uid, setUid] = useState(''); const [path, setPath] = useState('features.'); const [plat, setPlat] = useState('');
  const [out, setOut] = useState<Eff | null>(null); const [err, setErr] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const ok = /^[A-Za-z0-9_]{2,40}$/.test(uid.trim()) && /^[A-Za-z0-9_.]{3,200}$/.test(path.trim()) && !path.trim().endsWith('.');
  const look = async () => {
    setBusy(true); setErr(null); setOut(null);
    try { setOut(await api<Eff>(`/admin/config/effective?userId=${encodeURIComponent(uid.trim())}&path=${encodeURIComponent(path.trim())}${plat ? '&platform=' + plat : ''}`)); }
    catch (e) { setErr(errText(e)); } finally { setBusy(false); }
  };
  return <Card title="What one person gets">
    <p className="muted">Shows the value this person's app receives for one setting, and what decided it. Each look is written to Change history.</p>
    <div className="frow">
      <label className="grow">Person ID<input value={uid} onChange={e => setUid(e.target.value)} placeholder="From the People page" /></label>
      <label className="grow">Setting<input value={path} onChange={e => setPath(e.target.value)} placeholder="features.echoes" /></label>
      <label>Phone<select value={plat} onChange={e => setPlat(e.target.value)}><option value="">Any</option>{DEVICES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
      <button className="btn prism" disabled={!ok || busy} onClick={look}>Show</button>
    </div>
    {err ? <p className="muted" role="alert">{err}</p> : null}
    {out ? <table><thead><tr><th>Setting</th><th>Value</th><th>Decided by</th><th>Layers checked, in order</th></tr></thead>
      <tbody><tr><td>{out.path}</td><td><b>{show(out.value)}</b></td><td>{decided(out.decidedBy)}</td><td>{out.layersAsked.join(' → ') || 'None'}</td></tr></tbody></table> : null}
  </Card>;
}

function ControlTree() {
  const { Card, Pill, Search, FEATURE_DESC } = KIT;
  const t = useApi<Tree>('/admin/config/tree'); const [q, setQ] = useState(''); const [open, setOpen] = useState<string | null>(null);
  const desc = FEATURE_DESC as Record<string, string>;
  const mods = useMemo(() => (t.data?.modules ?? []).map(m => ({ ...m, features: m.features.filter(f => !q || (f.key + ' ' + (desc[f.key] ?? '')).toLowerCase().includes(q.toLowerCase())) })).filter(m => m.features.length), [t.data, q, desc]);
  if (t.error) return <Card title="Control tree"><Off r={t} /></Card>;
  if (!t.data) return <Card title="Control tree"><p className="muted">Loading…</p></Card>;
  return <Card title="Control tree" extra={<Search v={q} set={setQ} ph="Find a feature" />}>
    <p className="muted">Each part of the app and the features under it, as they are for everyone right now. To change one, open Switch desk.</p>
    {mods.length ? null : <p className="muted">No feature matches “{q}”.</p>}
    {mods.map(m => { const on = m.features.filter(f => f.on).length; const isOpen = !!q || open === m.module;
      return <div key={m.module}>
        <button className="frow" style={{ width: '100%', textAlign: 'left', background: 'none', border: 0, cursor: 'pointer' }} aria-expanded={isOpen} onClick={() => setOpen(isOpen ? null : m.module)}>
          <span className="grow"><b>{codeWord(m.module)}</b><small>{on} of {m.features.length} features on</small></span>
          <Pill tone={m.on ? 'mint' : 'red'}>{m.on ? 'ON' : 'OFF'}</Pill>
        </button>
        {isOpen ? <table><thead><tr><th>Feature</th><th>What it is</th><th>Needs</th><th>Now</th></tr></thead><tbody>
          {m.features.slice(0, 200).map(f => <tr key={f.key}><td>{f.key}</td><td>{desc[f.key] ?? ''}</td><td>{f.dependsOn.join(', ')}</td><td><Pill tone={f.on ? 'mint' : 'gray'}>{f.on ? 'On' : 'Off'}</Pill></td></tr>)}
        </tbody></table> : null}
      </div>; })}
  </Card>;
}

function DraftPublish() {
  const { Card, Pill, FEATURE_DESC } = KIT;
  const [kind, setKind] = useState<WhoKind>('base'); const [val, setVal] = useState('');
  const key = layerKey(kind, val);
  const layers = useApi<Layers>('/admin/config/layers'); const reg = useApi<{ key: string }[]>('/admin/features/registry');
  const [live, setLive] = useState<Layer | null>(null); const [draft, setDraft] = useState<Layer | null>(null); const [saved, setSaved] = useState<string | null>(null);
  const [by, setBy] = useState<string | null>(null); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [pick, setPick] = useState('');
  useEffect(() => {
    setLive(null); setDraft(null); setSaved(null); setBy(null); setMsg(null);
    if (!key || !layers.data) return;
    let gone = false;
    (async () => {
      try {
        let l: Layer;
        if (key.startsWith('user:')) { const r = await api<{ layer: Layer; tag: string }>(`/admin/config-person/${encodeURIComponent(key.slice(5))}`); l = withTag(r.layer, r.tag); }
        else l = layers.data!.layers[key] ?? {};
        const d = await api<{ draft: Layer | null; by: string | null }>(`/admin/config/${encodeURIComponent(key)}/draft`);
        if (gone) return;
        setLive(l); setDraft(d.draft ?? l); setSaved(d.draft ? JSON.stringify(d.draft) : null); setBy(d.by);
      } catch (e) { if (!gone) setMsg(errText(e)); }
    })();
    return () => { gone = true; };
  }, [key, layers.data]);
  const list = live && draft ? changes(live, draft) : []; const bad = key && draft ? personProblem(key, draft) : null;
  const unsaved = !!draft && JSON.stringify(draft) !== (saved ?? JSON.stringify(live));
  const known = (reg.data ?? []).some(r => r.key === pick.trim());
  const set = (v: boolean | null) => { if (draft && known) { setDraft(withSwitch(draft, pick.trim(), v)); setPick(''); } };
  const act = async (f: () => Promise<string>) => { setBusy(true); setMsg(null); try { setMsg(await f()); } catch (e) { setMsg(errText(e)); } finally { setBusy(false); } };
  const saveDraft = () => act(async () => { await api(`/admin/config/${encodeURIComponent(key!)}/draft`, { method: 'PUT', body: draft }); setSaved(JSON.stringify(draft)); return 'Draft saved. Nothing is live yet.'; });
  const publish = async () => {
    const r = await noted('a draft of settings was published');
    if (r.length < 5) { setMsg('Not published: a reason of at least 5 characters is needed.'); return; }
    act(async () => {
      const a = await api<{ ok?: boolean; version?: number }>(`/admin/config/${encodeURIComponent(key!)}/publish` + was(live), { method: 'POST', body: { reason: r } });
      layers.reload(); return a.ok ? `Published. Settings version ${a.version}.` : 'Sent for approval. A second person must approve it before it goes live.';
    });
  };
  return <Card title="Draft, then publish">
    <p className="muted">Pick who the change is for, set switches, save the draft, check the list, then publish with a reason. A draft changes nothing for users.</p>
    <div className="frow">
      <label>Who it is for<select value={kind} onChange={e => { setKind(e.target.value as WhoKind); setVal(''); }}>{WHO.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
      {kind === 'device' ? <label>Phone<select value={val} onChange={e => setVal(e.target.value)}><option value="">Choose</option>{DEVICES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></label>
        : kind !== 'base' ? <label className="grow">{kind === 'user' ? 'Person ID' : kind === 'role' ? 'Role' : 'City'}<input value={val} onChange={e => setVal(e.target.value)} placeholder={kind === 'user' ? 'From the People page' : kind === 'role' ? 'creator' : 'Chennai'} /></label> : null}
      {key ? <Pill tone="violet">{key}</Pill> : <small className="muted">Type who it is for to begin.</small>}
    </div>
    {kind === 'user' ? <p className="muted">One person's settings can only switch a feature off for them. They cannot give a person something that is off for everyone.</p> : null}
    {draft && key ? <>
      <div className="frow">
        <label className="grow">Feature<input list="st-features" value={pick} onChange={e => setPick(e.target.value)} placeholder="Type a feature name" /></label>
        <datalist id="st-features">{(reg.data ?? []).slice(0, 3000).map(r => <option key={r.key} value={r.key}>{(FEATURE_DESC as Record<string, string>)[r.key] ?? ''}</option>)}</datalist>
        {kind === 'user' ? null : <button className="btn sm" disabled={!known || busy} onClick={() => set(true)}>Set on</button>}
        <button className="btn sm" disabled={!known || busy} onClick={() => set(false)}>Set off</button>
        <button className="btn sm ghost" disabled={!known || busy} onClick={() => set(null)}>Clear</button>
      </div>
      {by && saved ? <p className="muted">A draft saved by {by} is loaded.</p> : null}
      {list.length ? <table><thead><tr><th>Feature</th><th>Live now</th><th>After publishing</th></tr></thead>
        <tbody>{list.map(c => <tr key={c.key}><td>{c.key}</td><td>{say(c.was)}</td><td><b>{say(c.now)}</b></td></tr>)}</tbody></table>
        : <p className="muted">No changes yet. This group has {Object.keys(live?.features ?? {}).length} switch(es) set live.</p>}
      {bad ? <p className="muted" role="alert">“{bad}” is set to on. One person's settings can only switch things off: clear it or set it off.</p> : null}
      <div className="frow">
        <button className="btn" disabled={busy || !unsaved || !!bad} onClick={saveDraft}>Save draft</button>
        <button className="btn prism" disabled={busy || unsaved || !saved || !list.length || !!bad} onClick={publish}>Publish</button>
        {unsaved ? <small className="muted">Save the draft before publishing.</small> : null}
      </div>
    </> : null}
    {msg ? <p className="muted" role="status">{msg}</p> : null}
  </Card>;
}

export function SettingsTools() { return <><OnePerson /><DraftPublish /><ControlTree /></>; }
