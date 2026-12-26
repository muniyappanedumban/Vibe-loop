// Native review of the machine-drafted app strings (features.langReview, OFF). The reviewer named for the language reads each draft next to
// the English, corrects it if needed and approves it. An approved string is served to everyone; an unapproved draft only while langDrafts is on.
import { PersonBox } from './PersonBox';
import { useCallback, useEffect, useState } from 'react';
import { KIT } from '../App';
import { SwitchHere } from '../TurnOn';
import { api } from '../api';

type Item = { key: string; english: string | null; draft: string };
type Queue = { lang: string; reviewer: { id: string; handle: string } | null; youMayApprove: boolean; total: number; left: number; items: Item[]; note: string };

export default function LangReviewCard({ lang }: { lang: string }) {
  const { Card } = KIT;
  const [q, setQ] = useState<Queue | null>(null); const [edit, setEdit] = useState<Record<string, string>>({}); const [who, setWho] = useState(''); const [msg, setMsg] = useState('');
  const load = useCallback(async () => { if (lang === 'en') { setQ(null); return; } try { setQ(await api<Queue>(`/admin/i18n/${lang}/review?limit=25`)); } catch { setQ(null); } }, [lang]);
  useEffect(() => { setEdit({}); setMsg(''); load(); }, [load]);
  if (!q || lang === 'en') return null;
  const approve = async (it: Item) => { try { await api(`/admin/i18n/${lang}/review`, { method: 'POST', body: { key: it.key, text: (edit[it.key] ?? it.draft).trim() } }); setMsg(`Approved ${it.key}`); await load(); } catch (e) { setMsg((e as Error).message); } };
  const assign = async (userId: string | null) => { try { await api(`/admin/i18n/${lang}/reviewer`, { method: 'PUT', body: { userId } }); setWho(''); setMsg('Saved successfully.'); await load(); } catch (e) { setMsg((e as Error).message); } };
  return <Card title={`Native review · ${lang}`}> <SwitchHere k={'langReview'} />
    <p className="small">{q.total - q.left} of {q.total} machine drafts approved. Reviewer: {q.reviewer ? <b>{q.reviewer.handle}</b> : 'nobody yet'}.{' '}
      <PersonBox placeholder="Staff name or ID" value={who} onChange={e => setWho(e.target.value)} style={{ width: 160 }} aria-label="Reviewer user id" />{' '}
      <button type="button" className="btn sm ghost" disabled={!who.trim()} onClick={() => assign(who.trim())}>Name the reviewer</button>{' '}
      {q.reviewer ? <button type="button" className="btn sm ghost" onClick={() => assign(null)}>Remove</button> : null}</p>
    {msg ? <p className="small">{msg}</p> : null}
    {q.items.length ? <table><thead><tr><th>English</th><th>Machine draft (edit if needed)</th><th /></tr></thead>
      <tbody>{q.items.map(it => <tr key={it.key}><td className="small">{it.english ?? <code>{it.key}</code>}</td>
        <td><input style={{ width: '100%' }} value={edit[it.key] ?? it.draft} onChange={e => setEdit({ ...edit, [it.key]: e.target.value })} aria-label={`Translation of ${it.key}`} /></td>
        <td><button type="button" className="btn sm prism" disabled={!q.youMayApprove || !(edit[it.key] ?? it.draft).trim()} onClick={() => approve(it)}>Approve</button></td></tr>)}</tbody></table> : <p className="muted">Every draft of this language is approved.</p>}
    {!q.youMayApprove ? <p className="muted small">Only the reviewer named for this language can approve.</p> : null}
    <p className="muted small">{q.note}</p>
  </Card>;
}
