/* ADMIN-1 Translations: coverage per language, edit missing strings, CSV export/import (config perm; audited).
   Writes the existing lang:{code} config layers, so the app picks changes up from /app-config on its next refresh. */
import { ask, sure } from '../Ask';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import LangReviewCard from './LangReviewCard';

type Overview = { keys: number; languages: { lang: string; translated: number; total: number; missing: number; machine: number; coverage: number | null; source: string; reviewed: boolean }[] };
type Row = { key: string; english: string | null; text: string | null; missing: boolean; unknownKey?: boolean; status?: string | null; renamed?: boolean };

export function Translations() {
  const { Card, Pill } = KIT;
  const ov = useApi<Overview>('/admin/i18n');
  const [lang, setLang] = useState<string | null>(null); const [onlyMissing, setOnlyMissing] = useState(true);
  const rows = useApi<{ rows: Row[] }>(lang ? `/admin/i18n/${lang}` : null);
  const [edit, setEdit] = useState<Record<string, string>>({}); const [csv, setCsv] = useState(''); const [msg, setMsg] = useState<string | null>(null);
  const go = async (fn: () => Promise<string>) => { try { setMsg(await fn()); ov.reload(); rows.reload(); } catch (e) { setMsg((e as Error).message); } };
  return (
    <div className="grid">
      {msg ? <p className="small">{msg}</p> : null}
      <Card title="Languages" extra={ov.data ? <span className="small muted">{ov.data.keys} keys</span> : null}>
        {!ov.data ? <p className="muted">{ov.error ?? 'Loading…'}</p> : (
          <><p className="small"><button className={'btn sm ' + (lang === 'en' ? 'prism' : 'ghost')} onClick={() => { setLang('en'); setEdit({}); }}>English names (rename without a release)</button></p>
          <table><thead><tr><th>Language</th><th>Translated</th><th>Missing</th><th>Pack</th><th /></tr></thead>
            <tbody>{ov.data.languages.map(l => (
              <tr key={l.lang}><td><b>{l.lang}</b></td><td>{l.translated}/{l.total} <Pill tone={(l.coverage ?? 0) >= 0.9 ? 'green' : (l.coverage ?? 0) > 0 ? 'amber' : 'red'}>{Math.round((l.coverage ?? 0) * 100)}%</Pill></td>
                <td>{l.missing}</td><td className="small">{l.source}{l.machine ? ` · ${l.machine} machine` : ''} {l.reviewed ? <Pill tone="green">reviewed</Pill> : <Pill tone="amber">needs review</Pill>}
                  <button className="btn sm ghost" onClick={() => go(async () => { let reviewer = ''; if (!l.reviewed) { reviewer = (await ask(`Native reviewer for ${l.lang} (full name). Only mark reviewed after a native speaker checked every string.`) ?? '').trim(); if (reviewer.length < 2) return 'Not marked: a native reviewer name is required'; if (!await sure(`Confirm ${reviewer} is a native ${l.lang} speaker who reviewed this language?`)) return 'Cancelled'; } await api(`/admin/i18n/${l.lang}/meta`, { method: 'PUT', body: { reviewed: !l.reviewed, ...(l.reviewed ? {} : { source: 'native', reviewer, native: true }) } }); return `${l.lang}: ${l.reviewed ? 'marked needs review' : 'marked reviewed'}`; })}>{l.reviewed ? 'Unmark' : 'Mark reviewed'}</button></td><td><button className={'btn sm ' + (lang === l.lang ? 'prism' : 'ghost')} onClick={() => { setLang(l.lang); setEdit({}); }}>Edit</button></td></tr>))}</tbody></table></>)}
      </Card>
      {lang ? <LangReviewCard lang={lang} /> : null}
      {lang ? (
        <Card title={`Strings · ${lang}`} extra={<label className="small"><input type="checkbox" checked={onlyMissing} onChange={e => setOnlyMissing(e.target.checked)} /> Missing only</label>}>
          {!rows.data ? <p className="muted">{rows.error ?? 'Loading…'}</p> : (
            <table><thead><tr><th>Key</th><th>English</th><th>Translation</th></tr></thead>
              <tbody>{rows.data.rows.filter(r => !onlyMissing || r.missing).map(r => (
                <tr key={r.key}><td className="small"><code>{r.key}</code>{r.unknownKey ? <Pill tone="amber">not in catalogue</Pill> : null}{r.status === 'machine' ? <Pill tone="amber">machine</Pill> : null}{r.renamed ? <Pill tone="green">renamed</Pill> : null}</td><td className="small">{r.english ?? '—'}</td>
                  <td><input style={{ width: '100%' }} value={edit[r.key] ?? r.text ?? ''} onChange={e => setEdit({ ...edit, [r.key]: e.target.value })} /></td></tr>))}</tbody></table>)}
          <div className="row mt">
            <button className="btn sm prism" disabled={!Object.keys(edit).length} onClick={() => go(async () => {
              const strings = Object.fromEntries(Object.entries(edit).map(([k, v]) => [k, v.trim() ? v : null]));
              const r = await api<{ changed: number }>(`/admin/i18n/${lang}`, { method: 'PUT', body: { strings } }); setEdit({}); return `Saved ${r.changed} strings`; })}>Save</button>
            <button className="btn sm ghost" onClick={() => go(async () => {
              const r = await api<{ rows: Row[] }>(`/admin/i18n/${lang}`);
              const q = (s: string | null) => `"${(s ?? '').replace(/"/g, '""')}"`;
              const text = ['key,english,text', ...r.rows.map(x => [x.key, x.english, x.text].map(q).join(','))].join('\n');
              const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], { type: 'text/csv' })); a.download = `strings-${lang}.csv`; a.click(); return 'CSV downloaded'; })}>Download CSV</button>
          </div>
          <p className="muted small mt">Import: paste a CSV with key,text (or the downloaded key,english,text). Empty text leaves a string as is; one bad row and nothing is saved.</p>
          <textarea rows={5} style={{ width: '100%', fontFamily: 'monospace' }} value={csv} onChange={e => setCsv(e.target.value)} />
          <div className="row mt"><button className="btn sm ghost" disabled={csv.trim().length < 3} onClick={() => go(async () => { const r = await api<{ changed: number }>(`/admin/i18n/${lang}/import`, { method: 'POST', body: { csv } }); setCsv(''); return `Imported ${r.changed} strings`; })}>Import CSV</button></div>
        </Card>) : null}
    </div>
  );
}
