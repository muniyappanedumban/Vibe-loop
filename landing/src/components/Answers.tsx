// The direct answer at the top of a main page and its questions at the end. Text: content/answers.ts.
import { ANSWERS, questionsOf } from '../content/answers';
import { On } from '../lib/siteLook';
import { Linked } from './Linked';
import { Faq } from './ui';

export function ShortAnswer({ path }: { path: string }) {
  const a = ANSWERS[path]; if (!a) return null;
  return (
    <section className="section section--tight" aria-labelledby="short-answer">
      <div className="container container--narrow answer">
        <h2 id="short-answer">{a.ask}</h2>
        <p className="lead"><Linked text={a.short} skip={path} /></p>
      </div>
    </section>
  );
}

export function Questions({ path, title }: { path: string; title: string }) {
  const items = questionsOf(path); if (!items.length) return null;
  return (
    <On part="faq">
      <section className="section" aria-labelledby="questions">
        <div className="container container--narrow">
          <h2 id="questions" style={{ fontSize: '1.6rem', marginBottom: 'var(--s-5)' }}>{title}</h2>
          <Faq items={items.map(x => ({ q: x.q, a: <p>{x.a}</p> }))} />
        </div>
      </section>
    </On>
  );
}
