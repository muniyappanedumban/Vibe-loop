/* R105 (owner): creator memberships and gifts each have an admin switch, audited by the server (earn.settings), memberships OFF by default.
   Members-only posts are being built (features.membersPosts, vibeloop2 server / vibeloop4 app); their switch joins this card when that lands. */
import { useCallback, useEffect, useState } from 'react';
import { api } from '../api';
import { KIT } from '../App';

type Earn = { gifts: boolean; memberships: boolean; requireApproval: boolean; maxGiftSpendPerDay: number; maxTiersPerCreator: number };
const ROWS: [keyof Earn, string, string][] = [
  ['memberships', 'Creator memberships', 'Fans join a creator’s paid tier. Needs Money on too.'],
  ['gifts', 'Gifts', 'Fans send paid gifts to creators. Needs Money on too.'],
  ['requireApproval', 'Creators need approval to earn', 'Staff approve each creator before they can earn.'],
];

export function EarnSwitches() {
  const { Card, Toggle, Pill } = KIT;
  const [s, setS] = useState<Earn | null>(null); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(async () => { try { setS(await api<Earn>('/admin/earn/settings')); } catch (e) { setMsg((e as Error).message); } }, []);
  useEffect(() => { load(); }, [load]);
  const flip = async (k: keyof Earn) => { if (!s) return; setBusy(true); setMsg(null);
    try { setS(await api<Earn>('/admin/earn/settings', { method: 'PUT', body: { [k]: !s[k] } })); setMsg('Saved (audited).'); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="Creator earning switches" extra={<Pill tone="gray">audited</Pill>}>
    {!s ? <p className="muted">{msg ?? 'Loading…'}</p> : <>
      {ROWS.map(([k, label, help]) => <div key={k} className="frow" data-switch={`earn.${k}`}><div className="grow"><b>{label}</b><div className="small muted">{help}</div></div>
        <Toggle label={label} on={!!s[k]} disabled={busy} onClick={() => flip(k)} /></div>)}
      <p className="small muted">Members-only posts: coming next; their switch will appear here (off until turned on).</p>
      {msg ? <p className="small" role="status">{msg}</p> : null}
    </>}
  </Card>;
}
