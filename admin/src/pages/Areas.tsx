/* Step 67 of the owner's design (26 Dec): one switch opens or closes a whole part of the app. It is the `areas` key of the same settings layer as the
   screens below it, so who it is for, Save, the second person, the history and the way back are the page's own. Set times: Scheduled switches. */
import { useEffect, useState } from 'react';
import { KIT } from '../App';
import { api } from '../api';
import { isOpen, whyNot, type Area } from '../areas';

export function Areas({ e }: { e: any }) {
  const { Card, Pill, Toggle } = KIT;
  const [list, setList] = useState<Area[]>([]); const [least, setLeast] = useState(3); const [err, setErr] = useState('');
  const load = () => { setErr(''); api<{ items: Area[]; least: number }>('/admin/areas').then(r => { setList(r.items); setLeast(r.least); }).catch(x => setErr(x instanceof Error ? x.message : 'The parts did not load.')); };
  useEffect(load, []);
  const eff = e.eff.areas; const shut = list.filter(a => !isOpen(eff, a.id));
  const set = (id: string, open: boolean) => e.upd((d: any) => { d.areas = { ...(d.areas ?? {}), [id]: open }; });
  return <Card title="Parts of the app" extra={<Pill tone={shut.length ? 'red' : 'mint'}>{shut.length ? `${shut.length} closed` : 'all open'}</Pill>}>
    <p className="note">Closing a part takes its pages and buttons out of the app, and our server refuses new things there, in less than a minute after Save. Orders, rides, bookings and bills already
      under way can still be finished. For a set day and time use <a className="link" href="#/schedules">Scheduled switches</a>.</p>
    {err ? <p className="small" role="alert">{err} <button className="linkbtn" onClick={load}>Try again</button></p> : null}
    <div className="sgrid">{list.map(a => { const open = isOpen(eff, a.id), no = open ? whyNot(list, eff, a.id, least) : '', own = e.draft.areas && a.id in e.draft.areas;
      return <div key={a.id} className={'stile' + (open ? '' : ' off') + (own ? ' set' : '')} data-area={a.id}>
        <div className="grow"><b>{a.name}</b><small>{a.note}{a.pages.length ? ` · ${a.pages.length} pages` : ''}</small>
          <small>{no || (own ? <button className="linkbtn" onClick={() => e.upd((d: any) => { delete d.areas[a.id]; if (!Object.keys(d.areas).length) delete d.areas; })}>changed here · put back</button> : 'normal setting')}</small></div>
        {a.always ? <Pill tone="gray">always on</Pill> : <Toggle label={a.name} on={open} disabled={e.isLang || !!no} onClick={() => set(a.id, !open)} />}</div>; })}</div>
    {shut.length ? <div className="row mt"><button className="btn sm ghost" disabled={e.isLang} onClick={() => e.upd((d: any) => { d.areas = { ...(d.areas ?? {}), ...Object.fromEntries(shut.map(a => [a.id, true])) }; })}>Open everything</button></div> : null}
  </Card>;
}
