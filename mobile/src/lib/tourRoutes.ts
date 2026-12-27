// The modules that have a tour (backend/app/app_tours.py DEFAULT) and which screens belong to each, by route name.
export const TOUR_MODULES = ['glow', 'hush', 'raji', 'map', 'shop', 'ads', 'wallet', 'travel', 'business', 'studio', 'lift', 'parcel', 'food', 'quickstore', 'homeservices', 'videos', 'blinks', 'games', 'pets', 'party', 'safety', 'settings'] as const;
/** Which module a screen belongs to, by its route name: the tour shows on the first visit to any of its screens. */
const BY_ROUTE: [RegExp, string][] = [[/^Lift/, 'lift'], [/^Parcel/, 'parcel'], [/^(Food|DineIn)/, 'food'], [/^Quick/, 'quickstore'], [/^(HomeServ|Helpers?|Cooks?|TourGuide)/, 'homeservices'],
  [/^(Videos|Flick|TrialVideos)/, 'videos'], [/^(Blink|PlaceBlinks)/, 'blinks'], [/^Game/, 'games'], [/^Pet/, 'pets'], [/^(Party|WatchParty|Event)/, 'party'], [/^Studio/, 'studio'],
  [/^(VibeMap|CityMap|Map)/, 'map'], [/^(Safety|HelpNow|Sos)/, 'safety'], [/^Settings/, 'settings'], [/^(Social|Feed|Home)$/, 'glow'], [/^(Chats|HushChats)$/, 'hush'], [/^Rji/, 'raji'],
  [/^Shop/, 'shop'], [/^Wallet/, 'wallet'], [/^Travel/, 'travel'], [/^Ads/, 'ads'], [/^Business/, 'business']];
/** A game or a call that is running: nothing is laid over it, no tour and no RAJI button (a live game goes on under it). */
export const runs = (name?: string | null): boolean => /^(Game(?!sHub$|Console$)|ChatGameRoom$|Call$|GroupCall$)/.test(name ?? '');
export const moduleOfRoute = (name: string | null | undefined): string | null => (name && !runs(name) ? BY_ROUTE.find(([r]) => r.test(name))?.[1] ?? null : null);
/** Food and Quick store live inside Shop's store pages: the store's kind says which tour fits. */
export const moduleOfStore = (kind: string | null | undefined): 'food' | 'quickstore' | null =>
  /food|restaurant|cafe|bakery|kitchen|hotel|dhaba|sweet/i.test(kind ?? '') ? 'food' : /grocer|kirana|super|mart|daily|provision|vegetable|fruit|dairy|pharma|medical/i.test(kind ?? '') ? 'quickstore' : null;
