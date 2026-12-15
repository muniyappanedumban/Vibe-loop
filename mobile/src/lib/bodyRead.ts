// A good answer whose body never arrived whole (slow or cut connection, or our own time limit) used to come back as {} and count as
// success: a screen then read a list that wasn't there and closed ("Cannot read property 'filter' of undefined", Home, 15 Dec 2026).
// For a read that is now a failure like no connection, so the screen offers to try again. Writes stay as they were: the server did the work.
type Answer = { ok: boolean; headers: { get(name: string): string | null }; json(): Promise<any> };
export const readBody = (r: Answer, method: string): Promise<any> => r.json().catch((e: unknown) => {
  if (method === 'GET' && r.ok && /json/i.test(r.headers.get('content-type') ?? '') && r.headers.get('content-length') !== '0') throw e;
  return {};
});
