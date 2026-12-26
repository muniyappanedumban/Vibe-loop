/* UX 53: the filters of a list: how many are on, clear them, and keep them under a name to use again. Switch adminSavedFilters (OFF): the server says with the
   person's rights whether it is on, so a list asks nothing more. Each member of staff has their own sets, in this browser. Give it choices only, never what was
   typed to find a person. test/savedFilters.test.ts */
import { useContext, useState } from 'react';
import { ask } from '../Ask';
import { getUser } from '../api';
import { PermCtx } from '../permCtx';
import { activeCount, addSaved, chosen, readSaved, renameSaved, sameSet, writeSaved, type Choice, type Saved } from '../savedFilters';

type Props = { /** the list's own name */ table: string; f: Record<string, Choice>; /** after the filters changed: back to the first page */ then?: () => void };
export function SavedFilterBar(p: Props) { return useContext(PermCtx)?.tools?.savedFilters === true ? <Bar {...p} /> : null; }

function Bar({ table, f, then }: Props) {
  const staff = getUser()?.id; const [list, setList] = useState<Saved[]>(() => readSaved(table, staff)); const [name, setName] = useState(''); const [edit, setEdit] = useState(false);
  const now = chosen(f), n = activeCount(now), known = list.some(s => sameSet(s.f, now));
  const put = (l: Saved[]) => { setList(l); writeSaved(table, l, staff); if (!l.length) setEdit(false); };
  const use = (to: Record<string, string>) => { for (const [k, [v, set, normal = '']] of Object.entries(f)) if ((to[k] ?? normal) !== v) set(to[k] ?? normal); then?.(); };
  const rename = async (s: Saved) => { const to = await ask(`New name for "${s.name}"`, s.name); if (to?.trim()) put(renameSaved(list, s.name, to)); };
  if (!n && !list.length) return null;
  return <div className="savedbar" role="group" aria-label="Saved filters">
    <span className="small muted" role="status">{n ? `${n} filter${n === 1 ? '' : 's'} on` : 'No filters on'}</span>{n ? <button type="button" className="linkbtn" onClick={() => use({})}>Clear</button> : null}
    {list.map(s => edit ? <span key={s.name} className="row"><b className="small">{s.name}</b><button type="button" className="linkbtn" aria-label={`Rename saved filters ${s.name}`} onClick={() => void rename(s)}>Rename</button><button type="button" className="linkbtn" aria-label={`Delete saved filters ${s.name}`} onClick={() => put(list.filter(x => x.name !== s.name))}>Delete</button></span>
      : <button type="button" key={s.name} className={'btn sm ' + (sameSet(s.f, now) ? 'prism' : 'ghost')} aria-pressed={sameSet(s.f, now)} onClick={() => use(s.f)}>{s.name}</button>)}
    {list.length ? <button type="button" className="linkbtn" aria-expanded={edit} onClick={() => setEdit(!edit)}>{edit ? 'Done' : 'Edit names'}</button> : null}
    {n && !known ? <form className="row" onSubmit={e => { e.preventDefault(); if (!name.trim()) return; put(addSaved(list, name, now)); setName(''); }}><input aria-label="Name for these filters" placeholder="Name these filters" value={name} maxLength={40} onChange={e => setName(e.target.value)} />
      <button className="btn sm" disabled={!name.trim()}>Save filters</button></form> : null}
  </div>;
}
