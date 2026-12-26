// Ads Manager Learning Centre (R54 §9 O, approved 2 Dec): articles come from the help centre (admin-written, per module/state/
// platform rules), never from this app's code. Plain text only.
import { Icon } from './icons';
import type { ReactNode } from 'react';
import { api } from './api';
import { Empty, ErrorBox, Loading, useLoad } from './ui';
import { learnSections, paragraphs, type Home } from './learnModel';

const CTX = 'module=glow&platform=web';
export const Learn = ({ slug }: { slug?: string }) => (slug ? <Article slug={slug} /> : <Guides />);
function Guides() {
  const q = useLoad(() => api<Home>(`/support/help/home?${CTX}`), []);
  const secs = learnSections(q.data);
  return (
    <section data-mscreen="Learn" className="page">
      <h1>Learn</h1>
      <p className="muted">How ads work on Glow, written by LoopVib. Nothing here promises reach, leads, installs or sales.</p>
      {q.error ? <ErrorBox error={q.error} retry={q.reload} /> : q.loading ? <Loading rows={4} label="Loading guides" />
        : secs.length ? secs.map(s => (
          <div key={s.id} className="card">
            <h2>{s.name}</h2>
            <ul className="list">{s.articles.map(a => <li key={a.slug}><a href={`#/learn/${encodeURIComponent(a.slug)}`}><b>{a.title}</b></a>{a.summary ? <span className="muted"> · {a.summary}</span> : null}</li>)}</ul>
          </div>))
        : <Empty title="No guides yet">LoopVib hasn't published Ads Manager guides for your area. Support can help meanwhile.</Empty>}
    </section>
  );
}

function Article({ slug }: { slug: string }) {
  const q = useLoad(() => api<{ title: string; summary?: string; body?: string; updatedAt?: number }>(`/support/help/${encodeURIComponent(slug)}?module=glow&platform=web`), [slug]);
  return (
    <section data-mscreen="Article" className="page narrow">
      <p className="noprint"><a href="#/learn" className="back-link"><Icon name="back" size={14} /> All guides</a></p>
      {q.error ? <ErrorBox error={q.error} retry={q.reload} /> : !q.data ? <Loading rows={6} label="Loading guide" /> : <article className="card">
        <h1>{q.data.title}</h1>
        {q.data.summary ? <p className="muted">{q.data.summary}</p> : null}
        {(() => { const ps = paragraphs(q.data.body); const out: ReactNode[] = []; let list: string[] = [];
          const flush = () => { if (list.length) { out.push(<ul key={`l${out.length}`} className="list">{list.map((t, i) => <li key={i}>{t}</li>)}</ul>); list = []; } };
          ps.forEach(p => { if (p.kind === 'li') list.push(p.text); else { flush(); out.push(<p key={`p${out.length}`}>{p.text}</p>); } }); flush(); return out; })()}
        <button className="btn noprint" onClick={() => window.print()}>Print / save as PDF</button>
      </article>}
    </section>
  );
}
