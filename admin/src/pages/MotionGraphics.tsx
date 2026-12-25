/* Motion & Graphics (owner approved 28 Nov 2026: 266 places). Master switch and speed stay in Theme Studio
   (theme.<module>.motion). Here: per-area and per-place switches (config `motion`, saved into the chosen layer
   with history + rollback like every layer) and admin artwork slots (images already uploaded via /uploads).
   API: /admin/motion/catalogue, /admin/config/layers, PUT /admin/config/{layer}, /admin/motion/assets. */
import { useCallback, useMemo, useState } from 'react';
import { KIT } from '../App';
import { api, useApi, useSettingsChanged } from '../api';
import { codeWord } from '../plainWords';

type Place = { key: string; area: string; default: boolean; upload: boolean; heavy: boolean };
type Motion = { master?: boolean; areas: Record<string, boolean>; places: Record<string, boolean>; [k: string]: unknown };
type Cat = { areas: string[]; places: Place[] };
type Slot = { key: string; area: string; asset: { mediaUrl: string; alt: string; startAt?: number | null; endAt?: number | null } | null };
const nice = (s: string) => s.replace(/^r\d+[-_ ]/i, '').replace(/[-_]/g, ' ').replace(/\b\w/g, c => c.toUpperCase());      // no build-ticket number in front of a group's name
const label = (k: string) => k.split('.')[1].replace(/^r72_/, '').replace(/_/g, ' ');
// R72 (owner confirmed 2 Dec): the 626 new places carry keys "<module>.r72_…" in areas "r72-…"; all start OFF.
const isNew = (p: Place) => p.area.startsWith('r72-');
const SETS = { all: 'All places', orig: 'Original 266', r72: 'New 626 (2 Dec)' } as const;
const MODS = { all: 'All modules', glow: 'Glow', hush: 'Hush', both: 'Both', ads: 'Ads Manager', admin: 'Admin' } as const;

