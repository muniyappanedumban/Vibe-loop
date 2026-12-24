/* Certificate pinning (owner decision 5, features.certPinning OFF). The phone pins only after asking GET /app/pinning at launch, so
   switching certPinning off in the Switchboard lets every phone back in on its next launch. Each host needs two keys: the live one and a
   backup (the next certificate's key), so a planned change never locks people out. GET/PUT /admin/pinning, needs security. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { SwitchHere } from '../TurnOn';
import { api, useApi } from '../api';

export function PinningPage() {
  const { Gate, Card } = KIT;
  const r = useApi<{ hosts: Record<string, string[]>; publicKey: string | null; waitsFor: string[]; on: boolean; rootedWarning: boolean }>('/admin/pinning');
  const [rows, setRows] = useState<{ host: string; pins: string }[]>([]); const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);
  useEffect(() => { if (r.data) setRows(Object.entries(r.data.hosts).map(([host, p]) => ({ host, pins: p.join('\n') }))); }, [r.data]);
  const save = async () => {
    setBusy(true); setMsg(null);
    try {
      const hosts = Object.fromEntries(rows.filter(x => x.host.trim()).map(x => [x.host.trim(), x.pins.split(/\s+/).filter(Boolean)]));
      await api('/admin/pinning', { method: 'PUT', body: { hosts } }); setMsg('Saved successfully.'); r.reload();
    } catch (e: any) { setMsg(e?.message ?? 'Not saved'); } finally { setBusy(false); }
  };
  return <Card title="Certificate pinning"><p className="muted small">Phones check that they really talk to our server. If people cannot connect after a certificate change, turn this off: they get back in the next time they open the app.</p> <SwitchHere k={'certPinning'} />
    <Gate rs={[r]}>{() => <>
      <p className="note">{r.data!.waitsFor.length ? `Waits for ${r.data!.waitsFor.join(' and ')}. Until then no phone checks, also with the switch on.` : r.data!.on ? 'Ready and on.' : 'Ready. The switch is off.'}</p>
      {r.data!.publicKey ? <p className="small">For the app build (EXPO_PUBLIC_PIN_SIGN_KEY, not a secret): <code className="mono">{r.data!.publicKey}</code>. An app built without it never checks.</p> : null}
      <p className="small muted">A phone that was unlocked by its owner (rooted) gets one warning. Nobody is locked out.</p> <SwitchHere k={'rootedWarning'} />
      {rows.map((x, i) => <div key={i} className="row" style={{ gap: 8, alignItems: 'flex-start', marginBottom: 8 }}>
        <input aria-label="Host" placeholder="api.example.in" value={x.host} onChange={e => setRows(v => v.map((y, j) => (j === i ? { ...y, host: e.target.value } : y)))} />
        <textarea aria-label="Keys, one per line" rows={3} cols={52} placeholder="base64 SHA-256 of the live key&#10;base64 SHA-256 of the backup key" value={x.pins} onChange={e => setRows(v => v.map((y, j) => (j === i ? { ...y, pins: e.target.value } : y)))} />
        <button className="btn sm ghost" onClick={() => setRows(v => v.filter((_, j) => j !== i))}>Remove</button>
      </div>)}
      <div className="row" style={{ gap: 8 }}>
        <button className="btn sm ghost" onClick={() => setRows(v => [...v, { host: '', pins: '' }])}>Add a host</button>
        <button className="btn ink" disabled={busy} onClick={save}>{busy ? 'Saving…' : 'Save'}</button>
      </div>
      {msg && <p className="note">{msg}</p>}
    </>}</Gate>
  </Card>;
}
