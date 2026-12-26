/* R78 (owner: "admin control"): games competition rewards. Everything here is OFF until staff turn it on.
   - Switches: each key has a master (features.<key>) and a Hush / Glow side (defaults.<mode>.r78.<key>); they are set on All switches /
     Switch desk (versioned, kept in the history) — this page shows where each one stands.
   - Rewards catalogue: badges, skins, coupons, gifts, and wallet cash (₹10–₹100) that stays refused until the OWNER records the legal check.
   - Winners are verified by staff with evidence; a reward goes once per winner and reward; nobody can reward themselves.
   - Winner details (address, contact) are private and encrypted; reading them needs a reason and is kept in the history (Members → winner details). */
import { useCallback, useEffect, useState } from 'react';
import { ApiError, api } from '../api';
import { KIT } from '../App';
import { words } from '../blueprintEdit';
import { codeWord } from '../plainWords';

type Key = { key: string; master: boolean; hush: boolean; glow: boolean };
type Overview = { keys: Key[]; cashLegal: { cashConfirmed: boolean; reference?: string; by?: string; at?: number }; cashLimits: { min: number; max: number } };
type Reward = { id: string; type: 'badge' | 'skin' | 'coupon' | 'gift' | 'cash'; name: string; detail?: string; amount?: number | null; stock?: number | null; active: boolean };
type Winner = { id: string; uid: string; competition: string; game: string; rank: number; evidence: string; verifiedBy: string; at: number };
const rs = (p: number) => `₹${(p / 100).toLocaleString('en-IN')}`;
const day = (t: number) => new Date(t).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short' });

