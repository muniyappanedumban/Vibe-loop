/* A part of a page that is switched off, with its switch in the same place. One press turns it on, together with what it needs (backend turn_on.py).
   No question is asked. What comes on with it is written beside the switch before it is pressed. */
import { useEffect, useRef, useState } from 'react';
import { KIT } from './App';
import { type ApiError, ApprovalPending, SWITCHED_OFF, api, loadError, useApi } from './api';
import { noted, yesLine, type Asks } from './noted';
import { sure } from './Ask';
import { claim, forgetClosed, leftOver, pathsOf, useClosed } from './switchedOff';

export type Look = { key: string; name: string; purpose?: string; on: boolean; also: { key: string; name: string }[]; stop: string | null; note: string | null; asks?: Asks; /** takes back exactly this press */ undo?: string };
/** One press: at once, or after one Yes when money, ads, a licence or protection is in it or comes along. null: they said no. Payments for everyone keep their own question (WhyDoor). */
export async function pressOn(key: string, from: string): Promise<Partial<Look> | null> {
  const at = `/admin/turn-on/${encodeURIComponent(key)}`; if (key === 'payments') return api<Partial<Look>>(at, { method: 'PUT' });
  const d = await api<Look>(at); if (d.stop) throw new Error(d.stop); const q = yesLine(key, d.name, d.asks);
  return q && !await sure(q) ? null : api<Partial<Look>>(at, { method: 'PUT', why: `Switched on from ${from}${q ? ', confirmed with Yes' : ''}` });
}
export const undoPress = (id: string) => api<{ back: string[]; left: string[] }>('/admin/turn-on-undo', { method: 'POST', body: { id } });
const list = (names: string[]) => names.length < 2 ? names.join('') : `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}`;

/** k: the switch. title: the page's own name for the part. then: load the part again (otherwise the whole page is shown afresh). */
export function TurnOn({ k, title, then, quiet }: { k: string; title?: string; then?: () => void; quiet?: boolean }) {
  const { Toggle } = KIT;
  const look = useApi<Look>(`/admin/turn-on/${encodeURIComponent(k)}`); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => quiet ? undefined : claim(k), [k, quiet]);
  const d = look.data; const name = title ?? d?.name ?? 'This part';
  const press = async () => {
    setBusy(true); setMsg(null);
    try {
      const paths = pathsOf(k), did: string[] = []; let next: string | null = k;
      for (let i = 0; next && i < 6; i++) {      // some parts stand behind several switches: one press opens them all
        const r: Partial<Look> | null = await pressOn(next, 'the page that needs it'); if (!r) { if (did.length) break; return; }
        if (!r.on) { setMsg(r.note ?? 'It was saved, but it is still off.'); return; }
        did.push(...(r.also ?? []).map(x => x.name), r.name ?? next); const last: string = next; next = null;
        for (const p of paths) { try { await api(p); } catch (e) { const o = (e as ApiError).off; if (o && o !== last) { next = o; break; } } }
      }
      dispatchEvent(new CustomEvent('vl-said', { detail: `Turned on: ${[...new Set(did)].join(', ')}.` }));
      if (then) then(); else { forgetClosed(); dispatchEvent(new Event('vl-turned-on')); }
    } catch (e) { setMsg(e instanceof ApprovalPending ? 'Sent. A second person must approve it in Approvals, then it comes on.' : `Not turned on. ${(e as Error).message}`); }
    finally { setBusy(false); }
  };
  return <div className="turnon" data-turn-on={k}>
    <div className="grow"><b>{name}</b>
      {d?.purpose ? <small>{d.purpose}</small> : null}
      <small>{look.error ? look.error : d?.stop ?? d?.note ?? (d?.also.length ? `It is switched off. Turning it on also turns on ${list(d.also.map(x => x.name))}, because it cannot work without ${d.also.length > 1 ? 'them' : 'it'}.` : 'It is switched off. Turn it on here to use it.')}</small>
      {msg ? <small role="status" className="turnon__msg">{msg}</small> : null}</div>
    <Toggle label={`Turn on ${name}`} on={false} disabled={busy || !d || !!d.stop} onClick={() => void press()} />
  </div>;
}

