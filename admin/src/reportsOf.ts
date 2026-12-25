/** Which reports of the server are on the open page (ReportFiles.tsx). */
export type Report = { name: string; title: string; page: string };

/** The page's own addresses → the reports in them, each with its filters. A page address with {id} (one creator, one Shop desk) gives that id too. */
export function reportsOf(paths: string[], all: Report[]): (Report & { q: string })[] {
  return all.flatMap(r => {
    const [head, one] = r.page.split('{id}'); const id = (p: string) => p.split('?')[0].slice(head.length);
    const p = paths.find(x => one === undefined ? x.split('?')[0] === head : x.startsWith(head) && !!id(x) && !id(x).includes('/'));
    return p ? [{ ...r, q: [one === undefined ? '' : `id=${id(p)}`, p.split('?')[1] ?? ''].filter(Boolean).join('&') }] : [];
  });
}
