// Something of mine as a card in a chat (chatThings, OFF; server chat_things.py). Plain rules only: which page a card opens, and its state in words.
export type ThingKind = 'booking' | 'order' | 'ride' | 'ticket' | 'event' | 'offer' | 'parcel';
export type Thing = { kind: ThingKind; id?: string; title: string; line?: string; at?: number; until?: number; state?: string; people?: number; parts?: { store: string; state: string }[]; store?: string | null; hood?: string; over?: boolean; text?: string; mine?: boolean; home?: boolean; gone?: boolean };
export const isThing = (r: any): r is Thing => !!r && typeof r === 'object' && r.type === 'thing' && ['booking', 'order', 'ride', 'ticket', 'event', 'offer', 'parcel'].includes(r.kind);

/** Where a tap leads: my own thing opens itself; for the others only what they may open anyway (the store, the Hood's events). null: nothing to open. */
export function thingPage(t: Thing): { name: string; params: Record<string, string> } | null {
  if (t.gone) return null;
  if (t.kind === 'event') return t.hood ? { name: 'HoodEvents', params: { id: t.hood } } : null;
  if (t.kind === 'offer') return t.store ? { name: 'ShopStorePage', params: { id: t.store, door: 'chat' } } : null;
  if (t.mine && t.id) { if (t.kind === 'booking') return { name: t.home ? 'HomeBooking' : 'ShopBookings', params: { id: t.id } }; if (t.kind === 'order') return { name: 'ShopOrder', params: { id: t.id } }; if (t.kind === 'parcel') return { name: 'ShopParcel', params: { id: t.id } }; if (t.kind === 'ride') return { name: 'LiftOrder', params: { id: t.id } }; return { name: 'TripTickets', params: {} }; }
  return t.kind === 'booking' && t.store ? { name: 'ShopStorePage', params: { id: t.store, door: 'chat' } } : null;
}

/** The key and the English words of a state; an unknown state says nothing, it is never shown raw. */
const SAY: Record<string, Record<string, string>> = {
  booking: { asked: 'Waiting for the answer', pay: 'Waiting for the answer', yes: 'Confirmed', no: 'Not accepted', cancelled: 'Called off', came: 'Done', missed: 'Not visited' },
  order: { placed: 'Placed', accepted: 'Accepted', packed: 'Packed', picked_up: 'On the way', delivered: 'Delivered', refused: 'The store said no', cancelled: 'Called off', came_back: 'Came back' },
  ride: { asking: 'Looking for a driver', paying: 'Looking for a driver', booked: 'Confirmed', here: 'The driver is there', riding: 'On the way', done: 'Arrived', cancelled: 'Called off', ended: 'No driver found', not_there: 'Called off' },
  parcel: { booked: 'Booked', way: 'On the way', counter: 'At the counter', sent: 'Sent', got: 'Arrived', back: 'Came back', cancelled: 'Called off' },
};
export const thingState = (kind: ThingKind, state?: string): { key: string; en: string } | null => { const en = state ? SAY[kind]?.[state] : undefined; return en ? { key: 's_' + en.toLowerCase().replace(/[^a-z]+/g, '_'), en } : null; };
export const thingWords = (): Record<string, string> => Object.fromEntries(Object.entries(SAY).flatMap(([k, m]) => Object.keys(m).map(s => thingState(k as ThingKind, s)!)).map(x => [x.key, x.en]));
