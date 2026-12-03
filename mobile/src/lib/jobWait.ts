/** Waits for a job of the server. A job that is still queued (a full line, or the platform has paused its tools) is not a failure, and neither is an answer that got lost:
 *  the job is there, and is asked for again. Failed is only what the server calls failed or skipped, or a job it says isn't there. */
export type Job = { status: string; error?: string | null; [k: string]: any };
export type Waited = { state: 'done'; job: Job } | { state: 'failed'; say: string } | { state: 'waiting'; queued: boolean } | { state: 'left' };
export async function waitJob(get: () => Promise<Job>, d: { tries: number; sleep: () => Promise<void>; here: () => boolean; failed: string }): Promise<Waited> {
  let last = 'queued';
  for (let i = 0; i < d.tries; i++) {
    await d.sleep(); if (!d.here()) return { state: 'left' };
    let s: Job; try { s = await get(); } catch (e: any) { if ([401, 403, 404, 410].includes(e?.status)) return { state: 'failed', say: e.message }; continue; }
    if (!d.here()) return { state: 'left' };
    if (s.status === 'done') return { state: 'done', job: s };
    if (s.status === 'failed' || s.status === 'skipped') return { state: 'failed', say: s.error || d.failed };
    last = s.status;
  }
  return { state: 'waiting', queued: last === 'queued' };
}
export const WAITING = (queued: boolean) => (queued ? 'It’s waiting its turn on the server. Nothing is lost; check again in a while.' : 'Still working. Nothing is lost; check again in a minute.');
