/** "Block & report": two requests that don't depend on each other. The report is sent also when the block couldn't be confirmed, and both results are said:
 *  nobody may believe someone is blocked who isn't. `account`: the person who tapped; after a switch nothing more is sent. */
export async function blockAndReport(d: { block: () => Promise<unknown>; report: () => Promise<unknown>; account: () => string | null }): Promise<{ ok: boolean; words: string }> {
  const me = d.account(); let no: any = null, noReport: any = null;
  try { await d.block(); } catch (e) { no = e ?? new Error('Couldn’t confirm the block.'); }
  if (d.account() !== me) return { ok: false, words: 'The account was changed, so this wasn’t finished. Please check and try again.' };
  try { await d.report(); } catch (e) { noReport = e ?? new Error('not sent'); }
  if (!no && !noReport) return { ok: true, words: 'Blocked & reported' };
  if (!no) return { ok: false, words: 'Blocked. The report wasn’t sent: please try again.' };
  return { ok: false, words: `${no.message ?? 'Couldn’t confirm the block.'} ${noReport ? 'The report wasn’t sent either.' : 'The report was sent.'}` };
}
