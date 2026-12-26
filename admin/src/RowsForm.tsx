/* A list as a small table with boxes: staff never have to write code-like text. "Edit" opens it under the list, Save hands the lines over. */
import { useState } from 'react';
import { readRows, toForm, type Form, type RowCol } from './listRows';

export function RowsForm({ rows, cols, label, add = 'Add a line', onSave }: { rows: object[]; cols: RowCol[]; label: string; add?: string; onSave: (rows: Record<string, unknown>[]) => void | Promise<void> }) {
  const [forms, setForms] = useState<Form[] | null>(null); const [problem, setProblem] = useState('');
  if (!forms) return <button className="btn sm ghost" onClick={() => { setProblem(''); setForms(rows.length ? rows.map((r, i) => ({ ...toForm(r as Record<string, unknown>, cols), '#': String(i) })) : [{}]); }}>{label}</button>;
  const set = (i: number, k: string, v: string) => setForms(forms.map((f, j) => (j === i ? { ...f, [k]: v } : f)));
  const save = async () => { const r = readRows(forms, cols); if ('problem' in r) { setProblem(r.problem); return; } setProblem(''); await onSave(r.rows); setForms(null); };
  return <div className="mt" role="group" aria-label={label}>
    <div className="table-wrap"><table><thead><tr>{cols.map(c => <th key={c.k} scope="col">{c.label}</th>)}<th scope="col" aria-label="Take out" /></tr></thead>
      <tbody>{forms.map((f, i) => <tr key={i}>{cols.map(c => { const at = `${c.label}, line ${i + 1}`, v = f[c.k] ?? '';
        return <td key={c.k}>{c.kind === 'yesno' ? <input type="checkbox" aria-label={at} checked={v === 'yes'} onChange={e => set(i, c.k, e.target.checked ? 'yes' : '')} />
          : c.choices ? <select aria-label={at} value={v} onChange={e => set(i, c.k, e.target.value)}><option value="">Choose</option>{c.choices.map(([k, w]) => <option key={k} value={k}>{w}</option>)}</select>
            : <input aria-label={at} type={c.kind === 'day' || c.kind === 'date' ? 'date' : 'text'} inputMode={c.kind === 'rupees' || c.kind === 'percent' || c.kind === 'number' ? 'decimal' : undefined} placeholder={c.hint ?? (c.kind === 'rupees' ? '₹' : c.kind === 'percent' ? '%' : '')} value={v} maxLength={300} onChange={e => set(i, c.k, e.target.value)} />}</td>; })}
        <td><button className="btn sm ghost" aria-label={`Take out line ${i + 1}`} onClick={() => setForms(forms.filter((_, j) => j !== i))}>Take out</button></td></tr>)}</tbody></table></div>
    {problem ? <p className="red small" role="alert">{problem}</p> : null}
    <div className="row wrap mt" style={{ gap: 8 }}><button className="btn sm ghost" onClick={() => setForms([...forms, {}])}>{add}</button>
      <button className="btn sm prism" onClick={() => void save()}>Save</button><button className="btn sm ghost" onClick={() => setForms(null)}>Cancel</button></div></div>;
}
