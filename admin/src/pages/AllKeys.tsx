/* All Keys (owner 27 Nov 2026; home of master spec §10): every key the platform depends on, in sections, with where it is
   controlled — Admin (Plugs, encrypted), server environment, or build systems. Values are never shown.
   "Import key files": the owner picks files from their keys folder; they are read IN THIS BROWSER only, previewed masked,
   and saved through PUT /admin/integrations (encrypted, kept in the history). Nothing is uploaded except the fields you confirm.
   GET /admin/keys · PUT /admin/integrations · PUT /admin/keys/{id}/care (last day, who looks after it) */
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { Off } from '../TurnOn';
import { OutsideHealth } from './OutsideHealth';

type Item = { id: string; section: string; title: string; controlledIn: 'admin' | 'server' | 'build'; editable: boolean; configured: boolean | null;
  enabled?: boolean | null; mode?: string | null; updatedAt?: number | null; usedFor?: string; secrets?: Record<string, string | null>; gaps: string[]; lastDay?: string | null; person?: { handle: string; name: string } | null; required?: boolean; optional?: boolean; without?: string };
type Inv = { env: string; sections: string[]; items: Item[]; summary: { total: number; configured: number; missing: number; gaps: number } };
type Patch = Record<string, Record<string, string | boolean>>;

const SECTION: Record<string, string> = { payments: 'Payments', payouts: 'Creator payouts', messaging: 'SMS & email codes', push: 'Push', maps: 'Maps', travel: 'Travel partners', calls: 'Calls',
  safety: 'Safety', ai: 'AI', ads: 'Outside ad services', storage: 'Storage', server: 'Server secrets', build: 'App build & stores', other: 'Other' };
