// The resumable upload loop, with the device and network injected so it can be tested without a phone (test/uploadLoop.test.ts).
// Rule: the size is MEASURED from the file being sent, never taken from the picker. A picker can report the original's size while
// handing over a smaller re-compressed copy; the loop then ran past the end of the file and the server refused an empty chunk.
export type UpState = { uploadId?: string; received?: number; chunk?: number };   // chunk: smaller after a timeout on a slow network
export class UploadError extends Error { status: number; retryAfter?: number; constructor(status: number, m: string, retryAfter?: number) { super(m); this.status = status; this.retryAfter = retryAfter; } }
export type UpDeps = {
  size(): Promise<number>;
  read(offset: number, len: number): Promise<{ body: unknown; bytes: number }>;
  create(size: number): Promise<{ uploadId: string; received?: number }>;
  status(id: string): Promise<{ received: number; size: number; done?: boolean }>;   // throws {status: 404} when the session is gone
  put(id: string, offset: number, body: unknown, sha256?: string): Promise<{ status: number; received?: number; detail?: string; retryAfter?: number }>;
  complete(id: string): Promise<any>;
  hash?(body: unknown): Promise<string | undefined>;   // R96: hex SHA-256 of one chunk, sent as X-Chunk-SHA256 when the device can compute it
};
/** R96: the per-file maximum. limits.uploadMaxBytes above 0 wins (admin, can be above 4 GB); else uploadMaxMB; else the 1 GB default. */
export const DEFAULT_MAX_UPLOAD = 1024 * 1024 * 1024;
export function uploadMax(limits?: { uploadMaxBytes?: number; uploadMaxMB?: number } | null): number {
  const b = Number(limits?.uploadMaxBytes ?? 0); if (Number.isFinite(b) && b > 0) return Math.floor(b);
  const mb = Number(limits?.uploadMaxMB ?? 0); if (Number.isFinite(mb) && mb > 0) return Math.floor(mb * 1024 * 1024);
  return DEFAULT_MAX_UPLOAD;
}
export function sizeLabel(n: number): string {
  const u: [number, string][] = [[1024 ** 4, 'TB'], [1024 ** 3, 'GB'], [1024 ** 2, 'MB']];
  for (const [d, l] of u) if (n >= d) { const v = n / d; return `${Number.isInteger(v) ? v : v.toFixed(1)} ${l}`; }
  return `${Math.max(1, Math.round(n / 1024))} KB`;
}
export async function uploadLoop(d: UpDeps, st: UpState, onState: (s: UpState) => void, o: { chunk: number; max: number; onProgress?: (p: number) => void; beforeChunk?: () => void }): Promise<any> {
  const size = await d.size();
  if (!size) throw new UploadError(400, 'This file is empty or no longer on your phone — please pick it again');
  if (size > o.max) throw new UploadError(413, `This file is ${sizeLabel(size)}. Files can be up to ${sizeLabel(o.max)}`);   // refuse before anything is sent
  let id = st.uploadId, received = 0;
  if (id) {
    let s: { received: number; size: number; done?: boolean } | null = null;
    try { s = await d.status(id); } catch (e: any) { if (e?.status !== 404) throw e; }
    if (s?.done) return finish(d, id, onState);
    if (s && s.size === size && s.received <= size) received = s.received;   // same file: carry on
    else { id = undefined; onState({}); }                                    // gone, or opened with the wrong size: start again
  }
  if (!id) { const r = await d.create(size); id = r.uploadId; received = r.received ?? 0; onState({ uploadId: id, received }); }
  let stuck = 0; const chunk = Math.min(st.chunk ?? o.chunk, o.chunk);
  while (received < size) {
    o.beforeChunk?.();   // throws when the person paused it; what the server has stays there
    const { body, bytes } = await d.read(received, Math.min(chunk, size - received));
    if (!bytes) { onState({}); throw new UploadError(400, 'This file changed while it was uploading — please try again'); }
    let r: Awaited<ReturnType<UpDeps['put']>>;
    try { const sha = d.hash ? await d.hash(body).catch(() => undefined) : undefined; r = await d.put(id, received, body, sha); }
    catch (e: any) { if (e?.status === 408) onState({ uploadId: id, received, chunk: Math.max(256 * 1024, Math.floor(chunk / 2)) }); throw e; }   // next try sends less at a time
    const before = received;
    if ((r.status === 409 || r.status === 422) && typeof r.received === 'number') received = r.received;   // wrong offset / chunk checksum mismatch (R96): resend from where the server is
    else if (r.status < 200 || r.status > 299) throw new UploadError(r.status, r.detail ?? 'Upload failed', r.retryAfter);
    else received = r.received ?? received;
    stuck = received > before ? 0 : stuck + 1;
    if (stuck > 3) throw new UploadError(409, 'The upload could not continue — please try again');
    onState({ uploadId: id, received, ...(chunk < o.chunk ? { chunk } : {}) }); o.onProgress?.(received / size);
  }
  return finish(d, id, onState);
}

// R96: at completion 413 (an admin lowered the maximum meanwhile) or 400 (stored size differs) means start again: forget the session.
async function finish(d: UpDeps, id: string, onState: (s: UpState) => void) {
  try { return await d.complete(id); }
  catch (e: any) { if (e?.status === 413 || e?.status === 400) onState({}); throw e; }
}

/** R96: the admin's direct photo/video maxima in MB (server bounds 50 / 200; defaults 5 / 50). Pure, for tests. */
export function mediaLimitsMB(limits?: { photoUploadMaxMB?: number; videoUploadMaxMB?: number } | null): { photo: number; video: number } {
  const pick = (v: unknown, def: number, cap: number) => { const n = Number(v); return Number.isFinite(n) && n > 0 ? Math.min(Math.floor(n), cap) : def; };
  return { photo: pick(limits?.photoUploadMaxMB, 5, 50), video: pick(limits?.videoUploadMaxMB, 50, 200) };
}
