import { api } from './api';
import { grievanceView, type CompanyAnswer, type GrievanceAnswer } from './grievanceModel';
import { useLoad } from './ui';

/** R125 J10: grievance block. `full` on Help & support; the short form sits in the footer of every Ads Manager page. */
export function Grievance({ full = false, signedOut = false }: { full?: boolean; signedOut?: boolean }) {
  const q = useLoad(() => api<GrievanceAnswer>('/speakup/grievance-officer').catch(() => null), []);
  const co = useLoad(() => api<CompanyAnswer>('/legal/company').catch(() => null), []);
  const g = grievanceView(q.data, co.data);
  const links = g.contacts.map((c, i) => <span key={i}>{i ? ' · ' : ''}{c.href ? <a href={c.href} rel="noopener">{c.label === c.value ? c.value : `${c.label}: ${c.value}`}</a> : `${c.label}: ${c.value}`}</span>);
  if (!full) return <footer className="grievance-foot small muted" data-grievance data-mscreen="Grievance"><b>{g.title}</b> · {links}{g.times ? ` · ${g.times}` : ''}{signedOut ? null : <> · <a href="#/support">File via Helpdesk</a></>}</footer>;
  return <section className="card grievance" data-grievance data-mscreen="Grievance" aria-labelledby="gr-h"><h2 id="gr-h">{g.title}</h2>{g.body ? <p>{g.body}</p> : null}<p>{links}</p>{g.times ? <p className="muted small">{g.times}</p> : null}</section>;
}
