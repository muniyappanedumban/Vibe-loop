// The one sign-in field takes a mobile number, an email or an @ID. While it holds nothing or only a number, +91 stands in front of it.
/** Nothing typed yet, or only digits and the signs people write between them. */
export const numberLike = (v: string) => /^[\d\s()+-]*$/.test(v);
/** What the field keeps. A pasted "+91 98765 43210", "098765 43210" or "91 98765 43210" loses the code that already stands in front;
 *  an email or @ID, and a number still being typed, stay letter for letter. Another country's number stays as it is: the server says it can't be used. */
export function keepIdent(v: string): string {
  const t = v.trimStart(); if (!numberLike(t)) return v;
  if (/^\+(9(1)?)?\s*$/.test(t)) return '';      // "+91" typed by hand: it is there already
  if (t.startsWith('+') && !/^\+\s*91/.test(t)) return v;
  const d = t.replace(/\D/g, ''), n = t.startsWith('+') || (d.length === 12 && d.startsWith('91')) ? d.slice(2) : d.length === 11 && d.startsWith('0') ? d.slice(1) : null;
  return n === null ? v : n.length > 5 ? `${n.slice(0, 5)} ${n.slice(5)}` : n;
}
/** +91 in front only where it is true: not beside another country's number. */
export const showsCode = (v: string) => numberLike(v) && !v.trim().startsWith('+');
