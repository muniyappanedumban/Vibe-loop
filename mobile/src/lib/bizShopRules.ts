/** Small rules of the business screens (test/bizShop.test.ts). */
/** A price in paise as rupees; null when there is none (the shop is asked). */
export const rupeesOf = (p: number): string | null => (p > 0 ? `₹${(p / 100).toLocaleString('en-IN', { minimumFractionDigits: p % 100 ? 2 : 0, maximumFractionDigits: 2 })}` : null);
/** Saved replies for what is being typed: only while the box holds one word that starts with "/". */
export const repliesFor = <R extends { short: string }>(draft: string, all: R[]): R[] => { const m = /^\/([a-z0-9_-]*)$/i.exec(draft); return m ? all.filter(r => r.short.startsWith(m[1].toLowerCase())).slice(0, 5) : []; };
export const orderWord = (s: string, t: (k: string, en: string) => string): string => ({ new: t('app.chat.BizOrders.s_new', 'New'), accepted: t('app.chat.BizOrders.s_accepted', 'Accepted'), ready: t('app.chat.BizOrders.s_ready', 'Ready'), done: t('app.chat.BizOrders.s_done', 'Completed'), cancelled: t('app.chat.BizOrders.s_cancelled', 'Cancelled') } as Record<string, string>)[s] ?? s;
