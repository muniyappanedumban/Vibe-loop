/** A request address built from a missing id: "/shop/orders/" (the server then answers with the list), "/x/undefined", "/x/null", "//". */
export function badPath(path: string): boolean {
  const p = String(path).split('?')[0];
  if (p === '/' || p === '') return false;
  if (p.length > 1 && p.endsWith('/')) return true;
  return p.split('/').slice(1).some(seg => seg === '' || seg === 'undefined' || seg === 'null' || seg === 'NaN');
}
