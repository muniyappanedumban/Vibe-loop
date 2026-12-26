// The service status page of the Ads Manager website (features.statusPage, OFF): GET /status/public, open without signing in.
import { api } from './api';
import { ErrorBox, Loading, useLoad } from './ui';
import { OVERALL, PART, partWord, readStatus } from './statusModel';

const IST = (ms: number) => new Date(ms).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
export function StatusPage() {
  const q = useLoad(() => api<unknown>('/status/public').then(readStatus), []);
  return <section data-mscreen="Status" className="page narrow">
    <h1>How LoopVib is doing</h1>
    {q.loading && !q.data ? <Loading label="Checking" /> : q.error ? <ErrorBox error={q.error} retry={q.reload} /> : !q.data ? <p className="muted">The status could not be read. Try again in a moment.</p> : <>
      <p role="status" style={{ fontSize: 20, fontWeight: 700 }}>{OVERALL[q.data.overall]}</p>
      {q.data.notices.map((n, i) => <div key={i} className="card" role="note"><b>{n.title}</b>{n.body ? <p style={{ margin: '4px 0 0' }}>{n.body}</p> : null}{n.until ? <p className="muted small">Until {IST(n.until)}</p> : null}</div>)}
      <div className="table-wrap"><table><tbody>{Object.keys(q.data.parts).map(k => <tr key={k}><td>{PART[k]}</td><td>{partWord(q.data!, k)}</td></tr>)}</tbody></table></div>
      <p className="muted small">Checked {IST(q.data.checkedAt)}. <button className="btn btn--link" onClick={q.reload}>Check again</button></p>
    </>}
    <p><a className="btn" href="#/">Back</a></p>
  </section>;
}
