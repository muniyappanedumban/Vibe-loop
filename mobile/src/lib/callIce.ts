/** Network addresses found for a call are kept back until it is answered: somebody who never picks up learns nothing. Pure (test/callIce.test.ts). */
export function holdUntilAnswered<C>(send: (c: C) => void, answered = false) {
  let open = answered; const kept: C[] = [];
  return { add: (c: C) => { if (open) send(c); else kept.push(c); }, answered: () => { open = true; for (const c of kept.splice(0)) send(c); } };
}
/** The server says "relay" for people who hide their address in calls (features.callRelay): then the call runs only through the relay. */
export const rtcConfig = (ice: { iceServers: unknown[]; policy?: string }) => ({ iceServers: ice.iceServers, ...(ice.policy === 'relay' ? { iceTransportPolicy: 'relay' as const } : {}) });
