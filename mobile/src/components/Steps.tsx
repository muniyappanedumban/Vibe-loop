// A list of hundreds of people or chats: the first lines are drawn at once, the rest in parts after them, so the page opens at once and answers a touch in between.
// A part that is drawn is not drawn again for the next one. A list of up to 40 lines is drawn as before.
import React, { memo, useEffect, useMemo, useState } from 'react';
import { partsOf } from '../lib/parts';

const Part = memo(function Part({ items, row }: { items: any[]; row: (x: any) => React.ReactNode }) { return <>{items.map(x => row(x))}</>; });
export function Steps<T>({ items, row }: { items: readonly T[]; row: (x: T) => React.ReactNode }) {
  const parts = useMemo(() => partsOf(items), [items]); const [n, setN] = useState(1); const more = n < parts.length;
  useEffect(() => { if (!more) return; const t = setTimeout(() => setN(x => x + 1), n === 1 ? 350 : 60); return () => clearTimeout(t); }, [n, more]);
  return <>{parts.slice(0, n).map((p, i) => <Part key={i} items={p} row={row} />)}</>;
}