const WHERE: Record<string, string> = { admin: 'Admin → Plugs', server: 'Server environment', build: 'Build system' };
const when = (t?: number | null) => (t ? new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata',  day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '—');
const mask = (v: string) => (v.length <= 4 ? '••••' : '••••' + v.slice(-4));

/** key = value / key: value lines; # comments ignored. */
function kv(text: string): Record<string, string> {
  const out: Record<string, string> = {};
  for (const line of text.split(/\r?\n/)) {
    const m = line.match(/^\s*([A-Za-z_][\w]*)\s*[=:]\s*(.*?)\s*$/);
    if (m && !line.trim().startsWith('#')) out[m[1]] = m[2].replace(/^["']|["']$/g, '');
  }
  return out;
}
const pick = (o: Record<string, string>, keys: string[]) => Object.fromEntries(keys.filter(k => o[k]).map(k => [k, o[k]]));

/** Map one file from the keys folder to plug fields. Server env files and signing keys are refused on purpose. */
function parse(name: string, text: string): { plug?: string; fields?: Record<string, string | boolean>; skip?: string } {
  const n = name.toLowerCase();
  if (n.endsWith('.env') || n.endsWith('.p8') || n.endsWith('.jks') || n.endsWith('.keystore')) return { skip: 'server/build key — stays in the server environment or build system, never in Admin' };
  if (n.includes('prod-admin')) return { skip: 'login details — not a provider key' };
  if (n.startsWith('msg91')) {
    const f = pick(kv(text), ['authKey', 'smsTemplateId', 'dltTemplateId', 'emailTemplateId', 'emailSender', 'emailFromName']);
    return Object.keys(f).length ? { plug: 'msg91', fields: f } : { skip: 'no recognised fields' };
  }
  if (n.startsWith('razorpay') || n.startsWith('rzp')) {
    let f: Record<string, string> = n.endsWith('.csv')
      ? (() => { const [h, r] = text.trim().split(/\r?\n/); const hs = h.split(',').map(s => s.trim()), vs = (r ?? '').split(',').map(s => s.trim());
          const o = Object.fromEntries(hs.map((k, i) => [k, vs[i] ?? ''])); return pick({ keyId: o.key_id, keySecret: o.key_secret }, ['keyId', 'keySecret']); })()
      : pick(kv(text), ['keyId', 'keySecret', 'webhookSecret']);
    const live = n.includes('live');
    if (live && !(f.keyId && f.keySecret)) return { skip: 'live file has no key ID / secret yet — not imported (test keys stay)' };
    if (!Object.keys(f).length) return { skip: 'no recognised fields' };
    return { plug: 'razorpay', fields: { ...f, mode: live ? 'live' : 'test' } };
  }
  if (n.includes('expo')) { const t = text.trim(); return t && !/\s/.test(t) ? { plug: 'expo', fields: { accessToken: t } } : { skip: 'expected one token' }; }
  return { skip: 'unknown file — add it in Plugs by hand' };
}

/** The last day of a key and who looks after it. Only a note: the key itself stays as it is. */
function Care({ i, done }: { i: Item; done: () => void }) {
  const [open, setOpen] = useState(false); const [day, setDay] = useState(i.lastDay ?? ''); const [who, setWho] = useState(i.person?.handle ?? ''); const [why, setWhy] = useState(''); const [say, setSay] = useState(''); const [busy, setBusy] = useState(false);
  const save = async () => { setBusy(true); setSay(''); try { await api(`/admin/keys/${encodeURIComponent(i.id)}/care`, { method: 'PUT', body: { lastDay: day || null, person: who.trim() || null, reason: why.trim() } }); setOpen(false); setWhy(''); done(); } catch (e) { setSay((e as Error).message); } finally { setBusy(false); } };
  if (!open) return <><div>{i.lastDay ? new Date(`${i.lastDay}T06:00:00Z`).toLocaleDateString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', year: 'numeric' }) : 'No last day'}</div>
    <div className="muted">{i.person ? `${i.person.name} ${i.person.handle}` : 'Nobody yet'}</div><button className="btn ghost sm" aria-label={`Change the last day and person of ${i.title}`} onClick={() => { setDay(i.lastDay ?? ''); setWho(i.person?.handle ?? ''); setSay(''); setOpen(true); }}>Change</button></>;
  return <div style={{ display: 'grid', gap: 6, minWidth: 170 }}><label>Last day <input type="date" value={day} onChange={e => setDay(e.target.value)} /></label>
    <label>Looked after by <input value={who} placeholder="staff handle" maxLength={60} onChange={e => setWho(e.target.value)} /></label><label>Reason <input value={why} maxLength={200} onChange={e => setWhy(e.target.value)} /></label>
    <div className="row"><button className="btn sm" disabled={busy || why.trim().length < 3} onClick={save}>Save</button><button className="btn ghost sm" onClick={() => setOpen(false)}>Cancel</button></div>{say ? <div role="alert">{say}</div> : null}</div>;
}

export function AllKeys() {
  const { Card, Pill } = KIT;
  const inv = useApi<Inv>('/admin/keys');
  const [rows, setRows] = useState<{ file: string; plug?: string; fields?: Record<string, string | boolean>; skip?: string }[]>([]);
  const [busy, setBusy] = useState(false); const [msg, setMsg] = useState<string | null>(null);

  const read = async (files: FileList | null) => {
    setMsg(null); if (!files) return;
    const out = [];
    for (const f of Array.from(files)) {
      if (f.size > 64 * 1024) { out.push({ file: f.name, skip: 'too large for a key file' }); continue; }
      out.push({ file: f.name, ...parse(f.name, await f.text()) });
    }
    setRows(out);
  };
  const save = async () => {
    const patch: Patch = {};
    for (const r of rows) if (r.plug && r.fields) patch[r.plug] = { ...(patch[r.plug] ?? {}), ...r.fields };
    if (!Object.keys(patch).length) return;
    setBusy(true);
    try { await api('/admin/integrations', { method: 'PUT', body: patch }); setMsg(`Saved ${Object.keys(patch).join(', ')} — encrypted; values are not shown again.`); setRows([]); inv.reload(); }
    catch (e) { setMsg((e as Error).message); } finally { setBusy(false); }
  };

  const d = inv.data;
  return (
    <div className="grid">
      <Card title="All Keys" extra={d ? <div className="row"><Pill tone="green">{d.summary.configured} set</Pill>{(n => <Pill tone={n ? 'red' : 'green'}>{n} missing</Pill>)(d.items.filter(i => i.configured === false && !i.optional).length)}{d.summary.gaps ? <Pill tone="amber">{d.summary.gaps} to fix</Pill> : null}<Pill tone="gray">{d.env}</Pill></div> : null}>
        <p className="muted small">A key lets LoopVib use an outside service. You change them in <a className="link" href="#/plugs">Plugs</a> . This page only shows whether each one is there, never the key itself. Some are optional: the row says what does not work without it.</p>
        {inv.error ? <Off r={inv} /> : !d ? <p className="muted">Loading…</p> : d.sections.map(s => {
          const items = d.items.filter(i => i.section === s); if (!items.length) return null;
          return <div key={s} className="mt"><h4>{SECTION[s] ?? s}</h4>
            <table><thead><tr><th>Key</th><th>Status</th><th>Controlled in</th><th>Mode</th><th>Changed</th><th>Last day, who looks after it</th><th>Notes</th></tr></thead>
              <tbody>{items.map(i => <tr key={i.id}>
                <td><b title={i.id}>{i.title}</b><div className="small muted">{i.secrets ? Object.entries(i.secrets).filter(([, v]) => v).map(([k, v]) => `${k} ${v}`).join(' · ') : ''}</div></td>
                <td>{i.configured === null ? <Pill tone="gray">tracked</Pill> : i.configured ? <Pill tone="green">set</Pill> : i.optional ? <Pill tone="gray">optional, empty</Pill> : <Pill tone={i.required ? 'red' : 'amber'}>missing</Pill>}{i.enabled === false ? <> <Pill tone="gray">off</Pill></> : null}</td>
                <td className="small">{i.editable ? <a className="link" href="#/plugs">{WHERE[i.controlledIn]}</a> : WHERE[i.controlledIn]}</td>
                <td className="small">{i.mode ?? '—'}</td>
                <td className="small">{when(i.updatedAt)}</td>
                <td className="small"><Care i={i} done={inv.reload} /></td>
                <td className="small">{i.usedFor}{i.without && !i.configured ? <div className="muted">Without it: {i.without}</div> : null}{i.gaps.map(g => <div key={g} style={{ color: 'var(--red, #c0392b)' }}>{g}</div>)}</td>
              </tr>)}</tbody></table></div>;
        })}
      </Card>
      <OutsideHealth titles={Object.fromEntries((d?.items ?? []).map(i => [i.id, i.title]))} />
      <Card title="Import key files">
        <p className="muted small">Pick files from your keys folder (e.g. msg91.txt, razorpay-test.txt, expo-access-token.txt). They are read in this browser only; you see a masked preview and nothing is saved until you press Save. Server <code>.env</code> files and signing keys (<code>.p8</code>, keystores) are refused on purpose. Empty fields never overwrite saved ones.</p>
        <input type="file" multiple accept=".txt,.csv,.env,.p8" onChange={e => read(e.target.files)} />
        {rows.length ? <table className="mt"><thead><tr><th>File</th><th>Goes to</th><th>Fields (masked)</th></tr></thead>
          <tbody>{rows.map(r => <tr key={r.file}><td><code>{r.file}</code></td><td>{r.plug ? <Pill tone="green">{r.plug}</Pill> : <Pill tone="gray">skipped</Pill>}</td>
            <td className="small">{r.fields ? Object.entries(r.fields).map(([k, v]) => `${k}: ${typeof v === 'string' && !['mode'].includes(k) ? mask(v) : String(v)}`).join(' · ') : r.skip}</td></tr>)}</tbody></table> : null}
        <div className="row mt"><button className="btn prism" disabled={busy || !rows.some(r => r.plug)} onClick={save}>Save to Plugs</button>{rows.length ? <button className="btn ghost" onClick={() => setRows([])}>Clear</button> : null}</div>
        {msg ? <p className="small">{msg}</p> : null}
      </Card>
    </div>
  );
}
