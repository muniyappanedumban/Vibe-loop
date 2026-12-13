/* Main switches (owner 13 Dec): the six whole-product switches on one card at the top of the dashboard. Reads and writes
   /admin/main-switches (backend main_switches.py), which changes the switch that already exists for each: nothing is stored twice.
   Turning one off asks first; every change needs a reason and is kept in the audit log. */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { ask, sure } from '../Ask';

import { switchNote, type MainSwitch } from '../mainSwitchNote';

export function MainSwitches() {
  const { Card, Toggle, Pill } = KIT;
  const q = useApi<MainSwitch[]>('/admin/main-switches'); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  if (q.error) return <Card title="Main switches"><p className="muted">{q.error}</p></Card>;
  if (!q.data) return null;
  const flip = async (s: MainSwitch) => {
    const on = !(s.on || s.heldOff);
    if (!on && !await sure(`Turn off ${s.label}? ${s.offMeans} It stays off for everyone until it is turned on here again.`)) return;
    const r = await ask(`Reason for turning ${s.label} ${on ? 'on' : 'off'} (kept in the audit log)`); const reason = (r ?? '').trim();
    if (reason.length < 5) { setMsg('Not changed: a reason of at least 5 characters is needed.'); return; }
    setBusy(true); setMsg(null);
    try {
      const a = await api<Partial<MainSwitch> & { pending?: unknown }>(`/admin/main-switches/${s.key}`, { method: 'PUT', body: { on, reason } });
      setMsg(a.key ? `${s.label} is now ${a.on ? 'on' : 'off'}.` : `${s.label}: the change is waiting for a second person to approve it.`); q.reload();
    } catch (e) { setMsg(`${s.label} was not changed: ${e instanceof Error ? e.message : 'the server refused'}`); } finally { setBusy(false); }
  };
  return <Card title="Main switches">
    <p className="muted">Each one turns a whole part of VibeLoop on or off for everyone. Staff still see it here.</p>
    {q.data.map(s => <div key={s.key} className="frow">
      <div className="grow"><b>{s.label}</b> <Pill tone={s.on ? 'mint' : 'red'}>{s.on ? 'ON' : 'OFF'}</Pill><small>{switchNote(s)}</small></div>
      <Toggle danger disabled={busy || (s.needsAddress && !s.on)} label={s.label} on={s.on || s.heldOff} onClick={() => flip(s)} />
    </div>)}
    {msg ? <p className="muted" role="status">{msg}</p> : null}
  </Card>;
}
