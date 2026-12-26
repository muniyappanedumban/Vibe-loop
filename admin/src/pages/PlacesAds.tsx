// "Places and ads" (owner 15 Dec): the circle's smallest and widest size, the place parts of VibeMap, and which ways an ad can look, for whom. One card, no second copy of anything:
// the circle and who-may-use are in /admin/ads/policy (radius, shop.looksFor), a look's own switch is the one of the Promotion Centre, the place parts are the ones of Places and travel.
import { noted } from '../noted';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi, ApprovalPending } from '../api';
import { TurnOn } from '../TurnOn';
import { circleProblem, LOOKS, PLACE_PARTS, WHO, withWho, type LooksFor } from '../shopAds';
import { codeWord } from '../plainWords';

type Policy = { radius?: { enabled: boolean; minKm: number; maxKm: number }; shop?: { looksFor?: LooksFor } };
const reasonFor = async (what: string) => { const r = await noted(`${what}\nWhy? (kept in the history)`); return r && r.trim().length >= 5 ? r.trim() : null; };

export function PlacesAds() {
  const { Card, Toggle, Pill } = KIT; const pol = useApi<Policy>('/admin/ads/policy'), promo = useApi<{ formats: Record<string, boolean> }>('/admin/promotions/settings'), places = useApi<{ switches: { key: string; on: boolean }[] }>('/admin/travel');
  const [msg, setMsg] = useState<string | null>(null), [busy, setBusy] = useState(false), [size, setSize] = useState<{ min?: string; max?: string }>({});
  const save = async (what: string, f: (reason: string) => Promise<unknown>, after: () => void) => { const reason = await reasonFor(what); if (!reason) { setMsg('Nothing changed: a reason of 5 letters or more is needed.'); return; }
    setBusy(true); setMsg(null); try { await f(reason); setMsg('Saved successfully.'); after(); } catch (e) { setMsg(e instanceof ApprovalPending ? e.message : `Not saved: ${(e as Error).message}`); } finally { setBusy(false); } };
  const policy = (what: string, body: object) => save(what, reason => api('/admin/ads/policy', { method: 'PUT', body: { ...body, reason } }), () => { setSize({}); pol.reload(); });
  const rad = { enabled: false, minKm: 1, maxKm: 100, ...pol.data?.radius }, min = size.min ?? String(rad.minKm), max = size.max ?? String(rad.maxKm), bad = circleProblem(min, max), changed = Number(min) !== rad.minKm || Number(max) !== rad.maxKm;
  const who = pol.data?.shop?.looksFor ?? {}; const open = (k: string) => promo.data?.formats[k] === true;
  return <Card title="Places and ads" extra={<Pill tone={rad.enabled ? 'mint' : 'gray'}>{rad.enabled ? 'circle on' : 'circle off'}</Pill>}>
    {msg ? <p className="note" role="status"><b>{msg}</b></p> : null}
    {pol.error ? <p className="muted">The ad settings could not be read: {pol.error}</p> : !pol.data ? <p className="muted">Loading…</p> : <>
      <h4>The circle around a place</h4>
      <div className="frow"><div className="grow"><b>Businesses can choose a place and a distance</b><small>Off: ads go by town and PIN code only. Ads already approved with a circle stop matching by it.</small></div>
        <Toggle disabled={busy} label="Businesses can choose a place and a distance" on={rad.enabled} onClick={() => void policy(`Turn the circle ${rad.enabled ? 'off' : 'on'} for every business?`, { radius: { enabled: !rad.enabled } })} /></div>
      <div className="frow"><div className="grow"><b>Smallest circle, in km</b><small>From 0.5. A very small circle can point to a few homes, so 1 km or more is safer.</small></div><input aria-label="Smallest circle, in km" inputMode="decimal" maxLength={5} style={{ width: 90 }} value={min} onChange={e => setSize({ ...size, min: e.target.value })} /></div>
      <div className="frow"><div className="grow"><b>Widest circle, in km</b><small>Up to 500.</small></div><input aria-label="Widest circle, in km" inputMode="decimal" maxLength={5} style={{ width: 90 }} value={max} onChange={e => setSize({ ...size, max: e.target.value })} /></div>
      {bad ? <p className="errbox" role="alert">{bad}</p> : null}
      <div className="row mt"><button className="btn sm" disabled={busy || !!bad || !changed} onClick={() => void policy('Save the circle sizes?', { radius: { minKm: Number(min), maxKm: Number(max) } })}>Save</button></div>
      <h4>How an ad can look</h4>
      <p className="muted small">On: businesses can use it. Nothing ticked under “Only for”: every business. A tick keeps it for those accounts; ads already made stay.</p>
      <div style={{ overflowX: 'auto' }}><table><thead><tr><th>Look</th><th>On</th>{WHO.map(([k, n]) => <th key={k}>Only for {n}</th>)}</tr></thead><tbody>{LOOKS.map(([k, n]) => <tr key={k}><td><b>{n}</b></td>
        <td>{promo.data ? <Toggle disabled={busy} label={`${n}: on`} on={open(k)} onClick={() => void save(`Turn “${n}” ${open(k) ? 'off' : 'on'}? This is the same switch as in the Promotion Centre.`, () => api('/admin/promotions/settings', { method: 'PUT', body: { formats: { [k]: !open(k) } } }), promo.reload)} /> : <span className="muted small">{promo.error ? 'Marketing staff only' : '…'}</span>}</td>
        {WHO.map(([w, label]) => <td key={w}><input type="checkbox" disabled={busy} aria-label={`${n}: only for ${label}`} checked={!!who[k]?.includes(w)} onChange={() => void policy(`Change who may use “${n}”?`, { shop: { looksFor: withWho(who, k, w) } })} /></td>)}</tr>)}</tbody></table></div></>}
    <StoryPagesCard />
    <h4>Places on VibeMap</h4>
    {places.data ? PLACE_PARTS.map(([k, n, line]) => { const on = places.data!.switches.find(s => s.key === k)?.on === true; return <div key={k} className="frow"><div className="grow"><b>{n}</b><small>{line}</small></div><Pill tone={on ? 'mint' : 'gray'}>{on ? 'on' : 'off'}</Pill></div>; }) : <p className="muted">{places.error ? 'Your role can’t see the place switches.' : 'Loading…'}</p>}
    <p className="muted small">Switch these for everyone, Glow or Hush in <a className="link" href="#/travel">Places and travel</a>.</p>
  </Card>;
}

