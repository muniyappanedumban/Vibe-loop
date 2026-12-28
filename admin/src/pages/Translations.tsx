/* ADMIN-1 Translations: coverage per language, edit missing strings, CSV export/import (config perm; audited).
   Writes the existing lang:{code} config layers, so the app picks changes up from /app-config on its next refresh. */
import { ask, sure } from '../Ask';
import { useMemo, useState } from 'react';
import { KIT } from '../App';
import { SwitchHere } from '../TurnOn';
import { api, downloadCsv, useApi } from '../api';
import { csvParts } from '../csvParts';
import { MAX_FILE, guessColumns, parseCsv, preview, sizeText, toCsv } from '../csvImport';
import CareTextsCard from './CareTextsCard';
import LangReviewCard from './LangReviewCard';
import { TranslateService } from './CheckCards';

type Overview = { keys: number; packsOn: boolean; languages: { lang: string; waits?: boolean; on: boolean; texts: number; translatedPct: number; reviewedPct: number; translated: number; total: number; missing: number; machine: number; coverage: number | null; source: string; reviewed: boolean }[] };
const NAMES: Record<string, string> = { as: 'Assamese', bn: 'Bengali', brx: 'Bodo', doi: 'Dogri', gu: 'Gujarati', hi: 'Hindi', kn: 'Kannada', ks: 'Kashmiri', kok: 'Konkani', mai: 'Maithili', ml: 'Malayalam', mni: 'Manipuri', mr: 'Marathi', ne: 'Nepali', or: 'Odia', pa: 'Punjabi', sa: 'Sanskrit', sat: 'Santali', sd: 'Sindhi', ta: 'Tamil', te: 'Telugu', ur: 'Urdu' };
type Row = { draft?: string | null; key: string; english: string | null; text: string | null; missing: boolean; unknownKey?: boolean; status?: string | null; renamed?: boolean };

