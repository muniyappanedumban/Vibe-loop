// The times of a guest in a group (guestWindow, OFF). Only rules here, no phone.
/** null: they stay. The server takes 15 minutes to 7 days. */
export const GUEST_TIMES: [number | null, string, string][] = [[null, 'stay', 'They stay'], [60, 'h1', '1 hour'], [1440, 'd1', '1 day'], [4320, 'd3', '3 days'], [10080, 'd7', '7 days']];
/** One person after the other: each one is asked for by itself, so one who can't come doesn't stop the rest. Gives back who could not be added. */
export async function addGuests(ids: string[], minutes: number, send: (uid: string, minutes: number) => Promise<unknown>): Promise<{ left: string[]; why: string | null }> {
  const left: string[] = []; let why: string | null = null;
  for (const id of ids) try { await send(id, minutes); } catch (e: any) { left.push(id); why = why ?? e?.message ?? null; }
  return { left, why };
}
