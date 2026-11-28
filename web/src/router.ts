import { useEffect, useState } from 'react';
/** Hash routes (#/campaigns/abc): the server only ever serves the /ads/ shell, so private paths never reach a cache or crawler. */
export const go = (path: string) => { location.hash = path; };
export function useRoute() {
  const read = () => (location.hash.replace(/^#/, '') || '/').split('?')[0];
  const [r, setR] = useState(read);
  useEffect(() => { const f = () => { setR(read()); window.scrollTo(0, 0); }; addEventListener('hashchange', f); return () => removeEventListener('hashchange', f); }, []);
  return r;
}
