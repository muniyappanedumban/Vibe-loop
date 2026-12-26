// My Day > Workouts and yoga (server: myday_moves.py). Our own words only; people see a routine only after a named person has checked it and staff show it.
import { Many, Pick, PickAll } from './BulkBar';
import { useState } from 'react';
import { KIT } from '../App';
import { api, useApi } from '../api';
import { ask } from '../Ask';
import { EMPTY_MOVE, moveBody, moveForm, slugOf, RECIPE_WORDS, recipeState, type Move, type MoveForm } from '../myDay';

export function MyDayMoves({ kind, title, who, say }: { kind: 'workouts' | 'yoga'; title: string; who: string; say: (m: string) => void }) {
  const { Card, Pill, ApiErr } = KIT; const url = `/admin/myday/moves/${kind}`; const list = useApi<{ items: Move[] }>(url);
  const [f, setF] = useState<MoveForm>(EMPTY_MOVE); const [slug, setSlug] = useState<string | null>(null); const [busy, setBusy] = useState(false); const [check, setCheck] = useState({ name: '', role: '' });
  const run = async (fn: () => Promise<unknown>, ok: string) => { setBusy(true); try { await fn(); say(ok); list.reload(); return true; } catch (e) { say(`Not saved: ${(e as Error).message}`); return false; } finally { setBusy(false); } };
  const save = async () => {
    const s = slug ?? slugOf(f.title); if (s.length < 3) { say('Give it a name of 3 letters or more.'); return; } const b = moveBody(f); if (typeof b === 'string') { say(b); return; }
    if (await run(() => api(`${url}/${s}`, { method: 'PUT', body: b }), 'Saved. It is hidden until a named person has checked it.')) { setSlug(null); setF(EMPTY_MOVE); }
  };
  const items = list.data?.items ?? [];
  return <Card title={title} extra={<button className="btn sm ghost" disabled={busy} onClick={() => void run(() => api(`${url}/drafts`, { method: 'POST' }), 'Our first texts are in the list. They stay hidden until checked.')}>Add our first texts</button>}>
    {list.error ? <ApiErr msg={list.error} off={list.off} retry={list.reload} /> : null}
    {items.length ? <Many ids={items.map(r => r.slug)} name={id => items.find(r => r.slug === id)?.title ?? id} done={list.reload} acts={[{ key: 'del', name: 'Delete', danger: true, plain: true, no: id => items.find(r => r.slug === id)?.published ? 'People see it now. Hide it first' : null, each: id => api(`${url}/${id}`, { method: 'DELETE' }) }]}>{pk => <table><thead><tr><PickAll p={pk} /><th>Name</th><th>Level</th><th>State</th><th>Checked by</th><th /></tr></thead><tbody>{items.map(r => { const st = recipeState(r);
      return <tr key={r.slug}><Pick p={pk} id={r.slug} name={r.title} /><td><b>{r.title}</b><div className="muted small">{r.steps.length} steps{r.seated ? ' · on a chair' : ''}</div></td><td>{r.level}</td>
        <td><Pill tone={st === 'shown' ? 'mint' : st === 'checked' ? 'amber' : 'gray'}>{RECIPE_WORDS[st]}</Pill></td><td>{r.checkedBy?.name ? `${r.checkedBy.name}, ${r.checkedBy.role}` : <span className="muted">Nobody yet</span>}</td>
        <td className="row" style={{ gap: 6, flexWrap: 'wrap' }}><button className="btn sm ghost" disabled={busy} onClick={() => { setSlug(r.slug); setF(moveForm(r)); }}>Change</button>
          {st === 'waiting' ? <button className="btn sm" disabled={busy || check.name.trim().length < 3 || check.role.trim().length < 3} onClick={() => void run(() => api(`${url}/${r.slug}/check`, { method: 'POST', body: check }), 'Check recorded.')}>Record the check</button>
            : <button className="btn sm" disabled={busy} onClick={() => void run(() => api(`${url}/${r.slug}/publish`, { method: 'POST', body: { on: !r.published } }), r.published ? 'Taken off.' : 'People can see it now.')}>{r.published ? 'Take off' : 'Show to people'}</button>}
          {!r.published ? <button className="btn sm ghost" disabled={busy} onClick={async () => { if (await ask(`Delete "${r.title}"? Type yes to delete.`) === 'yes') void run(() => api(`${url}/${r.slug}`, { method: 'DELETE' }), 'Deleted.'); }}>Delete</button> : null}</td></tr>; })}</tbody></table>}</Many>
      : <div className="empty"><b>Nothing here yet.</b> Add our first texts, or write one below.</div>}
    <div className="row" style={{ gap: 10, flexWrap: 'wrap', margin: '10px 0' }}>
      <label>Who checked it (full name)<input maxLength={80} value={check.name} onChange={e => setCheck({ ...check, name: e.target.value })} /></label>
      <label>What they are<input maxLength={60} value={check.role} onChange={e => setCheck({ ...check, role: e.target.value })} placeholder={who} /></label></div>
    <h4>{slug ? `Change: ${slug}` : 'Write one'}</h4>
    <form className="grid" style={{ gap: 10, maxWidth: 720 }} onSubmit={e => { e.preventDefault(); void save(); }}>
      <label>Name<input required maxLength={80} value={f.title} onChange={e => setF({ ...f, title: e.target.value })} /></label>
      <div className="row" style={{ gap: 10, flexWrap: 'wrap' }}><label>Level<select value={f.level} onChange={e => setF({ ...f, level: e.target.value as Move['level'] })}><option value="easy">Easy</option><option value="medium">Medium</option><option value="hard">Hard</option></select></label>
        <label className="row" style={{ gap: 6 }}><input type="checkbox" checked={f.seated} onChange={e => setF({ ...f, seated: e.target.checked })} />On a chair</label></div>
      <label>Who should take care or ask a doctor first<textarea required rows={2} maxLength={300} value={f.care} onChange={e => setF({ ...f, care: e.target.value })} /></label>
      <label>Steps, one on each line: seconds | name | how<textarea required rows={6} value={f.steps} onChange={e => setF({ ...f, steps: e.target.value })} placeholder="45 | Wall push | Stand an arm away from a wall, bend your elbows, push back." /></label>
      <div className="row" style={{ gap: 8 }}><button className="btn" disabled={busy}>{slug ? 'Save the change' : 'Add it'}</button>{slug ? <button type="button" className="btn ghost" onClick={() => { setSlug(null); setF(EMPTY_MOVE); }}>Stop changing</button> : null}</div>
    </form>
  </Card>;
}