/** What went wrong in a request made by hand, in the shape Off reads: the sentence, and the switch that closed the part. */
export type Fail = { error: string; off: string | null };
export const failOf = (e: unknown): Fail => ({ error: loadError(e as Error), off: (e as ApiError).off ?? null });
/** For a part that loaded with an error (r is its useApi): its switch if a switch closed it, otherwise the error itself. */
export function Off({ r, title }: { r: { error: string | null; off?: string | null; reload: () => void }; title?: string }) {
  return r.off ? <TurnOn k={r.off} title={title} then={r.reload} /> : <div className="row wrap" role="alert"><p className="note grow" style={{ margin: 0 }}>{r.error}</p><button className="btn sm ghost" onClick={r.reload}>Try again</button></div>;
}

/** For a card that shows nothing while it loads or when its part is off: a real fault is still said, with Try again. Before, such a card was simply missing. */
export function Quiet({ r, title }: { r: { error: string | null; off?: string | null; reload: () => void }; title: string }) {
  const { Card } = KIT; if (!r.error || r.off || r.error === SWITCHED_OFF || /^requires permission/i.test(r.error)) return null;      // off, or not for this member of staff
  return <Card title={title}><Off r={r} /></Card>;
}

/** The switches a card depends on, in that card: name, what it does, on or off. Turning one on brings what it needs. Staff who may not see switches see nothing. */
export function SwitchHere({ k }: { k: string | string[] }) {
  return <div className="switchhere">{(Array.isArray(k) ? k : [k]).map(x => <OneSwitch key={x} k={x} />)}</div>;
}
const FLIPPED = 'vl-switch-flipped';
function OneSwitch({ k }: { k: string }) {
  const look = useApi<Look>(`/admin/turn-on/${encodeURIComponent(k)}`);
  const again = useRef(look.reload); again.current = look.reload;      // switching on one also switches on what it needs: every row of the page asks again, so none shows an old state
  useEffect(() => { const f = () => again.current(); addEventListener(FLIPPED, f); return () => removeEventListener(FLIPPED, f); }, []);
  return look.data ? <SwitchRow d={look.data} reload={() => dispatchEvent(new Event(FLIPPED))} /> : null;
}
/** One switch whose state is already loaded. */
export function SwitchRow({ d, reload }: { d: Look; reload: () => void }) {
  const { Toggle } = KIT; const k = d.key; const [busy, setBusy] = useState(false); const [msg, setMsg] = useState('');
  useEffect(() => claim(k), [k]);
  const flip = async () => {
    setBusy(true); setMsg('');
    try {
      if (d.on) { await api(`/admin/features/center/${encodeURIComponent(k)}/switch`, { method: 'PUT', body: { on: false, reason: await noted(`Turn OFF: ${d.name}`) } }); setMsg('Saved. It is off now.'); }
      else { const r = await pressOn(k, 'its own page'); if (!r) return; setMsg(r.on ? `Saved. It is on now.${r.also?.length ? ` Also turned on: ${list(r.also.map(x => x.name))}.` : ''}` : r.note ?? 'It was saved, but it is still off.'); }
      reload();
    } catch (e) { setMsg(e instanceof ApprovalPending ? 'Sent. A second person must approve it in Approvals.' : `Not changed. ${(e as Error).message}`); }
    finally { setBusy(false); }
  };
  return <div className="turnon" data-switch-here={k}>
    <div className="grow"><b>{d.name}</b>{d.purpose ? <small>{d.purpose}</small> : null}
      {!d.on && (d.stop || d.note || d.also.length) ? <small>{d.stop ?? d.note ?? `Turning it on also turns on ${list(d.also.map(x => x.name))}.`}</small> : null}
      {msg ? <small role="status" className="turnon__msg">{msg}</small> : null}</div>
    <Toggle label={d.name} on={d.on} disabled={busy || (!d.on && !!d.stop)} onClick={() => void flip()} />
  </div>;
}

/** Parts of the open page that are hidden because they are off: one quiet card at the end, so nobody has to look for the switch elsewhere. */
export function HiddenParts() {
  const keys = leftOver(useClosed()); const { Card } = KIT;
  if (!keys.length) return null;
  return <Card title="More for this page"><p className="muted">{keys.length === 1 ? 'One part of this page is' : `${keys.length} parts of this page are`} hidden because {keys.length === 1 ? 'it is' : 'they are'} switched off.</p>
    {keys.map(k => <TurnOn key={k} k={k} quiet />)}</Card>;
}
