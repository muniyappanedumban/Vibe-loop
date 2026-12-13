// Saving settings sends a whole layer, so a page with an older copy would undo what others saved since. The server gives every layer a tag
// (GET /admin/config/layers: tags) and refuses a save made from an older one (?was=, 409 settings_changed). The tag travels with the copy:
// {...layer} takes a symbol along, and JSON leaves it out. A copy without one was made when there was no such layer: "none". Pure; test/settingsTag.test.ts.
const TAG = Symbol('settings tag');
type Layers = { layers?: Record<string, object>; tags?: Record<string, string> };
let tagged = false;      // an older server sends no tags: saves go out as before

/** Every answer passes here: the settings layers get their tags. */
export function keepTags(path: string, data: unknown): void {
  if (path !== '/admin/config/layers') return;
  const d = (data ?? {}) as Layers; tagged = !!d.tags;
  for (const [k, l] of Object.entries(d.layers ?? {})) if (d.tags?.[k]) (l as Record<symbol, string>)[TAG] = d.tags[k];
}
/** "?was=…" for a delete or a rollback of this layer, which have no body to carry the tag. */
export const was = (copy: object | null | undefined): string => (tagged ? `?was=${encodeURIComponent((copy as Record<symbol, string> | null | undefined)?.[TAG] ?? 'none')}` : '');
/** An edited copy that went through JSON, with the tag of the layer it came from. */
export const tagLike = <T extends object>(edited: T, from: object | null | undefined): T => {
  const t = (from as Record<symbol, string> | null | undefined)?.[TAG]; return t ? { ...edited, [TAG]: t } : edited;
};
/** The address a request really goes to: saving a layer says which copy it was made from. */
export const withWas = (path: string, method: string | undefined, body: unknown): string =>
  method === 'PUT' && /^\/admin\/config\/[^/?]+$/.test(path) && body && typeof body === 'object' ? path + was(body) : path;
export const CHANGED = 'Someone else changed these settings, so nothing was saved. The newest ones are loaded now. Check your change and save again.';
/** A layer read from somewhere else than the layers list (one person's layer) with the tag the server sent for it. */
export const withTag = <T extends object>(copy: T, tag: string): T => { tagged = true; return { ...copy, [TAG]: tag }; };
