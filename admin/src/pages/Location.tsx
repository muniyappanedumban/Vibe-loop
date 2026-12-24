/* Maps & Location operations (v7 §6K / §12). Read-only overview; changes happen in the existing editors so there is
   one source of truth: switches in All switches (#/switches), limits in Limits and groups (#/limits), the Maps key in Plugs (#/plugs).
   Privacy: this page shows aggregate counts only. There is no map of users, no list of who shares with whom, and no
   coordinates. GET /admin/orbit/stats (privacy.read), /admin/config/preview + /admin/integrations (config.read). */
import { KIT } from '../App';
import { useApi } from '../api';
import { ActiveMap } from './ActiveMap';
import { MapTilesCard } from './MapTiles';

type Stats = { activeShares: number; activeSharers: number; preciseShares: number; started24h: number; positionsStored: number;
  ended24h: Record<'stopped' | 'hidden' | 'expired' | 'unfriended' | 'blocked', number>; retentionDays: number; staleAfterMin: number };
type Cfg = { features: Record<string, boolean>; limits: Record<string, number> };
type Plugs = { maps?: { provider?: string; mode?: string; configured: boolean; updatedAt?: number | null } };

export function LocationPage() {
  const { Card, Pill } = KIT;
  const st = useApi<Stats>('/admin/orbit/stats');
  const me = useApi<{ perms: string[] }>('/admin/me/permissions'); const may = !!me.data?.perms.includes('config.read');   // what the role may not read shows as a dash, never as on or missing
  const cfg = useApi<Cfg>(may ? '/admin/config/preview?country=IN' : null);
  const plugs = useApi<Plugs>(may ? '/admin/integrations' : null);
  const f = cfg.data?.features ?? {}; const L = cfg.data?.limits ?? {};
  const on = (k: string) => f[k] !== false;
  const maps = plugs.data?.maps;
  const ttl = ['orbitTtl1Min', 'orbitTtl2Min', 'orbitTtl3Min'].map(k => Number(L[k] ?? 0)).filter(x => x > 0 && x <= 1440);
  const n = (x: number | undefined) => (x == null ? '—' : x.toLocaleString('en-IN'));

  return <>
    <p className="note">Location features are opt-in and approximate by default. This page shows totals only: staff can never see where a member is, who they share with, or any location history.</p>
    <ActiveMap />
    {may ? <MapTilesCard /> : null}
    <div className="grid g2">
      <Card title="Places (search, map previews, Nearby)" extra={cfg.data ? <Pill tone={on('places') ? 'mint' : 'red'}>{on('places') ? 'on' : 'off'}</Pill> : null}>
        <table><tbody>
          <tr><td>Map provider</td><td>{!plugs.data ? '—' : maps?.configured ? <><Pill tone="mint">Google key set</Pill> <span className="muted small">{maps.mode ?? ''}</span></> : <><Pill tone="amber">no key</Pill> <span className="muted small">search uses places already on LoopVib; map images show as plain cards</span></>}</td></tr>
          <tr><td>Nearby radius</td><td>1 – {n(Math.min(25, Number(L.nearbyMaxKm ?? 25)))} km <span className="muted small">(limits.nearbyMaxKm, hard cap 25)</span></td></tr>
          <tr><td>Precision shown</td><td>Own position rounded to ~1.1 km before any use. Nearby shows whole-km distances, never coordinates.</td></tr>
        </tbody></table>
        <p className="note">Change the switch in <a className="link" href="#/switches">All switches → features.places</a>, the radius in <a className="link" href="#/limits">Limits and groups → limits.nearbyMaxKm</a>, and the key in <a className="link" href="#/plugs">Plugs → Maps</a>.</p>
      </Card>
      <Card title="Orbit Map (friend location sharing)" extra={cfg.data ? <Pill tone={on('orbit') ? 'mint' : 'red'}>{on('orbit') ? 'on' : 'off'}</Pill> : null}>
        <table><tbody>
          <tr><td>Who can see</td><td>Only Hush friends the member picks. Ends on timer, stop, hide, unfriend or block.</td></tr>
          <tr><td>Timer options</td><td>{ttl.length ? ttl.map(m => <Pill key={m} tone="violet">{m >= 60 ? `${m / 60} h` : `${m} min`}</Pill>) : '—'} <span className="muted small">(limits.orbitTtl1Min/2Min/3Min, max 24 h, 0 = off)</span></td></tr>
          <tr><td>Friends per share</td><td>up to {n(L.orbitMaxViewers ?? 20)} <span className="muted small">(limits.orbitMaxViewers)</span></td></tr>
          <tr><td>Kept</td><td>Last position only, deleted when sharing ends. Share metadata (no coordinates) kept {n(st.data?.retentionDays ?? 30)} days.</td></tr>
        </tbody></table>
        <p className="note">Off by default until privacy/safety sign-off. When off: no new shares or updates and no positions served; members can still stop sharing. Switch: <a className="link" href="#/switches">All switches → features.orbit</a>.</p>
      </Card>
    </div>
    <Card title="Orbit activity (totals only)">
      {st.error ? <p className="muted">{st.error}</p> : <div className="kpis">
        {([['Active shares', st.data?.activeShares], ['People sharing now', st.data?.activeSharers], ['Precise shares', st.data?.preciseShares], ['Started (24 h)', st.data?.started24h],
           ['Stopped by owner (24 h)', st.data?.ended24h.stopped], ['Hidden by friend (24 h)', st.data?.ended24h.hidden], ['Expired (24 h)', st.data?.ended24h.expired],
           ['Ended by unfriend/block (24 h)', st.data ? st.data.ended24h.unfriended + st.data.ended24h.blocked : undefined]] as [string, number | undefined][]).map(([k, v]) =>
          <div key={k} className="kpi"><span className="kpi-l">{k}</span><strong>{n(v)}</strong></div>)}
      </div>}
      <p className="note">Positions stored right now: {n(st.data?.positionsStored)} (one per person sharing). Positions older than {n(st.data?.staleAfterMin ?? 15)} min are marked old to friends.</p>
    </Card>
  </>;
}
