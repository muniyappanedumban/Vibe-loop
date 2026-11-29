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
  put(id: string, offset: number, body: unknown): Promise<{ status: number; received?: number; detail?: string; retryAfter?: number }>;
  complete(id: string): Promise<any>;
};
export async function uploadLoop(d: UpDeps, st: UpState, onState: (s: UpState) => void, o: { chunk: number; max: number; onProgress?: (p: number) => void; beforeChunk?: () => void }): Promise<any> {
  const size = await d.size();
  if (!size) throw new UploadError(400, 'This file is empty or no longer on your phone — please pick it again');
  if (size > o.max) throw new UploadError(413, 'Files can be up to 1 GB');
  let id = st.uploadId, received = 0;
  if (id) {
    let s: { received: number; size: number; done?: boolean } | null = null;
    try { s = await d.status(id); } catch (e: any) { if (e?.status !== 404) throw e; }
    if (s?.done) return d.complete(id);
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
    try { r = await d.put(id, received, body); }
    catch (e: any) { if (e?.status === 408) onState({ uploadId: id, received, chunk: Math.max(256 * 1024, Math.floor(chunk / 2)) }); throw e; }   // next try sends less at a time
    const before = received;
    if (r.status === 409 && typeof r.received === 'number') received = r.received;   // the server says where to resume
    else if (r.status < 200 || r.status > 299) throw new UploadError(r.status, r.detail ?? 'Upload failed', r.retryAfter);
    else received = r.received ?? received;
    stuck = received > before ? 0 : stuck + 1;
    if (stuck > 3) throw new UploadError(409, 'The upload could not continue — please try again');
    onState({ uploadId: id, received, ...(chunk < o.chunk ? { chunk } : {}) }); o.onProgress?.(received / size);
  }
  return d.complete(id);
}
