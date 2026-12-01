/** Holds the microphone for one screen. Leaving while it is still being taken gives it straight back (test/micHold.test.ts). */
export function micHold(d: { begin(): Promise<void>; end(): Promise<unknown> }) {
  let held = false, gone = false, taking = false;
  const release = () => { if (held) { held = false; d.end()?.catch?.(() => {}); } };
  return {
    /** true: the mic is ours. false: the screen was left meanwhile, or another start is already running; don't record. */
    take: async (): Promise<boolean> => {
      if (gone || taking || held) return false; taking = true;
      try { await d.begin(); held = true; if (gone) { release(); return false; } return true; } finally { taking = false; }
    },
    release,
    enter: () => { gone = false; },
    leave: () => { gone = true; release(); },
    left: () => gone,
  };
}
