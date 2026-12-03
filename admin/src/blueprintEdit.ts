// Changes to a screen's list of blocks (pages/BlueprintEditor.tsx, test/blueprintEdit.test.ts). Nothing here changes what it is given.
export type Block = { id: string; component: string; props?: Record<string, unknown>; visible?: boolean };
/** A new id the server accepts (a-z 0-9 _ -, at most 32) that no other block has. */
export function freeId(blocks: Block[], component: string): string { const base = component.toLowerCase().replace(/[^a-z0-9]/g, '').slice(0, 24) || 'block'; let n = 1, id = base; while (blocks.some(b => b.id === id)) id = `${base}-${++n}`; return id; }
export const add = (blocks: Block[], component: string): Block[] => [...blocks, { id: freeId(blocks, component), component, props: {} }];
export const move = (blocks: Block[], i: number, by: number): Block[] => { const j = i + by; if (j < 0 || j >= blocks.length) return blocks; const x = [...blocks]; [x[i], x[j]] = [x[j], x[i]]; return x; };
export const copy = (blocks: Block[], i: number): Block[] => [...blocks.slice(0, i + 1), { ...structuredClone(blocks[i]), id: freeId(blocks, blocks[i].component) }, ...blocks.slice(i + 1)];
export const remove = (blocks: Block[], i: number): Block[] => blocks.filter((_, k) => k !== i);
export const show = (blocks: Block[], i: number, on: boolean): Block[] => blocks.map((b, k) => (k === i ? { ...b, visible: on } : b));
/** undefined takes the property out: the app then uses its own. */
export const setProp = (blocks: Block[], i: number, key: string, v: unknown): Block[] => blocks.map((b, k) => { if (k !== i) return b; const props = { ...b.props }; if (v === undefined) delete props[key]; else props[key] = v; return { ...b, props }; });
export const words = (s: string) => { const t = s.replace(/([A-Z])/g, ' $1').toLowerCase(); return t.charAt(0).toUpperCase() + t.slice(1); };
export type Field = { type: string; required: boolean; extra: unknown };
export type Parts = Record<string, { glowOnly: boolean; props: Record<string, Field> }>;
const obj = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v);
/** The layout text as blocks, or null when the editor can't show it safely. Then the text box is the only way to change it. */
export function readLayout(spec: string, parts: Parts): { doc: Record<string, unknown>; blocks: Block[] } | null {
  let doc: unknown; try { doc = JSON.parse(spec); } catch { return null; }
  if (!obj(doc)) return null;
  const list = doc.sections === undefined ? [] : doc.sections; if (!Array.isArray(list)) return null;
  const ids = new Set<string>();
  for (const b of list) {
    if (!obj(b) || typeof b.id !== 'string' || !b.id || ids.has(b.id) || typeof b.component !== 'string' || !b.component || (b.props !== undefined && !obj(b.props))) return null;
    ids.add(b.id);
    for (const [k, f] of Object.entries((Object.hasOwn(parts, b.component) ? parts[b.component] : undefined)?.props ?? {})) {
      const v = (b.props as Record<string, unknown> | undefined)?.[k]; if (v === undefined) continue;
      if (f.type === 'labels' && !(Array.isArray(v) && v.every(x => typeof x === 'string'))) return null;
      if (f.type === 'buttons' && !(Array.isArray(v) && v.every(x => obj(x) && typeof x.label === 'string' && (x.action === undefined || obj(x.action))))) return null;
      if (f.type === 'action' && !obj(v)) return null;
    }
  }
  return { doc, blocks: list as Block[] };
}
