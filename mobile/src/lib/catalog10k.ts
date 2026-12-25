// CAT10K client side: is an entry of the catalogue on for this phone? The rule itself is lib/catalogPages.ts, the same as backend/app/catalog10k.py —
// the server stays authoritative (require_on).
import { useConfig } from './config';
import { entryOn, type OffList } from './catalogPages';

export { chain, itemId } from './catalogPages';
export const catalogOn = (iid: string, app: 'hush' | 'glow', off?: OffList) => entryOn(iid, app, off ?? (useConfig.getState().cfg as any).catalog?.off);
export function useCatalogOn(iid: string, app: 'hush' | 'glow') {
  const off = useConfig(s => (s.cfg as any).catalog?.off);
  return catalogOn(iid, app, off);
}
