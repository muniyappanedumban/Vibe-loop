// R187: the screen each search result opens. Only kinds with one clear screen; sponsored lines and partnerships stay as rows (no guessed screen).
export type Target = { name: string; params: Record<string, string | number> };

const BY_ID: Record<string, string> = {
  people: 'CreatorProfile', creators: 'CreatorProfile',
  posts: 'PostDetail', flicks: 'PostDetail',
  groups: 'GroupInfo',
  jobs: 'JobDetail',
  products: 'ProductView',
  events: 'LiveRoom',
  blinks: 'Sparks',      // a story (Blink) opens in the story viewer
  items: 'ShopProduct', stores: 'ShopStorePage', orders: 'ShopOrder', helpers: 'HomeHelper',      // searchMore: the Shop and help at home
  hoods: 'TownRoom', services: 'LoopPost',
  businesses: 'CompanyPage',      // GET /companies/{id} takes the business (advertiser) id search gives
};

export const OPENS = [...Object.keys(BY_ID), 'places', 'hashtags'];

const text = (v: unknown) => (typeof v === 'string' && v.trim() ? v.trim() : null);
const num = (v: unknown) => (typeof v === 'number' && Number.isFinite(v) ? v : null);

export function resultRoute(kind: string, item: any, features: Record<string, unknown> = {}): Target | null {
  if (!item || typeof item !== 'object') return null;
  if (kind === 'offers') { const id = text(item.business?.id); return id ? { name: 'CompanyPage', params: { id } } : null; }      // an offer opens the business that made it
  if (['places', 'travel', 'food', 'stays'].includes(kind)) {      // TravelPlace asks POST /travel/spot with the place's name and position
    const name = text(item.name), lat = num(item.lat), lng = num(item.lng);
    return name && lat !== null && lng !== null ? { name: 'TravelPlace', params: { name, lat, lng, side: 'glow' } } : null;      // search is Glow's
  }
  if (kind === 'hashtags') {    // the topic page is GET /topics/{tag}, only while features.topicPages is on
    const tag = text(String(item.tag ?? '').replace(/^#/, ''));
    return tag && features.topicPages === true ? { name: 'TopicPage', params: { tag } } : null;
  }
  const name = BY_ID[kind]; const id = text(item.id);
  return name && id ? { name, params: { id } } : null;
}