export function GameRewards() {
  const { Card, Pill } = KIT;
  const [ov, setOv] = useState<Overview | null>(null); const [items, setItems] = useState<Reward[] | null>(null); const [wins, setWins] = useState<Winner[] | null>(null);
  const [msg, setMsg] = useState<string | null>(null); const [busy, setBusy] = useState(false);
  const [nr, setNr] = useState({ id: '', type: 'badge' as Reward['type'], name: '', rupees: '', stock: '' });
  const [nw, setNw] = useState({ uid: '', competition: '', game: '', rank: '1', evidence: '' });
  const [legal, setLegal] = useState({ reference: '', note: '' }); const [off, setOff] = useState(false);
  const load = useCallback(async () => {
    try { if (!(await api<{ money: boolean }>('/admin/money/settings')).money) { setOff(true); return; } } catch { /* settings unreadable for this role: try the page as before */ }      // the switch first: no money call while money is off
    setOff(false);
    const may = <T,>(p: Promise<T>) => p.catch(e => { if (e instanceof ApiError && e.status === 403) return null; throw e; });      // a part this role may not read isn't shown
    try {
      setOv(await may(api<Overview>('/admin/r78/overview')));
      setWins((await may(api<{ items: Winner[] }>('/admin/r78/winners')))?.items ?? null);
      setItems((await api<{ items: Reward[] }>('/admin/r78/rewards')).items);
    } catch (e) { setMsg((e as Error).message); }
  }, []);
  useEffect(() => { load(); }, [load]);
  const run = async (f: () => Promise<unknown>, ok: string) => { setBusy(true); setMsg(null); try { await f(); setMsg(ok); await load(); } catch (e) { setMsg((e as Error).message); } finally { setBusy(false); } };
  if (off) return <Card title="Game rewards"><p className="muted">Money is off. Turn it on in <a className="link" href="#/money">Money switches</a> to see cash rewards and winners.</p></Card>;      // before the loading line: with money off nothing loads, so it waited for ever
  if (!items) return <Card title="Game rewards"><p className="muted">{msg ?? 'Loading…'}</p></Card>;

  const addReward = () => {
    const body: Reward = { id: nr.id.trim(), type: nr.type, name: nr.name.trim(), active: true,
      ...(nr.type === 'cash' ? { amount: Math.round(Number(nr.rupees) * 100) } : {}), ...(nr.stock ? { stock: Number(nr.stock) } : {}) };
    return run(() => api(`/admin/r78/rewards/${encodeURIComponent(body.id)}`, { method: 'PUT', body }), `${body.name} saved`);
  };
  return (
    <div className="grid">
      {msg ? <p className="small" role="status">{msg}</p> : null}
      {ov ? <Card title="Game rewards · switches" extra={<Pill tone="amber">all OFF until turned on</Pill>}>
        <p className="muted small">Each needs its master AND the Hush / Glow side on. Change them on Switch desk (every change versioned, kept in the history, put back).</p>
        <table className="tbl"><thead><tr><th>Switch</th><th>Master</th><th>Hush</th><th>Glow</th></tr></thead>
          <tbody>{ov.keys.map(k => <tr key={k.key}><td><a href="#/switchdesk">{words(k.key)}</a></td>
            {[k.master, k.hush, k.glow].map((v, i) => <td key={i}><Pill tone={v ? 'mint' : 'gray'}>{v ? 'ON' : 'OFF'}</Pill></td>)}</tr>)}</tbody></table>
      </Card> : null}

      {ov ? <Card title="Wallet cash rewards (₹10–₹100)" extra={<Pill tone={ov.cashLegal.cashConfirmed ? 'mint' : 'coral'}>{ov.cashLegal.cashConfirmed ? 'legal check recorded' : 'locked'}</Pill>}>
        <p className="muted small">Cash rewards stay refused until the owner records a lawyer's confirmation under India's online gaming law, even if the switch is on.
          A cash reward is only recorded as "pending payout"; no money moves from this page.</p>
        {ov.cashLegal.cashConfirmed ? <p className="small">Recorded by {ov.cashLegal.by}: {ov.cashLegal.reference}</p> : null}
        <div className="row">
          <input aria-label="Legal reference" placeholder="Lawyer, date, opinion reference" value={legal.reference} maxLength={200} onChange={e => setLegal({ ...legal, reference: e.target.value })} />
          <button className="btn sm" disabled={busy || legal.reference.trim().length < 5} onClick={() => run(() => api('/admin/r78/legal', { method: 'PUT', body: { cashConfirmed: true, reference: legal.reference.trim(), note: legal.note } }), 'Legal check recorded (owner only)')}>Record legal check (owner)</button>
          {ov.cashLegal.cashConfirmed ? <button className="btn sm ghost" disabled={busy} onClick={() => run(() => api('/admin/r78/legal', { method: 'PUT', body: { cashConfirmed: false, reference: 'withdrawn by owner', note: '' } }), 'Cash rewards locked again')}>Lock cash again</button> : null}
        </div>
      </Card> : null}

      <Card title={`Rewards catalogue · ${items.length}`}>
        <table className="tbl"><thead><tr><th>Id</th><th>Type</th><th>Name</th><th>Amount</th><th>Stock</th><th>Active</th></tr></thead>
          <tbody>{items.map(r => <tr key={r.id}><td><code>{r.id}</code></td><td>{codeWord(r.type)}</td><td>{r.name}</td><td>{r.amount ? rs(r.amount) : '—'}</td><td>{r.stock ?? '—'}</td>
            <td><button className="btn sm ghost" disabled={busy} onClick={() => run(() => api(`/admin/r78/rewards/${encodeURIComponent(r.id)}`, { method: 'PUT', body: { ...r, active: !r.active } }), `${r.name}: ${r.active ? 'off' : 'on'}`)}>{r.active ? 'On' : 'Off'}</button></td></tr>)}
            {!items.length ? <tr><td colSpan={6} className="muted small">No rewards yet.</td></tr> : null}</tbody></table>
        <div className="row">
          <input aria-label="Reward id" placeholder="id (a-z, 0-9, -)" value={nr.id} onChange={e => setNr({ ...nr, id: e.target.value.toLowerCase() })} />
          <select aria-label="Reward type" value={nr.type} onChange={e => setNr({ ...nr, type: e.target.value as Reward['type'] })}>{['badge', 'skin', 'coupon', 'gift', 'cash'].map(t => <option key={t} value={t}>{codeWord(t)}</option>)}</select>
          <input aria-label="Reward name" placeholder="Name" value={nr.name} maxLength={80} onChange={e => setNr({ ...nr, name: e.target.value })} />
          {nr.type === 'cash' ? <input aria-label="Rupees" type="number" min={10} max={100} placeholder="₹10–₹100" value={nr.rupees} onChange={e => setNr({ ...nr, rupees: e.target.value })} /> : null}
          {nr.type === 'coupon' || nr.type === 'gift' ? <input aria-label="Stock" type="number" min={0} placeholder="How many" value={nr.stock} onChange={e => setNr({ ...nr, stock: e.target.value })} /> : null}
          <button className="btn sm" disabled={busy || nr.id.length < 3 || nr.name.trim().length < 2 || (nr.type === 'cash' && !(Number(nr.rupees) >= 10 && Number(nr.rupees) <= 100))} onClick={addReward}>Save reward</button>
        </div>
      </Card>

      {wins ? <Card title={`Verified winners · ${wins.length}`}>
        <p className="muted small">Add a winner only after checking the signed result: for a LoopVib competition, put "competition &lt;id&gt;, badge comp_winner" as the evidence
          (the server gives that badge on the signed final). Then give a reward from the winner's row; each reward goes once.</p>
        <div className="row">
          <input aria-label="Member id" placeholder="Member id" value={nw.uid} onChange={e => setNw({ ...nw, uid: e.target.value })} />
          <input aria-label="Competition" placeholder="Competition" value={nw.competition} onChange={e => setNw({ ...nw, competition: e.target.value })} />
          <input aria-label="Game" placeholder="Game" value={nw.game} onChange={e => setNw({ ...nw, game: e.target.value })} />
          <input aria-label="Rank" type="number" min={1} value={nw.rank} onChange={e => setNw({ ...nw, rank: e.target.value })} />
          <input aria-label="Evidence" placeholder="Signed result / tournament id" value={nw.evidence} onChange={e => setNw({ ...nw, evidence: e.target.value })} />
          <button className="btn sm" disabled={busy || !nw.uid || nw.competition.length < 2 || nw.evidence.length < 5}
            onClick={() => run(() => api('/admin/r78/winners', { method: 'POST', body: { ...nw, rank: Number(nw.rank) } }), 'Winner verified')}>Add winner</button>
        </div>
        <table className="tbl"><thead><tr><th>When</th><th>Member</th><th>Competition</th><th>Rank</th><th>Verified by</th><th>Give</th></tr></thead>
          <tbody>{wins.map(w => <tr key={w.id}><td>{day(w.at)}</td><td><code>{w.uid}</code></td><td>{w.competition}{w.game ? ` · ${w.game}` : ''}</td><td>{w.rank}</td><td>{w.verifiedBy}</td>
            <td><select aria-label="Give reward" disabled={busy} defaultValue="" onChange={e => { const id = e.target.value; e.target.value = '';
              if (id) run(() => api('/admin/r78/grants', { method: 'POST', body: { winnerKey: `${w.uid}:${w.id}`, rewardId: id } }), 'Reward given'); }}>
              <option value="">Give…</option>{items.filter(r => r.active).map(r => <option key={r.id} value={r.id}>{r.name}</option>)}</select></td></tr>)}</tbody></table>
      </Card> : null}
    </div>
  );
}