export function MotionGraphics() {
  const { Card, ApiErr } = KIT;
  const cat = useApi<Cat>('/admin/motion/catalogue'); const layers = useApi<any>('/admin/config/layers'); const slots = useApi<Slot[]>('/admin/motion/assets');
  const [layer, setLayer] = useState('base'); const [draft, setDraft] = useState<Motion | null>(null);
  useSettingsChanged(useCallback(() => setDraft(null), []));      // the draft was made from the older settings
  const [q, setQ] = useState(''); const [set, setSet] = useState<keyof typeof SETS>('all'); const [mod, setMod] = useState<keyof typeof MODS>('all'); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const cur = useMemo<Motion>(() => draft ?? (layers.data?.layers?.[layer]?.motion ?? { areas: {}, places: {} }), [draft, layers.data, layer]);
  if (!cat.data || !layers.data) return (cat.error || layers.error) ? <ApiErr msg={(cat.error || layers.error)!} retry={() => { cat.reload(); layers.reload(); }} /> : <Card title="Motion & Graphics"><p className="muted">Loading…</p></Card>;
  const eff = (p: Place) => cur.master === false ? false : cur.areas?.[p.area] === false ? false : (cur.places?.[p.key] ?? p.default);
  const setArea = (a: string, v: boolean) => setDraft({ ...cur, areas: { ...(cur.areas ?? {}), [a]: v }, places: { ...(cur.places ?? {}) } });
  const setMany = (ps: Place[], v: boolean) => setDraft({ ...cur, areas: { ...(cur.areas ?? {}) }, places: { ...(cur.places ?? {}), ...Object.fromEntries(ps.map(p => [p.key, v])) } });
  const keep = (p: Place) => (set === 'all' || (set === 'r72') === isNew(p)) && (mod === 'all' || p.key.startsWith(`${mod}.`));
  const setPlace = (k: string, v: boolean) => setDraft({ ...cur, areas: { ...(cur.areas ?? {}) }, places: { ...(cur.places ?? {}), [k]: v } });
  const save = async () => { if (!draft || busy) return; setBusy(true); setMsg(null);
    try { const full = { ...(layers.data.layers?.[layer] ?? {}), motion: draft }; await api(`/admin/config/${encodeURIComponent(layer)}`, { method: 'PUT', body: full }); setDraft(null); layers.reload(); setMsg(`Saved to ${layer} — the apps pick it up on their next config refresh`); }
    catch (e: any) { setMsg(e?.message ?? String(e)); } finally { setBusy(false); } };
  const on = cat.data.places.filter(eff).length;
  return (
    <div className="grid">
      <Card title={`Motion & Graphics · ${on} of ${cat.data.places.length} on`}>
        <p className="small muted">Animation speed and the per-module switch are in Theme Studio (Motion). The phone's Reduce Motion setting always turns everything off.</p>
        <div className="row small">
          <label><input type="checkbox" checked={cur.master !== false} onChange={e => setDraft({ ...cur, master: e.target.checked })} /> <b>All motion on</b> (master: off stops every animation everywhere, games included)</label>
          <label><input type="checkbox" checked={cur.areas?.games !== false} disabled={cur.master === false} onChange={e => setArea('games', e.target.checked)} /> Games area on</label>
        </div>
        {msg ? <p className="small" role="status">{msg}</p> : null}
        <div className="row">
          <label className="small">Layer <select value={layer} onChange={e => { setLayer(e.target.value); setDraft(null); }}>{Object.keys(layers.data.layers ?? { base: {} }).map(k => <option key={k} value={k}>{codeWord(k)}</option>)}</select></label>
          <select aria-label="Which places" value={set} onChange={e => setSet(e.target.value as keyof typeof SETS)}>{Object.entries(SETS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
          <select aria-label="Module" value={mod} onChange={e => setMod(e.target.value as keyof typeof MODS)}>{Object.entries(MODS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>
          <input placeholder="Search places" value={q} onChange={e => setQ(e.target.value)} aria-label="Search places" />
          <button className="btn sm prism" disabled={!draft || busy} onClick={save}>{busy ? 'Saving…' : 'Save changes'}</button>
          {draft ? <button className="btn sm ghost" onClick={() => setDraft(null)}>Discard</button> : null}
        </div>
      </Card>
      {cat.data.areas.map(a => {
        const ps = cat.data!.places.filter(p => p.area === a && keep(p) && (!q || p.key.includes(q.toLowerCase().replace(/\s+/g, '_'))));
        if (!ps.length) return null; const areaOn = cur.areas?.[a] !== false;
        return <Card key={a} title={`${nice(a)} · ${ps.filter(eff).length}/${ps.length}`}>
          <div className="row small"><label><input type="checkbox" checked={areaOn} onChange={e => setArea(a, e.target.checked)} /> Whole area on</label>
            <button className="btn sm ghost" disabled={!areaOn || ps.every(eff)} onClick={() => setMany(ps, true)}>Turn these {ps.length} on</button>
            <button className="btn sm ghost" disabled={!areaOn || !ps.some(eff)} onClick={() => setMany(ps, false)}>Turn these off</button></div>
          <div className="row" style={{ flexWrap: 'wrap', gap: 10, opacity: areaOn ? 1 : 0.5 }}>
            {ps.map(p => <label key={p.key} className="small" style={{ minWidth: 190 }}><input type="checkbox" disabled={!areaOn} checked={cur.places?.[p.key] ?? p.default} onChange={e => setPlace(p.key, e.target.checked)} /> {label(p.key)}{p.heavy ? ' · heavy' : ''}{p.upload ? ' · artwork' : ''}</label>)}
          </div>
        </Card>;
      })}
      <Card title="Artwork slots">
        <p className="small muted">Upload the image in Media first, then paste its /media/… link. Images only (PNG, WebP, SVG, GIF, JPEG) that passed the safety check. Optional start/end dates for festivals.</p>
        {slots.error ? <ApiErr msg={slots.error} off={slots.off} retry={slots.reload} /> : (slots.data ?? []).map(s => <SlotRow key={s.key} s={s} done={() => slots.reload()} />)}
      </Card>
    </div>
  );
}

function SlotRow({ s, done }: { s: Slot; done: () => void }) {
  const [url, setUrl] = useState(s.asset?.mediaUrl ?? ''); const [alt, setAlt] = useState(s.asset?.alt ?? '');
  const [from, setFrom] = useState(s.asset?.startAt ? new Date(s.asset.startAt).toISOString().slice(0, 10) : ''); const [to, setTo] = useState(s.asset?.endAt ? new Date(s.asset.endAt).toISOString().slice(0, 10) : '');
  const [msg, setMsg] = useState<string | null>(null);
  const ist = (d: string) => d ? new Date(`${d}T00:00:00+05:30`).getTime() : null;
  const put = async (mediaUrl: string | null) => { setMsg(null); try { await api(`/admin/motion/assets/${s.key}`, { method: 'PUT', body: { mediaUrl, alt, startAt: ist(from), endAt: ist(to) } }); setMsg(mediaUrl ? 'Saved successfully.' : 'Removed'); done(); } catch (e: any) { setMsg(e?.message ?? String(e)); } };
  return (
    <div className="row small" style={{ flexWrap: 'wrap', gap: 8, borderTop: '1px solid var(--line, #e2e6f0)', paddingTop: 8 }}>
      <b style={{ minWidth: 170 }}>{label(s.key)}</b>
      <input placeholder="/media/…png" value={url} onChange={e => setUrl(e.target.value)} aria-label={`Artwork for ${label(s.key)}`} />
      <input placeholder="Describe the image" value={alt} onChange={e => setAlt(e.target.value)} aria-label="Alt text" />
      <label>From (IST) <input type="date" value={from} onChange={e => setFrom(e.target.value)} /></label>
      <label>To <input type="date" value={to} onChange={e => setTo(e.target.value)} /></label>
      <button className="btn sm" disabled={!url} onClick={() => put(url)}>Save</button>
      {s.asset ? <button className="btn sm ghost" onClick={() => put(null)}>Use built-in</button> : null}
      {msg ? <span role="status">{msg}</span> : null}
    </div>
  );
}
