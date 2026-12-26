/* What the Find helper says (backend admin_helper.py finds; this only words it). Pure, so it can be tested. */
export type Item = { kind: 'page' | 'switch' | 'setting'; id: string; name: string; purpose: string; score: number; on?: boolean; ready?: boolean; value?: unknown; type?: string };
export type Found = { items: Item[]; sure: boolean; want: 'on' | 'off' | null; meaning: boolean };

export const FIRST = 3;      // shown at once; the rest behind "Show more"
export const EXAMPLES = ['Stop the app for a while', 'Make videos longer', 'Give money back to a customer', 'Notification anuppanum'] as const;
const HELLO = /^(hi+|hello|hey|vanakkam|வணக்கம்|good (morning|afternoon|evening)|thanks?( you)?|nandri|நன்றி|ok(ay)?)[\s!.]*$/i;
export const isHello = (q: string) => HELLO.test(q.trim());

/** One line above the answers. It never claims more than was found. */
export function say(f: Found): string {
  if (!f.items.length) return 'I could not find that. Try one or two other words, for example “refund”, “video length” or “sign in”.';
  const [a] = f.items; const many = f.items.length > 1;
  if (!f.sure) return `I am not sure. ${many ? 'These are the nearest ones' : 'This is the nearest one'}:`;
  if (a.kind === 'switch' && f.want && a.on === (f.want === 'on')) return `This one is already ${f.want}${many ? '. Others that are close are below it' : ''}:`;
  if (a.kind === 'switch' && f.want) return `Press the switch to turn it ${f.want}${many ? '. If it is not the right one, look below it' : ''}:`;
  return many ? 'Here is what fits best:' : 'Here it is:';
}

/** A setting's value now, in words. */
export function valueNow(v: unknown): string {
  if (typeof v === 'boolean') return v ? 'On' : 'Off';
  if (Array.isArray(v)) return v.length ? `${v.length} chosen` : 'Nothing chosen';
  if (v === null || v === undefined || v === '') return 'Empty';
  const s = String(v); return s.length > 40 ? s.slice(0, 39) + '…' : s;
}
export const linkOf = (x: Item): string => x.kind === 'page' ? '#/' + x.id : x.kind === 'switch' ? '#/switchdesk?q=' + encodeURIComponent(x.id) : '#/userapp?q=' + encodeURIComponent(x.id);
