// The sentence for an order that is read aloud: words only, no phone (test/readAloud.test.ts).
import { dateTime } from './locale';
type T = (k: string, en: string) => string;
export type Parts = { what: 'lift' | 'job' | 'order' | 'other'; service: string | null; seats: number | null; from: string | null; to: string | null; km: number | null; amount: number | null; offer: boolean; at: number | null; items: number | null };
const K = 'app.lib.readAloud.';
export function aloud(p: Parts, $t: T, money: (n: number) => string): string {
  const put = (s: string, o: Record<string, string | number | null>) => Object.entries(o).reduce((x, [k, v]) => x.replace(`{${k}}`, String(v ?? '')), s);
  const what = p.what === 'lift' ? (p.service === 'parcel' ? $t(K + 'parcel', 'New parcel') : $t(K + 'lift', 'New lift')) : p.what === 'job' ? $t(K + 'job', 'New delivery') : $t(K + 'order', 'New order');
  return [what, p.what === 'lift' && p.service !== 'parcel' && p.seats ? (p.seats === 1 ? $t(K + 'seat', '1 person') : put($t(K + 'seats', '{n} people'), { n: p.seats })) : '',
    p.what === 'order' && p.items ? (p.items === 1 ? $t(K + 'item', '1 thing') : put($t(K + 'items', '{n} things'), { n: p.items })) : '', p.from && p.to ? put($t(K + 'way', 'From {a} to {b}'), { a: p.from, b: p.to }) : '',
    p.km ? put($t(K + 'km', '{n} kilometres'), { n: p.km }) : '', p.amount ? (p.offer ? put($t(K + 'offer', 'They offer {a}'), { a: money(p.amount) }) : money(p.amount)) : '',
    p.at ? put($t(K + 'at', 'At {t}'), { t: dateTime(new Date(p.at), { weekday: 'long', hour: 'numeric', minute: '2-digit' }) }) : ''].filter(Boolean).join('. ') + '.';
}
