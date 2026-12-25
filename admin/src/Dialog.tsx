/* UX 42: one dialog for the whole admin. While it is open, Tab and Shift+Tab stay inside it, Escape closes it, and when it closes the
   keyboard focus goes back to the button that opened it. Used by the person drawer and "Confirm it's you"; new dialogs use it too. */
import { useEffect, useRef, type CSSProperties, type ReactNode, type RefObject } from 'react';
import { FOCUSABLE, nextInTrap } from './focusTrap';

/** Keeps focus inside `ref` while mounted; Escape calls onClose; focus returns to what had it before. */
export function useFocusTrap(ref: RefObject<HTMLElement | null>, onClose?: () => void) {
  const close = useRef(onClose); close.current = onClose;
  useEffect(() => {
    const box = ref.current; if (!box) return;
    const back = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    const items = () => [...box.querySelectorAll<HTMLElement>(FOCUSABLE)].filter(x => x.getClientRects().length > 0);
    if (!box.contains(document.activeElement)) (box.querySelector<HTMLElement>('[autofocus]') ?? items()[0] ?? box).focus();
    const key = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && close.current) { e.preventDefault(); e.stopPropagation(); close.current(); return; }
      if (e.key !== 'Tab') return;
      const list = items(); const i = nextInTrap(list.length, list.indexOf(document.activeElement as HTMLElement), e.shiftKey);
      if (i === null) return;
      e.preventDefault(); (i < 0 ? box : list[i]).focus();
    };
    box.addEventListener('keydown', key);
    return () => { box.removeEventListener('keydown', key); if (back && back.isConnected) back.focus(); };
  }, [ref]);
}

type Props = { label?: string; labelledBy?: string; onClose: () => void; children: ReactNode; className?: string; style?: CSSProperties;
  backClassName?: string; backStyle?: CSSProperties; closeOnBack?: boolean };
/** A modal window or side drawer: `backClassName` is the dimmed page behind it (a click there closes it when closeOnBack). */
export function Dialog({ label, labelledBy, onClose, children, className, style, backClassName, backStyle, closeOnBack = true }: Props) {
  const box = useRef<HTMLElement>(null); useFocusTrap(box, onClose);
  return <div className={backClassName} style={backStyle} onClick={closeOnBack ? onClose : undefined}>
    <section ref={box} role="dialog" aria-modal="true" aria-label={labelledBy ? undefined : label} aria-labelledby={labelledBy} tabIndex={-1}
      className={className} style={style} onClick={e => e.stopPropagation()}>{children}</section>
  </div>;
}
