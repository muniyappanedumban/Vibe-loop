import nacl from 'tweetnacl';
// Row 427 key-change warning: trust-on-first-use pins (pure, tested; used by e2ee.ts deviceKeys).
/** New keys not pinned before; `changed` only when someone was already pinned (the very first key is trusted silently). */
export function pinDiff(pins: string[], keys: string[]): { fresh: string[]; changed: boolean } {
  const fresh = keys.filter(k => !pins.includes(k));
  return { fresh, changed: pins.length > 0 && fresh.length > 0 };
}
export const keyChangedWarning = (name: string) => `${name}’s security key changed — compare fingerprints in Hush settings`;

// R23 step 4 (design + vibeloop5 review add. 1): in a sealed GROUP every device change of a member is a visible system line, so a
// device the server (or staff) adds can never join silently. First sight of a member is trusted quietly (TOFU), as above.
export type DeviceMap = Record<string, string[]>;   // member id -> device ids
/** System lines for what changed between two snapshots of the group's members' devices. Sorted, stable, no duplicates. */
export function groupDeviceLines(before: DeviceMap, now: DeviceMap, nameOf: (id: string) => string): string[] {
  const out: string[] = [];
  for (const id of Object.keys(now).sort()) {
    const was = before[id]; if (!was) continue;                     // first time we see this member: trusted quietly
    const added = now[id].filter(d => !was.includes(d)).length, gone = was.filter(d => !now[id].includes(d)).length;
    if (added) out.push(`${nameOf(id)} added ${added === 1 ? 'a new device' : `${added} new devices`}`);
    if (gone) out.push(`${nameOf(id)} removed ${gone === 1 ? 'a device' : `${gone} devices`}`);
  }
  return out;
}
/** Receive side (closes R22's open half): a message from a device of the sender this person hasn't approved yet. */
export const unverifiedSenderNote = (name: string) => `Sent from a device of ${name} you haven't checked yet — compare safety numbers in Hush settings`;
/** R162: a v2 message whose key wasn't known on this phone. "first": nothing to compare with yet; "changed": a new device or a new key. */
export const keyStateNote = (name: string, st: 'first' | 'changed') => st === 'first'
  ? `First message from this device of ${name} on this phone — compare safety numbers to be sure`
  : `${name}'s security code changed — a new phone, or somebody else: compare safety numbers`;
/** R162 safety number of one pair of device keys: the same on both phones, whichever side computes it. 12 groups of 5 digits. */
export const pairDigits = (a: string, b: string) => {
  const h = nacl.hash(new TextEncoder().encode('vibeloop-safety-1|' + [a, b].sort().join('|'))); const g: string[] = [];
  for (let i = 0; i < 12; i++) g.push(String(((h[i * 3] << 16) | (h[i * 3 + 1] << 8) | h[i * 3 + 2]) % 100000).padStart(5, '0'));
  return g.join(' ');
};
