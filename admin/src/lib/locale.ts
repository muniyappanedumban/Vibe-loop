// India-first formatting (INDIA-001/002/003). Numbers and dates use en-IN (lakh/crore grouping, day-month order).
// R44 #11 India-only: every date and time shows in India time (Asia/Kolkata), whatever the phone's own zone.
// ist() also writes "IST" after it, for things scheduled in India time such as a festival drop or a payout cut-off.
export const LOCALE = 'en-IN';
export const IST = 'Asia/Kolkata';

export const num = (n?: number | null, max = 0) => (n == null ? '—' : n.toLocaleString(LOCALE, { maximumFractionDigits: max }));
/** Paise → "₹1,23,456.50". */
export const inr = (paise?: number | null) => rupees(paise);
/** Paise → "₹1,234" for whole rupees and "₹1,234.50" when there are paise (never "₹12.5"): bills, fees, receipts. `sign` for
 *  another currency: rupees(500, 'USD ') = "USD 5". The one formula behind inr() too (UX gap 38, 26 Dec). */
export const rupees = (paise?: number | null, sign = '₹') => (paise == null ? '—' : `${sign}${(paise / 100).toLocaleString(LOCALE, { minimumFractionDigits: paise % 100 ? 2 : 0, maximumFractionDigits: 2 })}`);
export const date = (t: number | Date, o: Intl.DateTimeFormatOptions = { day: 'numeric', month: 'short', year: 'numeric' }) => new Date(t).toLocaleDateString(LOCALE, { timeZone: IST, ...o });
/** The one clock style for chats: 9:46 pm, India time. */
/** The same day and clock in the words of the person's language (names of days and months), always India's time. */
export const dateIn = (lang: string | null | undefined, t: number | Date, o: Intl.DateTimeFormatOptions = { day: 'numeric', month: 'long' }) => { try { return new Date(t).toLocaleDateString(`${lang || 'en'}-IN`, { timeZone: IST, ...o }); } catch { return date(t, o); } };
export const clockIn = (lang: string | null | undefined, t: number | Date) => { try { return new Date(t).toLocaleTimeString(`${lang || 'en'}-IN`, { timeZone: IST, hour: 'numeric', minute: '2-digit' }); } catch { return clockTime(t); } };
export const clockTime = (t: number | Date) => new Date(t).toLocaleTimeString(LOCALE, { timeZone: IST, hour: 'numeric', minute: '2-digit' });
export const dateTime = (t: number | Date, o: Intl.DateTimeFormatOptions = { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) => new Date(t).toLocaleString(LOCALE, { timeZone: IST, ...o });
/** The same moment shown in India time, labelled so nobody mistakes it for their local time. */
export const ist = (t: number | Date, o: Intl.DateTimeFormatOptions = { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) => `${new Date(t).toLocaleString(LOCALE, { ...o, timeZone: IST })} IST`;

/** Indian mobile numbers: 10 digits starting 6-9, optional +91 / 91 / 0 prefix. */
export const inDigits = (s: string) => { const d = s.replace(/\D/g, ''); return d.length === 12 && d.startsWith('91') ? d.slice(2) : d.length === 11 && d.startsWith('0') ? d.slice(1) : d; };
export const validINPhone = (s: string) => /^[6-9]\d{9}$/.test(inDigits(s));
/** "+91 98765 43210" (or the input unchanged if it isn't an Indian mobile). */
export const formatINPhone = (s: string) => { const d = inDigits(s); return /^[6-9]\d{9}$/.test(d) ? `+91 ${d.slice(0, 5)} ${d.slice(5)}` : s; };
/** The one stored form, same as the web (R44 #11): "+91XXXXXXXXXX"; '' when empty; null when not a valid Indian mobile. */
export const storedPhone = (s: string): string | null => !s.trim() ? '' : validINPhone(s) ? `+91${inDigits(s)}` : null;
