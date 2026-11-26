import { Link } from 'react-router-dom';
import type { ReactNode } from 'react';
import { HELP_FAQ_TEXT, HOME_FAQ_TEXT, type FaqItem } from './faqText';

const render = (items: FaqItem[]): { q: string; a: ReactNode }[] =>
  items.map(i => ({ q: i.q, a: <p>{i.a}{i.link && <> <Link to={i.link.to}>{i.link.label}</Link>.</>}</p> }));

export const HOME_FAQ = render(HOME_FAQ_TEXT);
export const HELP_FAQ = render(HELP_FAQ_TEXT);