type Limits = Record<string, { mediaMax: number; maxSec: number | null; titleMax: number; bodyMax: number }>;
/** How many pages a story ad may have. Shown only while "Story ads with several pages" is on: before that every story ad has one. */
function StoryPagesCard() {
  const d = useApi<{ limits: Limits; storyPages?: boolean }>('/admin/ads/format-limits'), on = d.data?.storyPages === true; const [msg, setMsg] = useState<string | null>(null), [busy, setBusy] = useState(false); const now = d.data?.limits.blink;
  if (!on) return <><p className="muted small">Story ads have one page now.</p><TurnOn k="adStoryPages" title="Story ads with several pages" then={d.reload} /></>;
  const pick = async (n: number) => { if (!now || !d.data) return; const reason = await reasonFor(`A story ad may have ${n} ${n === 1 ? 'page' : 'pages'}?`); if (!reason) { setMsg('Nothing changed: a reason of 5 letters or more is needed.'); return; }
    setBusy(true); setMsg(null); try { await api('/admin/ads/format-limits', { method: 'PUT', body: { limits: { ...d.data.limits, blink: { ...now, mediaMax: n } }, reason } }); setMsg('Saved successfully.'); d.reload(); } catch (e) { setMsg(`Not saved: ${(e as Error).message}`); } finally { setBusy(false); } };
  return <div className="frow"><div className="grow"><b>Most pages in a story ad</b><small>1 to 5. Ads already made keep their pages.</small>{msg ? <small role="status">{msg}</small> : null}</div>
    <select aria-label="Most pages in a story ad" disabled={busy || !now} value={now?.mediaMax ?? 1} onChange={e => void pick(Number(e.target.value))}>{[1, 2, 3, 4, 5].map(n => <option key={n} value={n}>{codeWord(n)}</option>)}</select></div>;
}
