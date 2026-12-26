// The waiting room (features.fairQueue, OFF): what a person is told at each moment. Tested in test/engines26.test.ts; server: backend/app/fair_queue.py.
export type Room = { open: boolean; /** no room now: the sale is sold out, its time is over, or none is planned */ why?: 'sold' | 'ended' | 'none'; from: number; until: number; started: boolean; opens: number; price: number; left: number; waiting: number; atOnce: number; minutes: number; code: string | null; secret: string | null; state: 'none' | 'wait' | 'turn' | 'missed' | 'done'; turnUntil: number | null; ahead: number | null; again: number; /** the server's clock: a phone whose clock is wrong still counts right */ now?: number };
export type Say = 'soon' | 'join' | 'early' | 'mix' | 'line' | 'turn' | 'missed' | 'done' | 'over';
export function roomSay(r: Room, now: number): Say {
  if (r.state === 'done') return 'done'; if (r.state === 'turn' && (r.turnUntil ?? 0) > now) return 'turn'; if (r.left <= 0 || now >= r.until) return 'over';
  if (r.state === 'missed' || r.state === 'turn') return 'missed'; if (r.state === 'wait') return now < r.from ? 'early' : r.ahead === null ? 'mix' : 'line';
  return now < r.opens ? 'soon' : 'join';
}
