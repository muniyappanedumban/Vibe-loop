// A game while an order is on its way: what the strip above the game says.
import type { Order, OrderPart } from './types';
const ON = ['placed', 'accepted', 'packed', 'picked_up'];
/** The part to show: the one closest to the door. null = nothing is on its way any more. */
export function waitingPart(o: Pick<Order, 'parts'> | null): OrderPart | null { const l = (o?.parts ?? []).filter(p => ON.includes(p.state)); return l.sort((a, b) => ON.indexOf(b.state) - ON.indexOf(a.state))[0] ?? null; }
/** How often the order is looked at, in ms: closer to the door, more often. */
export const lookEvery = (p: OrderPart | null): number => (p?.state === 'picked_up' ? 10_000 : 20_000);
