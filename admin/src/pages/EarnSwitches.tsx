/* R105 (owner): creator memberships and gifts each have an admin switch, audited by the server (earn.settings), memberships OFF by default.
   Members-only posts (R105, vibeloop2 server): features.membersPosts master here (base layer, versioned + audited by PUT /admin/config/base); it also needs
   its Glow side on Switch desk, Earn on, and memberships on. OFF by default. */
import { useCallback, useEffect, useState } from 'react';
import { api, useSettingsChanged } from '../api';
import { KIT } from '../App';
import { paise } from '../tierLimits';

type Earn = { gifts: boolean; memberships: boolean; requireApproval: boolean; maxGiftSpendPerDay: number; maxTiersPerCreator: number; tierMin?: number; tierMax?: number };
type Flag = 'memberships' | 'gifts' | 'requireApproval';
const ROWS: [Flag, string, string][] = [
  ['memberships', 'Creator memberships', 'Fans join a creator’s paid tier. Needs Money on too.'],
  ['gifts', 'Gifts', 'Fans send paid gifts to creators. Needs Money on too.'],
  ['requireApproval', 'Creators need approval to earn', 'Staff approve each creator before they can earn.'],
];

type Layers = { layers: Record<string, { features?: Record<string, boolean> } & Record<string, unknown>> };

export function EarnSwitches() {
  const { Card, Toggle, Pill } = KIT;
  const [base, setBase] = useState<Layers['layers'][string] | null>(null);
  const loadBase = useCallback(async () => { try { setBase((await api<Layers>('/admin/config/layers')).layers.base ?? {}); } catch { /* shown by the card below */ } }, []);
  useEffect(() => { loadBase(); }, [loadBase]); useSettingsChanged(loadBase);
  const postsOn = base?.features?.membersPosts === true;      // unset = OFF (registry default)
  const flipPosts = async () => { if (!base) return; setBusy(true); setMsg(null);
    try { await api('/admin/config/base', { method: 'PUT', body: { ...base, features: { ...(base.features ?? {}), membersPosts: !postsOn } } }); await loadBase(); setMsg('Saved (versioned, kept in the history).'); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const [s, setS] = useState<Earn | null>(null); const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const load = useCallback(async () => { try { setS(await api<Earn>('/admin/earn/settings')); } catch (e) { setMsg((e as Error).message); } }, []);
  useEffect(() => { load(); }, [load]);
  const flip = async (k: Flag) => { if (!s) return; setBusy(true); setMsg(null);
    try { setS(await api<Earn>('/admin/earn/settings', { method: 'PUT', body: { [k]: !s[k] } })); setMsg('Saved (kept in the history).'); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  const [low, setLow] = useState(''); const [high, setHigh] = useState('');
  useEffect(() => { if (s?.tierMin != null && s.tierMax != null) { setLow(String(s.tierMin / 100)); setHigh(String(s.tierMax / 100)); } }, [s?.tierMin, s?.tierMax]);
  const lim = paise(low, high);
  const limits = async () => { if (!lim) return; setBusy(true); setMsg(null);
    try { await api('/admin/earn/settings', { method: 'PUT', body: lim }); setMsg('Sent for approval. Another finance person must approve it before it applies.'); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  return <Card title="Creator earning switches" extra={<Pill tone="gray">kept in the history</Pill>}>
    {!s ? <p className="muted">{msg ?? 'Loading…'}</p> : <>
      {ROWS.map(([k, label, help]) => <div key={k} className="frow" data-switch={`earn.${k}`}><div className="grow"><b>{label}</b><div className="small muted">{help}</div></div>
        <Toggle label={label} on={!!s[k]} disabled={busy} onClick={() => flip(k)} /></div>)}
      {base ? <div className="frow" data-switch="features.membersPosts"><div className="grow"><b>Members-only posts</b>
        <div className="small muted">Creators post for paying members only. Also needs: memberships above, Earn on, and the Glow side on <a href="#/switchdesk">Switch desk</a>.</div></div>
        <Toggle label="Members-only posts" on={postsOn} disabled={busy} onClick={flipPosts} /></div> : null}
      {s.tierMin != null ? <div className="frow"><div className="grow"><b>Membership price limits</b>
        <div className="small muted">What creators may charge a month, from ₹10 to ₹1,00,000. Existing prices stay until the creator changes them or puts the tier on sale again.</div></div>
        <div className="row"><input aria-label="Lowest price in rupees" inputMode="decimal" style={{ width: 90 }} value={low} onChange={e => setLow(e.target.value)} />
          <input aria-label="Highest price in rupees" inputMode="decimal" style={{ width: 110 }} value={high} onChange={e => setHigh(e.target.value)} />
          <button className="btn sm" disabled={busy || !lim || (lim.tierMin === s.tierMin && lim.tierMax === s.tierMax)} onClick={limits}>Send for approval</button></div></div> : null}
      {msg ? <p className="small" role="status">{msg}</p> : null}
    </>}
  </Card>;
}
