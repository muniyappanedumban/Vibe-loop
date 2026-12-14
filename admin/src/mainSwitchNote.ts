export type MainSwitch = { key: string; label: string; on: boolean; offMeans: string; store: string; address: string | null; needsAddress: boolean; heldOff: boolean };

/** The line under a switch's name: what is true now, in plain words. */
export function switchNote(s: MainSwitch): string {
  if (s.on) return s.address ? `On at ${s.address}` : 'On';
  if (s.needsAddress) return 'Off. Add its address under Websites before it can be turned on.';
  if (s.heldOff) return 'Set to on here, but another switch it depends on is off, so people do not see it.';
  return `Off. ${s.offMeans}`;
}
