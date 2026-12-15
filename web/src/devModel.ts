// The developer website (owner 15 Dec): its switch, its sections and the playground's checks. The server decides everything else.
export const devOn = (f?: Record<string, unknown> | null) => f?.bizApi === true;

/** The jump links at the top of #/developers. */
export function devSections(f?: Record<string, unknown> | null): [string, string][] {
  return [['dev-overview', 'Overview'], ['dev-keys', 'Keys and templates'], ['dev-try', 'Try it'], ['dev-webhooks', 'Webhooks'], ['dev-logs', 'Logs'], ['dev-more', 'Inbox, billing, team']]
    .filter(([id]) => id !== 'dev-try' || f?.bizApiSandbox === true) as [string, string][];
}

/** The first thing wrong with a test request, or null. Live keys are refused here, so the playground never bills. */
export function tryProblem(key: string, to: string, text: string): string | null {
  const k = key.trim();
  if (!k) return 'Paste a key.';
  if (k.startsWith('lvb_live_')) return 'Use a test key here. Live keys send real, billed messages.';
  if (!k.startsWith('lvb_test_')) return 'A test key starts with lvb_test_.';
  if (!to.trim()) return 'Write the customer ID.';
  if (text.trim().length < 1) return 'Write the message.';
  return null;
}
