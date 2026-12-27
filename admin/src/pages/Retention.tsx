/* ADMIN-9 Data retention + staff DSAR export (privacy perm; every action audited server-side).
   GET/PUT /admin/retention/policy, POST /admin/retention/run, GET /admin/privacy/users/{uid}/export */
import { PersonBox } from './PersonBox';
import { sure } from '../Ask';
import { useState } from 'react';
import { KIT } from '../App';
import { PrivacyDue } from './CareCards';
import { api, useApi } from '../api';
import { codeWord } from '../plainWords';
/** Counts by kind as words: "messages 12, drafts 3". */
const plain = (v: unknown): string => v && typeof v === 'object' && !Array.isArray(v) ? (Object.entries(v as Record<string, unknown>).map(([k, n]) => `${k} ${typeof n === 'object' ? JSON.stringify(n) : String(n)}`).join(', ') || 'nothing') : String(v ?? 'nothing');

type Policy = { readNoticesDays: number; searchHistoryDays: number; safetyAlertsDays?: number; securityLogsDays?: number; leadFormsDays?: number; tempGroupsDays?: number; cvAfterJobCloseDays?: number; meetingRecordsDays?: number;
  modules?: Record<string, { label: string; module: string; live: boolean }> };
type DayKey = 'readNoticesDays' | 'searchHistoryDays' | 'safetyAlertsDays' | 'securityLogsDays' | 'leadFormsDays' | 'tempGroupsDays' | 'cvAfterJobCloseDays' | 'meetingRecordsDays';
const LABEL: Partial<Record<DayKey, string>> = { readNoticesDays: 'Read notifications', searchHistoryDays: 'Search history', securityLogsDays: 'Sign-in and security records (at least 365 days; ask a lawyer first)', safetyAlertsDays: 'Closed safety alerts (ask a lawyer how long first)' };

export function Retention() {
  const { Card } = KIT;
  const pol = useApi<Policy>('/admin/retention/policy');
  const [edit, setEdit] = useState<Partial<Record<DayKey, number>>>({}); const [msg, setMsg] = useState<string | null>(null); const [uid, setUid] = useState(''); const [why, setWhy] = useState('');
  const run = async (dry: boolean) => {
    if (!dry && !await sure('Delete everything past its retention window now?')) return;
    try { const r = await api<{ wouldDelete?: Record<string, number>; deleted?: Record<string, number> }>(`/admin/retention/run?dryRun=${dry}`, { method: 'POST' });
      setMsg(`${dry ? 'Would delete' : 'Deleted'}: ${plain(r.wouldDelete ?? r.deleted)}`); } catch (e) { setMsg((e as Error).message); }
  };
  const save = async () => { try { await api('/admin/retention/policy', { method: 'PUT', body: edit }); setEdit({}); pol.reload(); setMsg('Saved successfully.'); } catch (e) { setMsg((e as Error).message); } };
  const exportUser = async () => {
    try { const d = await api(`/admin/privacy/users/${encodeURIComponent(uid.trim())}/export?reason=${encodeURIComponent(why.trim())}`) as { chatsNote?: string; incomplete?: string[] };
      const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify(d, null, 2)], { type: 'application/json' })); a.download = `export-${uid.trim()}.json`; a.click();
      setMsg(['Export downloaded (kept in the history).', d.chatsNote, d.incomplete?.length ? `Incomplete: ${d.incomplete.join(', ')}.` : ''].filter(Boolean).join(' ')); } catch (e) { setMsg((e as Error).message); }
  };
  return (
    <div className="grid">
      <Card title="Retention windows">
        <p className="muted small">Days to keep each kind of data (0 = keep forever, otherwise at least 30). Posts, chats and money records are never purged here.</p>
        {msg ? <p className="small">{msg}</p> : null}
        {!pol.data ? <p className="muted">{pol.error ?? 'Loading…'}</p> : (
          <table><tbody>{([...Object.keys(LABEL), ...Object.keys(pol.data.modules ?? {})] as DayKey[]).map(k => { const mod = pol.data!.modules?.[k];
            return <tr key={k}><td>{mod?.label ?? LABEL[k]}{mod ? <div className="muted small">{codeWord(mod.module)} · {mod.live ? 'applies now' : 'takes effect when this module ships'}</div> : null}</td>
              <td><input type="number" min={0} max={3650} value={edit[k] ?? (pol.data![k] ?? 0)} onChange={e => setEdit({ ...edit, [k]: Number(e.target.value) })} aria-label={mod?.label ?? LABEL[k]} /></td></tr>; })}</tbody></table>)}
        <div className="row mt"><button className="btn sm prism" disabled={!Object.keys(edit).length} onClick={save}>Save</button>
          <button className="btn sm ghost" onClick={() => run(true)}>Dry run</button><button className="btn sm ghost" onClick={() => run(false)}>Purge now</button></div>
      </Card>
      <Card title="Export a user's data (DSAR)">
        <div className="row"><PersonBox placeholder="Name, @name or ID" value={uid} onChange={e => setUid(e.target.value)} /><input aria-label="Reason (needed for chats)" placeholder="Reason (needed for chats)" maxLength={300} value={why} onChange={e => setWhy(e.target.value)} /><button className="btn sm prism" disabled={!uid.trim()} onClick={exportUser}>Download the file</button></div>
      </Card>
      <PrivacyDue />
    </div>
  );
}
