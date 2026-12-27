// State rules for the Adworks screens (pure, tested in web/test/loadGuard.test.ts).
/** Only the newest request may write: an older answer that arrives late (the person switched campaign or filter) is dropped. */
export function latestOnly() {
  let seq = 0; let alive = true;
  return {
    next: () => ++seq,
    current: (n: number) => alive && n === seq,
    stop: () => { alive = false; },
    /** Mounted again (React StrictMode mounts, unmounts and mounts once more in development): answers count again. */
    start: () => { alive = true; },
  };
}
/** One submission at a time: a second press while the first is still running is ignored (double click, Enter + click). */
export function once() {
  let running = false;
  return async <T>(f: () => Promise<T>): Promise<{ ran: false } | { ran: true; value: T }> => {
    if (running) return { ran: false };
    running = true;
    try { return { ran: true, value: await f() }; } finally { running = false; }
  };
}

/** An older page of a list added below what is shown; a row already there (the list moved while the person read) is not shown twice. */
export function appendOlder<T extends { id: string }>(have: readonly T[], older: readonly T[]): T[] {
  if (!older.length) return [...have];
  const seen = new Set(have.map(x => x.id));
  return [...have, ...older.filter(x => !seen.has(x.id))];
}
