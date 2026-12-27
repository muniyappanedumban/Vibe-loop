// Android channels = server push categories (backend/app/push.py CATEGORY); users can tune each one in system settings too.
/** The overdue alarm and "needs help", when the server names it; an older server sends them in "account". It rings and vibrates. It isn't asked to break through Do Not Disturb: only the
 *  person can allow that for a channel, in the phone's settings, and nothing in the app claims it. Android keeps a channel's importance as it was first made, or as the person set it since. */
export const SAFETY_ALARMS = 'safety_alarms';
export const CHANNELS: { id: string; name: string; high?: boolean; alarm?: boolean; /** orders and calls that ring (shop/Ring.tsx, plugins/orderRing): its own tone */ ring?: boolean }[] = [{ id: SAFETY_ALARMS, name: 'Safety alarms', high: true, alarm: true }, { id: 'orders_ring', name: 'Orders that ring', high: true, ring: true }, { id: 'calls_ring', name: 'Calls that ring', high: true, ring: true }, { id: 'messages', name: 'Messages', high: true }, { id: 'calls', name: 'Calls', high: true },
  { id: 'social', name: 'Glow activity' }, { id: 'money', name: 'Earnings & payments' }, { id: 'location', name: 'Orbit Map' }, { id: 'account', name: 'Account & safety' }, { id: 'default', name: 'Other' }];
/** Shown without a sound: the second message of a burst, and the kinds a person made quiet (backend/app/handy_live.py hush, OFF). Made only while that part is on. */
export const QUIET = { id: 'quiet', name: 'Quiet notices' };
/** Answers the ids that were really made: the server names a channel only to a phone that reported it (POST /push/token, channels: at most 8). One that can't be made doesn't keep the others, or the registration, from happening: the alarms come first. */
export async function makeChannels(make: (id: string, c: Record<string, unknown>) => Promise<unknown>, importance: { HIGH: number; DEFAULT: number; LOW?: number }, quiet = false): Promise<string[]> {
  const made: string[] = [];
  for (const c of CHANNELS) try { await make(c.id, { name: c.name, importance: c.high ? importance.HIGH : importance.DEFAULT, lightColor: '#2541B2', ...(c.ring ? { description: c.id === 'calls_ring' ? 'A call, until it is answered or over' : 'A new order or delivery job, until somebody answers', sound: 'ring.wav', enableVibrate: true, vibrationPattern: [0, 500, 300, 500], audioAttributes: { usage: 6 } } : {}), ...(c.alarm ? { description: 'Somebody you watch over is overdue or needs help', sound: 'default', enableVibrate: true, vibrationPattern: [0, 400, 200, 400] } : {}) }); made.push(c.id); } catch { /* not reported */ }
  if (quiet && importance.LOW !== undefined) try { await make(QUIET.id, { name: QUIET.name, importance: importance.LOW, lightColor: '#2541B2', enableVibrate: false }); return [...made.slice(0, 7), QUIET.id]; } catch { /* then those notices ring as before */ }
  return made.slice(0, 8);      // a server takes 8 names at most; "Other" is last and needs no name
}