export function Translations() {
  const { Card, Pill } = KIT;
  const ov = useApi<Overview>('/admin/i18n');
  const [lang, setLang] = useState<string | null>(null); const [onlyMissing, setOnlyMissing] = useState(true); const [every, setEvery] = useState(false); const [by, setBy] = useState('');
  const rows = useApi<{ rows: Row[]; total?: number }>(lang ? `/admin/i18n/${lang}${every ? `?every=1&missing=${onlyMissing ? 1 : 0}` : ''}` : null);
  const [edit, setEdit] = useState<Record<string, string>>({}); const [csv, setCsv] = useState(''); const [msg, setMsg] = useState<string | null>(null);
  const [cols, setCols] = useState<{ key: number; text: number; hasHead: boolean } | null>(null);      // UX 51: which column is which
  const parsed = useMemo(() => (csv.trim().length >= 3 ? parseCsv(csv) : []), [csv]); const head = parsed[0] ?? [];
  const map = parsed.length ? cols ?? guessColumns(head) : null; const pv = map ? preview(parsed, map.key, map.text, map.hasHead) : null;
  const go = async (fn: () => Promise<string>) => { try { setMsg(await fn()); ov.reload(); rows.reload(); } catch (e) { setMsg((e as Error).message); } };
  return (
    <div className="grid">
      {msg ? <p className="small">{msg}</p> : null}
      <Card title="Languages" extra={ov.data ? <span className="small muted">{ov.data.keys} keys</span> : null}>
        {!ov.data ? <p className="muted">{ov.error ?? 'Loading…'}</p> : (
          <>{!ov.data.packsOn ? <><p className="note">People see English only until languages are turned on. Each language also has its own switch.</p> <SwitchHere k={'languagePacks'} /></> : null}
          <p className="small">English is always on. Any text a language doesn't have is shown in English.</p>
          <p className="small"><button className={'btn sm ' + (lang === 'en' ? 'prism' : 'ghost')} aria-pressed={lang === 'en'} onClick={() => { setLang('en'); setEdit({}); }}>English names (rename without a release)</button></p>
          <table><thead><tr><th>Language</th><th>On</th><th>Whole app</th><th>Checked by a person</th><th>Menus and buttons</th><th>Missing</th><th>Pack</th><th /></tr></thead>
            <tbody>{ov.data.languages.map(l => (
              <tr key={l.lang}><td><b>{NAMES[l.lang] ?? l.lang}</b> <code>{l.lang}</code></td>
                <td><KIT.Toggle label={`${NAMES[l.lang] ?? l.lang} on`} on={l.on} onClick={() => { const on = !l.on; void go(async () => {
                  if (on && l.reviewedPct < 100 && !await sure(`${NAMES[l.lang] ?? l.lang}: ${l.reviewedPct}% of the texts are checked by a person. The rest show in English. Turn it on?`)) return 'Not changed';
                  await api(`/admin/languages/${l.lang}`, { method: 'PUT', body: { on } }); return `${NAMES[l.lang] ?? l.lang} is ${on ? 'on' : 'off'}`; }); }} /></td>
                <td>{l.translatedPct}%</td><td>{l.reviewedPct}%</td><td>{l.translated}/{l.total} <Pill tone={(l.coverage ?? 0) >= 0.9 ? 'green' : (l.coverage ?? 0) > 0 ? 'amber' : 'red'}>{Math.round((l.coverage ?? 0) * 100)}%</Pill></td>
                <td>{l.missing}</td><td className="small">{l.waits ? <Pill tone="amber">Waits for a translator</Pill> : l.source}{l.machine ? ` · ${l.machine} machine` : ''} {l.reviewed ? <Pill tone="green">reviewed</Pill> : l.waits ? null : <Pill tone="amber">needs review</Pill>}
                  <button className="btn sm ghost" onClick={() => go(async () => { let reviewer = ''; if (!l.reviewed) { reviewer = (await ask(`Native reviewer for ${l.lang} (full name). Only mark reviewed after a native speaker checked every string.`) ?? '').trim(); if (reviewer.length < 2) return 'Not marked: a native reviewer name is required'; if (!await sure(`Confirm ${reviewer} is a native ${l.lang} speaker who reviewed this language?`)) return 'Cancelled'; } await api(`/admin/i18n/${l.lang}/meta`, { method: 'PUT', body: { reviewed: !l.reviewed, ...(l.reviewed ? {} : { source: 'native', reviewer, native: true }) } }); return `${l.lang}: ${l.reviewed ? 'marked needs review' : 'marked reviewed'}`; })}>{l.reviewed ? 'Unmark' : 'Mark reviewed'}</button></td><td><button className={'btn sm ' + (lang === l.lang ? 'prism' : 'ghost')} aria-pressed={lang === l.lang} onClick={() => { setLang(l.lang); setEdit({}); }}>Edit</button></td></tr>))}</tbody></table></>)}
      </Card>
      {lang ? <LangReviewCard lang={lang} /> : null}
      <CareTextsCard />
      <TranslateService />
      {lang ? (
        <Card title={`Strings · ${lang}`} extra={<label className="small"><input type="checkbox" checked={onlyMissing} onChange={e => setOnlyMissing(e.target.checked)} /> Missing only</label>}>
          {lang !== 'en' ? <p className="small"><label><input type="checkbox" checked={every} onChange={e => setEvery(e.target.checked)} /> Every text of the app, not only menus and buttons</label>{every && rows.data?.total !== undefined ? <span className="muted"> {rows.data.rows.length} of {rows.data.total.toLocaleString('en-IN')} here. The file has them all.</span> : null}</p> : null}
          {!rows.data ? <p className="muted">{rows.error ?? 'Loading…'}</p> : (
            <table><thead><tr><th>Key</th><th>English</th><th>Translation</th></tr></thead>
              <tbody>{rows.data.rows.filter(r => !onlyMissing || r.missing).map(r => (
                <tr key={r.key}><td className="small"><code>{r.key}</code>{r.unknownKey ? <Pill tone="amber">not in catalogue</Pill> : null}{r.status === 'machine' ? <Pill tone="amber">machine</Pill> : null}{r.renamed ? <Pill tone="green">renamed</Pill> : null}</td><td className="small">{r.english ?? '—'}{r.draft ? <><br /><span className="muted">Machine draft: {r.draft}</span></> : null}</td>
                  <td><input style={{ width: '100%' }} aria-label="Translation" value={edit[r.key] ?? r.text ?? ''} onChange={e => setEdit({ ...edit, [r.key]: e.target.value })} /></td></tr>))}</tbody></table>)}
          <div className="row mt">
            <button className="btn sm prism" disabled={!Object.keys(edit).length} onClick={() => go(async () => {
              const strings = Object.fromEntries(Object.entries(edit).map(([k, v]) => [k, v.trim() ? v : null]));
              const r = await api<{ changed: number }>(`/admin/i18n/${lang}`, { method: 'PUT', body: { strings } }); setEdit({}); return `Saved ${r.changed} strings`; })}>Save</button>
            <button className="btn sm ghost" onClick={() => go(async () => {
              const r = await api<{ rows: Row[] }>(`/admin/i18n/${lang}`);
              const q = (s: string | null) => `"${(s ?? '').replace(/"/g, '""')}"`;
              const text = ['key,english,text', ...r.rows.map(x => [x.key, x.english, x.text].map(q).join(','))].join('\n');
              const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], { type: 'text/csv' })); a.download = `strings-${lang}.csv`; a.click(); return 'CSV downloaded'; })}>Download CSV</button>
            {lang !== 'en' ? <button className="btn sm ghost" onClick={() => go(async () => { await downloadCsv(`/admin/i18n/${lang}/export.csv?every=1`, `all-texts-${lang}.csv`); return 'File with every text downloaded'; })}>Every text, as a file</button> : null}
          </div>
          <p className="muted small mt">Import: paste a CSV or choose a file, then check the preview: pick the key and words columns, see rows that can't be used and keys given twice. Only the rows that pass are sent. Empty text leaves a string as is; one bad row and nothing is saved (a big file goes in parts; the parts before a bad one stay).</p>
          {lang !== 'en' ? <p className="small"><label>Who wrote these words? <select value={by} onChange={e => setBy(e.target.value)}><option value="">Choose</option><option value="reviewed">A person who speaks the language</option><option value="machine">A machine. They are marked as machine until a person reads them</option></select></label></p> : null}
          <p className="small"><label>From a file (up to {sizeText(MAX_FILE)}) <input type="file" accept=".csv,text/csv" onChange={e => { const f = e.target.files?.[0]; if (!f) return; if (f.size > MAX_FILE) { setMsg(`${f.name} is ${sizeText(f.size)}. This page takes files up to ${sizeText(MAX_FILE)}: split it and import the parts.`); e.target.value = ''; return; } setMsg(`${f.name}: ${sizeText(f.size)}. Check the preview below before importing.`); void f.text().then(t => { setCsv(t); setCols(null); }); }} /></label></p>
          <textarea rows={5} style={{ width: '100%', fontFamily: 'monospace' }} aria-label="CSV to import" value={csv} onChange={e => { setCsv(e.target.value); setCols(null); }} />
          {pv ? <div className="importbox" role="region" aria-label="Import preview">
            <div className="row" style={{ flexWrap: 'wrap' }}><b>Preview</b>
              <label className="small">Key column <select value={map!.key} onChange={e => setCols({ ...map!, key: +e.target.value })}>{head.map((h, i) => <option key={i} value={i}>{map!.hasHead ? h || `Column ${i + 1}` : `Column ${i + 1}`}</option>)}</select></label>
              <label className="small">Words column <select value={map!.text} onChange={e => setCols({ ...map!, text: +e.target.value })}>{head.map((h, i) => <option key={i} value={i}>{map!.hasHead ? h || `Column ${i + 1}` : `Column ${i + 1}`}</option>)}</select></label>
              <label className="small"><input type="checkbox" checked={map!.hasHead} onChange={e => setCols({ ...map!, hasHead: e.target.checked })} /> The first row holds the column names</label></div>
            <p className="small">{pv.good.length} rows will be saved{pv.blank ? `, ${pv.blank} with no words are left as they are` : ''}{pv.bad.length ? `, ${pv.bad.length} can't be used` : ''}.</p>
            {pv.twice.length ? <p className="small" role="note"><b>Given twice:</b> {pv.twice.slice(0, 20).join(', ')}{pv.twice.length > 20 ? ` and ${pv.twice.length - 20} more` : ''}. The last one in the file is used.</p> : null}
            {pv.bad.length ? <details open={pv.bad.length <= 10}><summary className="small">Rows that can't be used ({pv.bad.length})</summary><ul className="small">{pv.bad.slice(0, 100).map(b => <li key={b.line}>Row {b.line}: {b.why}</li>)}</ul></details> : null}
            {pv.good.length ? <table><thead><tr><th>Key</th><th>Words</th></tr></thead><tbody>{pv.good.slice(0, 8).map(([k, v], i) => <tr key={i}><td className="small"><code>{k}</code></td><td className="small">{v}</td></tr>)}</tbody></table> : null}
          </div> : null}
          <div className="row mt"><button className="btn sm ghost" disabled={csv.trim().length < 3 || (lang !== 'en' && !by) || !pv?.good.length} onClick={() => go(async () => { const parts = csvParts(toCsv(pv!.good)); let n = 0;
            for (const [i, part] of parts.entries()) { try { n += (await api<{ changed: number }>(`/admin/i18n/${lang}/import`, { method: 'POST', body: { csv: part, status: by || 'reviewed' } })).changed; } catch (e) { if (!i) throw e; throw new Error(`Part ${i + 1} of ${parts.length} was not saved: ${(e as Error).message}. ${n} texts before it are saved.`); } }
            setCsv(''); return `Imported ${n} strings`; })}>Import CSV</button></div>
        </Card>) : null}
    </div>
  );
}
