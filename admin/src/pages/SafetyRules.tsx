/* R132 screen 59, "Blocked content: what is never allowed" (R127). Read-only: the rules are fixed in code, so there is no switch here.
   "Now" comes from the running server (GET /admin/safety/now, moderation; features.safetyRules, OFF by default). */
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { type Fail, failOf, Off } from '../TurnOn';
import { codeWord } from '../plainWords';

type Rule = { key: string; rule: string; plan: string; now: string[]; automatic: boolean };
type Safety = { rules: Rule[]; gaps: string[] };

export function SafetyRules() {
  const { Card, Pill } = KIT;
  const [d, setD] = useState<Safety | null>(null);
  const [fail, setFail] = useState<Fail | null>(null); const load = useCallback(() => { setFail(null); api<Safety>('/admin/safety/now').then(setD).catch(e => setFail(failOf(e))); }, []);
  useEffect(() => { load(); }, [load]);
  if (fail) return <Card title="Blocked content"><Off r={{ ...fail, reload: load }} /></Card>;
  if (!d) return <Card title="Blocked content"><p className="muted" role="status">Loading…</p></Card>;
  return <Card title="Blocked content: what is never allowed">
    <p>These are never allowed in posts or messages, in Glow, Hush, Flicks, Blinks or Drift, and no setting here allows them. Ads have their own rules: see the gaps below.</p>
    <table className="tbl"><thead><tr><th>Never allowed</th><th>What happens now</th><th>Planned action on a match</th></tr></thead><tbody>
      {d.rules.map(r => <tr key={r.key}><td><b>{r.rule}</b><br /><Pill tone={r.automatic ? 'mint' : 'coral'}>{r.automatic ? 'uploads scanned' : 'no automatic scan'}</Pill></td>
        <td>{r.now.map(n => <div key={n} className="small">{n}</div>)}</td><td className="small">{codeWord(r.plan)}</td></tr>)}
    </tbody></table>
    <h4>Gaps to close</h4>
    <ul>{d.gaps.map(g => <li key={g} className="small">{g}</li>)}</ul>
  </Card>;
}
