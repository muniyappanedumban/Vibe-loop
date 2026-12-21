/* RAJI's money brief for staff (idea 13, owner yes 21 Dec; features.rajiMoneyBrief OFF). Read only: nothing is paid, refunded or reconciled from here. */
import { useState } from 'react';
import { KIT } from '../App';
import { useApi } from '../api';

type Brief = { from: number; to: number; paid: { count: number; paise: number }; refunded: { count: number; paise: number }; mismatches: number | null;
  gst: { cgst: number; sgst: number; igst: number; count: number } | null; utrWaiting: number; say: string };
const rs = (p: number) => `₹${(p / 100).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const when = (t: number) => new Date(t).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });

export function MoneyBrief() {
  const { Card, ApiErr } = KIT;
  const [hours, setHours] = useState(24);
  const r = useApi<Brief>(`/admin/raji/money-brief?hours=${hours}`); const b = r.data;
  return <Card title="RAJI money brief" extra={<div className="row">{[24, 72, 168].map(h => <button key={h} className={`btn sm ${h === hours ? '' : 'ghost'}`} onClick={() => setHours(h)}>{h === 24 ? 'Last day' : h === 72 ? '3 days' : '7 days'}</button>)}</div>}>
    <p className="note">Read only. Payments, refunds and reconcile stay on their own pages.</p>
    {r.error ? <ApiErr msg={r.error} retry={r.reload} /> : null}
    {b ? <>
      <p><b>{b.say}</b></p>
      <div className="mlist">
        <a className="sres" href="#/finance"><div className="grow"><b>Paid</b><small>{b.paid.count} orders</small></div><span>{rs(b.paid.paise)}</span></a>
        <a className="sres" href="#/recon"><div className="grow"><b>Refunded</b><small>{b.refunded.count} refunds</small></div><span>{rs(b.refunded.paise)}</span></a>
        <a className="sres" href="#/recon"><div className="grow"><b>Ledger mismatches</b><small>{b.mismatches == null ? 'Could not be read' : b.mismatches ? 'To look at' : 'All match'}</small></div><span>{b.mismatches ?? '—'}</span></a>
        {b.gst ? <a className="sres" href="#/finance"><div className="grow"><b>GST collected</b><small>{b.gst.count} bills</small></div><span>{rs(b.gst.cgst + b.gst.sgst + b.gst.igst)}</span></a> : null}
        <div className="sres"><div className="grow"><b>Bank-reference checks waiting</b><small>Need a person</small></div><span>{b.utrWaiting}</span></div>
      </div>
      <p className="small">From {when(b.from)} to {when(b.to)}</p>
    </> : null}
  </Card>;
}
