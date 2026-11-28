/* Owner 29 Nov: installation details. Measured from server data only (GET /admin/installs). Crashes / error logs are on
   Vitals (/admin/observability) — linked, not duplicated. */
import { KIT } from '../App';
import { useApi } from '../api';

type I = { activeDevices: { day: number; week: number; month: number }; pushDevices: { android: number; ios: number; web: number };
  newDevicesByDay: { day: string; count: number }[]; accounts: { total: number; new7d: number }; note: string };

export function Installs() {
  const { Card, Kpi } = KIT; const r = useApi<I>('/admin/installs');
  if (!r.data) return <Card title="Installs & devices"><p className="muted">{r.error ?? 'Loading…'}</p></Card>;
  const d = r.data; const max = Math.max(1, ...d.newDevicesByDay.map(x => x.count));
  return (
    <div className="grid">
      <div className="kpis">
        <Kpi label="Active devices · today" value={String(d.activeDevices.day)} sub={`week ${d.activeDevices.week} · month ${d.activeDevices.month}`} />
        <Kpi label="Android (push)" value={String(d.pushDevices.android)} sub="registered for notifications" />
        <Kpi label="iPhone (push)" value={String(d.pushDevices.ios)} sub={`web ${d.pushDevices.web}`} />
        <Kpi label="Accounts" value={String(d.accounts.total)} sub={`+${d.accounts.new7d} in 7 days`} />
      </div>
      <Card title="New devices per day (India time, 14 days)">
        <div className="vbars">{d.newDevicesByDay.map(x => <div key={x.day}><span className="num">{x.count}</span><i style={{ height: (x.count / max) * 140 }} /><small>{x.day.slice(5)}</small></div>)}</div>
        <p className="note">{d.note} Crashes and server errors: see <a href="#/health">Vitals</a>.</p>
      </Card>
    </div>
  );
}
