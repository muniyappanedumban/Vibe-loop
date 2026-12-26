/* UX 62: one page header for every page: the title and Help (top bar), one line on what the page is for (HELP, pageIntro), and the
   page's own actions on the right of that line (the Console's .pagehead). A page puts its buttons there with <PageActions>. */
import { useEffect, useState, type ReactNode } from 'react';
import { createPortal } from 'react-dom';

export const PAGE_ACTIONS_ID = 'page-actions';

/** A page's own buttons, shown in the shared header. Nothing shows until the header is there. */
export function PageActions({ children }: { children: ReactNode }) {
  const [el, setEl] = useState<HTMLElement | null>(null);
  useEffect(() => { setEl(document.getElementById(PAGE_ACTIONS_ID)); }, []);
  return el ? createPortal(children, el) : null;
}
