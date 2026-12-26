/* CAT10K: the 10,000-entry feature catalogue (100 modules x 10 sections x 10 patterns) — server-side on/off.
   Levels: entire catalogue -> module -> section -> single item; each per app (Global / Hush / Glow).
   GET /admin/catalog10k, GET /admin/catalog10k/section/{key}, PUT /admin/catalog10k/switch (audited, bumps config version).
   The app reads /app-config catalog.off; backend routes enforce with catalog10k.require_on. */
import { ask } from '../Ask';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { CATALOG_GROUPS, catalogGroupOf } from '../catalogGroups';

type Sw = { global?: boolean; hush?: boolean; glow?: boolean };
type Sec = { key: string; name: string; switch: Sw; page?: string | null; itemsOff: { hush: number; glow: number } };
type Mod = { key: string; name: string; switch: Sw; sections: Sec[]; itemsOff: { hush: number; glow: number } };
type Item = { id: string; title: string; pattern: string; switch: Sw; on: { hush: boolean; glow: boolean } };
const APPS = ['global', 'hush', 'glow'] as const;

export function Catalog10k() {
  const { Card, Pill } = KIT;
  const sum = useApi<{ total: number; catalogue: Sw; modules: Mod[]; tag?: string }>('/admin/catalog10k');
  const [q, setQ] = useState(''); const [open, setOpen] = useState<string | null>(null); const [grp, setGrp] = useState<string | null>(null);
  const [sec, setSec] = useState<{ key: string; items: Item[] } | null>(null); const [msg, setMsg] = useState<string | null>(null);
  const loadSec = async (key: string) => setSec({ key, items: (await api<{ items: Item[] }>(`/admin/catalog10k/section/${key}`)).items });
  const put = async (changes: { key: string; app: string; on: boolean | null }[], confirm?: string) => {
    try { await api('/admin/catalog10k/switch', { method: 'PUT', body: { changes, confirm, was: sum.data?.tag } }); setMsg('Saved successfully.'); sum.reload(); if (sec) loadSec(sec.key); }
    catch (e) { setMsg((e as Error).message); sum.reload(); if (sec) loadSec(sec.key); }      // UX 56: someone else changed it: the newest is loaded
  };
  const toggles = (key: string, s: Sw) => (
    <span className="row" style={{ gap: 4 }}>{APPS.map(app => {
      const on = s[app] !== false;
      return <button key={app} className={`btn sm ${on ? '' : 'danger'}`} title={`${app}: ${on ? 'on (click to turn off)' : 'off (click to turn on)'}`}
        onClick={() => put([{ key, app, on: on ? false : null }])}>{app[0].toUpperCase() + app.slice(1)} {on ? 'on' : 'off'}</button>;
    })}</span>);
  if (!sum.data) return <p className="muted">{sum.error ?? 'Loading…'}</p>;
  const mods = sum.data.modules.filter(m => !q || (m.name + ' ' + m.sections.map(s => s.name).join(' ')).toLowerCase().includes(q.toLowerCase()));
  const killed = sum.data.catalogue.global === false;
  return (
    <div className="grid">
      <Card title="Entire catalogue" extra={<Pill tone={killed ? 'red' : 'violet'}>{killed ? 'Everything off' : 'On'}</Pill>}>
        <p className="small muted">10,000 entries. A feature works only when the whole catalogue, its part and its section are all on. If one of them is off, it is off.</p>
        <div className="row mt">{toggles('*', sum.data.catalogue)}
          <button className="btn sm danger" onClick={async () => { if (await ask('Type EMERGENCY to switch every catalogue entry off for everyone') === 'EMERGENCY') put([{ key: '*', app: 'global', on: false }], 'EMERGENCY'); }}>Emergency disable</button>
          <button className="btn sm" onClick={async () => { if (await ask('Type RESET to turn every switch back on') === 'RESET') { await api('/admin/catalog10k/switch?confirm=RESET', { method: 'DELETE' }); sum.reload(); setSec(null); } }}>Reset all</button></div>
        {msg ? <p className="small mt">{msg}</p> : null}
      </Card>
      <Card title={`Modules (${mods.length})`} extra={<input aria-label="Search modules and sections" placeholder="Search modules and sections" value={q} onChange={e => setQ(e.target.value)} />}>
        <table><thead><tr><th>Group, module and section</th><th>Items off (Hush / Glow)</th><th>Switch</th></tr></thead><tbody>
          {CATALOG_GROUPS.map(([g]) => { const inG = mods.filter(m => catalogGroupOf(m.key) === g); if (!inG.length) return null; const openG = !!q || grp === g;
            const off = inG.reduce((a, m) => [a[0] + m.itemsOff.hush, a[1] + m.itemsOff.glow], [0, 0]);
            return [<tr key={g} className="catgroup"><td><button className="btn sm" aria-expanded={openG} onClick={() => setGrp(openG ? null : g)}>{openG ? 'Close' : 'Open'}</button> <b>{g}</b> <span className="muted small">{inG.length} modules</span></td><td>{off[0]} / {off[1]}</td><td /></tr>,
          ...(!openG ? [] : inG.map(m => [
            <tr key={m.key}><td style={{ paddingLeft: 20 }}><button className="btn sm" aria-expanded={open === m.key} onClick={() => setOpen(open === m.key ? null : m.key)}>{open === m.key ? 'Close' : 'Open'}</button> <b>{m.name}</b> <code className="small">{m.key}</code></td>
              <td>{m.itemsOff.hush} / {m.itemsOff.glow}</td><td>{toggles(m.key, m.switch)}</td></tr>,
            ...(open === m.key ? m.sections.map(s => (
              <tr key={s.key}><td style={{ paddingLeft: 52 }}><a href="#" onClick={e => { e.preventDefault(); loadSec(s.key); }}>{s.name}</a> <code className="small">{s.key}</code>{s.page && <> · <a href={'#/' + s.page}>Open page</a></>}</td>
                <td>{s.itemsOff.hush} / {s.itemsOff.glow}</td><td>{toggles(s.key, s.switch)}</td></tr>)) : [])]))]; })}
        </tbody></table>
      </Card>
      {sec ? <Card title={`Single entries in ${sec.key}`} extra={<button className="btn sm" onClick={() => setSec(null)}>Close</button>}>
        <table><thead><tr><th>#</th><th>Entry</th><th>Effective</th><th>Switch</th></tr></thead><tbody>
          {sec.items.map(i => <tr key={i.id}><td><code>{i.id}</code></td><td>{i.title}</td>
            <td><Pill tone={i.on.hush ? 'violet' : 'red'}>Hush {i.on.hush ? 'on' : 'off'}</Pill> <Pill tone={i.on.glow ? 'violet' : 'red'}>Glow {i.on.glow ? 'on' : 'off'}</Pill></td>
            <td>{toggles(i.id, i.switch)}</td></tr>)}
        </tbody></table></Card> : null}
    </div>
  );
}
