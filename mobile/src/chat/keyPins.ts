// Row 427 key-change warning: trust-on-first-use pins (pure, tested; used by e2ee.ts deviceKeys).
/** New keys not pinned before; `changed` only when someone was already pinned (the very first key is trusted silently). */
export function pinDiff(pins: string[], keys: string[]): { fresh: string[]; changed: boolean } {
  const fresh = keys.filter(k => !pins.includes(k));
  return { fresh, changed: pins.length > 0 && fresh.length > 0 };
}
export const keyChangedWarning = (name: string) => `${name}’s security key changed — compare fingerprints in Hush settings`;
