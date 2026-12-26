import { WithSupport } from '../components/SupportMail';
import { Faq, SiteLink } from '../components/ui';
import { questionsFor, type SiteLook } from '../lib/siteLook';
import { HELP_FAQ_TEXT, HOME_FAQ_TEXT, type FaqItem } from './faqText';

const render = (items: FaqItem[]) => items.map(i => ({ id: i.id, q: i.q, a: <p><WithSupport text={i.a} />{i.link && <> {i.link.to.startsWith('/') ? <SiteLink drop to={i.link.to}>{i.link.label}.</SiteLink> : <a href={i.link.to}>{i.link.label}.</a>}</>}</p> }));

/** The website's questions: the built-in ones with staff's words, without the hidden ones, then staff's own (admin Websites → Questions and answers). The help page has the home page's too. */
export function SiteFaq({ look, page }: { look: SiteLook | null; page: 'home' | 'help' }) {
  const home = questionsFor(look, 'home', HOME_FAQ_TEXT);
  const all = page === 'home' ? home : [...home, ...questionsFor(look, 'help', HELP_FAQ_TEXT)];
  return <Faq items={render(all.filter((x, i) => all.findIndex(y => y.q === x.q) === i))} />;
}
