// Banners, links to other stores and the brand check: every address of the server in one place (shop_banners.py, shop_links.py, shop_brands.py).
import { Platform } from 'react-native';
import { call } from '../lib/api';
import type { Booking, FreePlace, Page, Place, Unit, Level } from './bannerRules';

const e = encodeURIComponent; const at = (id: string, p = '') => `/shop/stores/${e(id)}${p}`;
export type Choice = { news: boolean; follow: boolean; picked: boolean; moving: boolean; video: boolean; hidden: { id: string; name: string }[] };
export type Creative = { title: string; text: string; button: string; media: string; tone: string; moving: boolean; opens: 'store' | 'product'; productId: string | null };
export type Found = { name?: string | null; about?: string | null; price?: number | null; brand?: string | null; barcode?: string | null; soldOut?: boolean | null };
export type Looked = { what: 'product' | 'store'; url: string; store: { name: string; host: string }; found: Found | null; pictures: number; mayUsePictures: boolean; why: string | null; same: { id: string; name: string; store: string; mine: boolean; price: number | null }[] };
export type LinkLine = { id: string; name: string; picture: string | null; host: string; url: string; state: string; says: string; price: number | null; was: number | null; hidden: boolean; at: number | null };
export type BrandLine = { brand: string; as: 'own' | 'seller'; state: 'waiting' | 'yes' | 'no'; why: string | null; papers: number; at: number };
export const ban = {
  shown: (page: Page, o: { kind?: string | null; q?: string; pin?: string | null; hood?: string | null; device: string; deviceId: string }) => call<{ places: Place[] }>('GET', `/shop/banners?page=${page}&platform=${Platform.OS}&device=${o.device}&deviceId=${e(o.deviceId)}${o.kind ? `&kind=${e(o.kind)}` : ''}${o.q?.trim() ? `&q=${e(o.q.trim())}` : ''}${o.pin ? `&pin=${o.pin}` : ''}${o.hood ? `&hood=${e(o.hood)}` : ''}`),
  me: () => call<Choice>('GET', '/shop/banners/me'),
  setMe: (b: Partial<Omit<Choice, 'hidden'>> & { hide?: string; show?: string }) => call<Choice>('PUT', '/shop/banners/me', b),
  places: (id: string, o: { area: string; start: string; unit: Unit; package?: string | null; kind?: string | null; words?: string; video?: boolean }) => call<{ area: string; from: number; until: number; items: FreePlace[] }>('GET', at(id, `/banners/places?area=${e(o.area)}&start=${o.start}&unit=${o.unit}${o.package ? `&package=${e(o.package)}` : ''}${o.kind ? `&kind=${e(o.kind)}` : ''}${o.words?.trim() ? `&words=${e(o.words.trim())}` : ''}${o.video ? '&video=1' : ''}`)),
  book: (id: string, b: { slot: string; area: string; start: string; unit: Unit; count: number; package?: string | null; kind: string | null; words: string[]; creative: Creative; key: string }) => call<Booking>('POST', at(id, '/banners'), b),
  mine: (id: string) => call<{ items: Booking[]; ordersDays: number }>('GET', at(id, '/banners')),
  level: (id: string) => call<Level>('GET', at(id, '/level')),
  pay: (id: string, bid: string) => call<{ payUrl: string; orderId: string; testMode: boolean }>('POST', at(id, `/banners/${e(bid)}/pay`), {}),
  stop: (id: string, bid: string) => call<Booking>('POST', at(id, `/banners/${e(bid)}/stop`), {}),
  cancel: (id: string, bid: string) => call<Booking>('POST', at(id, `/banners/${e(bid)}/cancel`), {}),
  change: (id: string, bid: string, c: Creative) => call<Booking>('PUT', at(id, `/banners/${e(bid)}/creative`), c),
  reportPath: (id: string, format: 'pdf' | 'csv' | 'xlsx') => at(id, `/banners/report?format=${format}`),
  look: (id: string, url: string) => call<Looked>('POST', at(id, '/links/look'), { url, what: 'product' }, 60000),
  pictures: (id: string, url: string) => call<{ pictures: string[] }>('POST', at(id, '/links/pictures'), { url }, 60000),
  askStore: (id: string, url: string) => call('POST', at(id, '/links/ask'), { url }),
  links: (id: string) => call<{ items: LinkLine[]; care: number; everyH: number }>('GET', at(id, '/links')),
  check: (id: string, pid: string) => call<LinkLine>('POST', at(id, `/links/${e(pid)}/check`), {}, 60000),
  brands: (id: string) => call<{ items: BrandLine[] }>('GET', at(id, '/brands')),
  sendBrand: (id: string, b: { brand: string; as: 'own' | 'seller'; papers: string[] }) => call<BrandLine>('POST', at(id, '/brands'), b),
};
