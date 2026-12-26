// Big files of the outbox only on Wi-Fi (features.bigOnWifi, OFF; owner 27 Dec, newest pattern). The person's own choice, kept on this phone. Messages always go at once. Pure (tested).
export const BIG = 5 * 1024 * 1024;      // one piece of an upload: what fits in it is not worth waiting for
export type Waits = { kind: string; file?: { size?: number } };
export const waitsWifi = (it: Waits, on: boolean, wanted: boolean, net: string | null | undefined): boolean => on && wanted && it.kind !== 'msg' && (it.file?.size ?? 0) > BIG && net === 'cellular';
