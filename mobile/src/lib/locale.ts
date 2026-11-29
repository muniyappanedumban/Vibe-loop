// India-first formatting (INDIA-001/002/003). Numbers and dates use en-IN (lakh/crore grouping, day-month order).
// Times stay in the device's own time zone (people outside India see their local time). Use IST only for things
// that are scheduled in India time, such as a festival drop or a payout cut-off.
export const LOCALE = 'en-IN';
export const IST = 'Asia/Kolkata';

export const num = (n?: number | null, max = 0) => (n == null ? '—' : n.toLocaleString(LOCALE, { maximumFractionDigits: max }));
/** Paise → "₹1,23,456.50". */
export const inr = (paise?: number | null) => (paise == null ? '—' : `₹${(paise / 100).toLocaleString(LOCALE, { minimumFractionDigits: paise % 100 ? 2 : 0, maximumFractionDigits: 2 })}`);
export const date = (t: number | Date, o: Intl.DateTimeFormatOptions = { day: 'numeric', month: 'short', year: 'numeric' }) => new Date(t).toLocaleDateString(LOCALE, o);
export const dateTime = (t: number | Date, o: Intl.DateTimeFormatOptions = { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) => new Date(t).toLocaleString(LOCALE, o);
/** The same moment shown in India time, labelled so nobody mistakes it for their local time. */
export const ist = (t: number | Date, o: Intl.DateTimeFormatOptions = { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) => `${new Date(t).toLocaleString(LOCALE, { ...o, timeZone: IST })} IST`;

/** Indian mobile numbers: 10 digits starting 6-9, optional +91 / 91 / 0 prefix. */
export const inDigits = (s: string) => { const d = s.replace(/\D/g, ''); return d.length === 12 && d.startsWith('91') ? d.slice(2) : d.length === 11 && d.startsWith('0') ? d.slice(1) : d; };
export const validINPhone = (s: string) => /^[6-9]\d{9}$/.test(inDigits(s));
/** "+91 98765 43210" (or the input unchanged if it isn't an Indian mobile). */
export const formatINPhone = (s: string) => { const d = inDigits(s); return /^[6-9]\d{9}$/.test(d) ? `+91 ${d.slice(0, 5)} ${d.slice(5)}` : s; };
