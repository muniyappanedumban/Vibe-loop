// A step of a delivery that couldn't be sent (driverKeep, OFF): it stays in memory and is sent again until the server answers. Nothing is written to the phone, because a delivery code can be in it.
export type Kept = { job: string; body: object; tries: number };
/** Only "no connection" is worth another try. When the server said no, the driver has to read why. */
export const waits = (e: any): boolean => e?.status === 0 || (e?.status === undefined && e instanceof TypeError);
/** 3, 6, 12, 24, then every 30 seconds. */
export const pause = (tries: number): number => Math.min(30, 3 * 2 ** Math.max(0, Math.min(tries, 10))) * 1000;
/** With a code or cash in it the server has to agree first: the driver stays until it was sent. */
export const stay = (body: any): boolean => body?.to === 'delivered' || body?.code !== undefined || body?.cashPaise !== undefined;
