import { WithSupport } from '../components/SupportMail';
import { SiteLink } from '../components/ui';
import type { ReactNode } from 'react';
import { HELP_FAQ_TEXT, HOME_FAQ_TEXT, type FaqItem } from './faqText';

const render = (items: FaqItem[]): { q: string; a: ReactNode }[] =>
  items.map(i => ({ q: i.q, a: <p><WithSupport text={i.a} />{i.link && <> <SiteLink drop to={i.link.to}>{i.link.label}.</SiteLink></>}</p> }));

export const HOME_FAQ = render(HOME_FAQ_TEXT);
export const HELP_FAQ = render(HELP_FAQ_TEXT);
