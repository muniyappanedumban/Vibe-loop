import { createElement, type ComponentType } from 'react';

/** A page component fetched on first use (one file per page), in place of React.lazy: once its file is here it renders at once, also in
 *  tests and in the prerender after preloadLater(). A render before that suspends (the nearest Suspense shows its fallback). */
type Loader<M> = () => Promise<M>;
const files = new Map<Loader<unknown>, Promise<unknown>>();
const loaded = new Map<Loader<unknown>, unknown>();
const all: Loader<unknown>[] = [];

function fetchOnce<M>(load: Loader<M>): Promise<M> {
  let p = files.get(load as Loader<unknown>) as Promise<M> | undefined;
  if (!p) { p = load().then(m => { loaded.set(load as Loader<unknown>, m); return m; }, e => { files.delete(load as Loader<unknown>); throw e; }); files.set(load as Loader<unknown>, p); all.push(load as Loader<unknown>); }
  return p;
}

export function later<M, P extends object>(load: Loader<M>, pick: (m: M) => ComponentType<P>): ComponentType<P> {
  if (!all.includes(load as Loader<unknown>)) all.push(load as Loader<unknown>);
  const Later = (props: P) => {
    const m = loaded.get(load as Loader<unknown>) as M | undefined;
    if (m === undefined) throw fetchOnce(load);
    return createElement(pick(m), props);
  };
  Later.displayName = 'Later';
  return Later;
}

/** Fetches every page registered so far; after it, each renders synchronously. */
export const preloadLater = (): Promise<void> => Promise.all(all.map(l => fetchOnce(l))).then(() => undefined);
