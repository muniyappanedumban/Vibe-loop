// The file of a built site that an address asks for. Only files inside that folder; anything else gets its first page, as the app's own addresses do.
import fs from 'node:fs'; import path from 'node:path';
export function distFile(dist, url) {
  const root = path.resolve(dist), first = path.join(root, 'index.html');
  let p; try { p = path.resolve(root, '.' + path.sep + decodeURIComponent(url.split('?')[0])); if (!p.startsWith(root + path.sep) || !fs.statSync(p).isFile()) return first; } catch { return first; }
  return p;
}
