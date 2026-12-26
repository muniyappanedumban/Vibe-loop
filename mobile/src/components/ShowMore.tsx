// The rest of a list that comes in parts, under its first part: the later lines and a "Show more" button, until the list ends (lib/nextPart).
import React, { useEffect, useRef, useState } from 'react';
import { Text, View } from 'react-native';
import { T, vsp } from '../theme/tokens';
import { call } from '../lib/api';
import { t as $t } from '../lib/config';
import { nextPart, onlyNew } from '../lib/nextPart';
import { Btn } from './UI';
type Later = { path: string; answer: any };
/** The later parts of the list whose first answer is `first`, asked from `path`. Another address starts again; the same list loaded again (a line was changed) keeps its later parts and loads them again too, so nobody is thrown back to the top. */
export function useLater(path: string | null, first: any, key?: string) {
  const [later, setLater] = useState<Later[]>([]); const [busy, setBusy] = useState(false); const [err, setErr] = useState<string | null>(null);
  const now = useRef({ path, later }); if (now.current.path !== path) now.current = { path, later: [] }; else now.current.later = later;
  useEffect(() => { setLater([]); setErr(null); }, [path]);
  useEffect(() => { const old = now.current.later; if (!old.length || !path) return; let live = true;
    Promise.all(old.map(x => call<any>('GET', x.path))).then(rs => { if (live && now.current.path === path) setLater(old.map((x, i) => ({ path: x.path, answer: rs[i] }))); }).catch(() => {}); return () => { live = false; }; }, [first]);
  const last = later.length ? later[later.length - 1] : path && first ? { path, answer: first } : null; const next = last ? nextPart(last.path, last.answer, key) : null;
  const more = () => { if (!next || busy) return; setBusy(true); setErr(null);
    call<any>('GET', next).then(answer => { if (now.current.path === path) setLater(xs => (xs.some(x => x.path === next) ? xs : [...xs, { path: next, answer }])); })
      .catch(e => { if (now.current.path === path) setErr(e?.message ?? $t('app.components.ShowMore.failed', 'That did not load. Please try again.')); }).finally(() => setBusy(false)); };
  return { answers: later.map(x => x.answer), next, busy, err, more };
}
/** What stands under the last line: "Show more" until the list ends, and what went wrong. A row of its own, also inside a grid. */
export function MoreButton({ of: l, button: Button = Btn }: { of: ReturnType<typeof useLater>; button?: React.ComponentType<any> }) {
  return <>
    {l.err ? <Text accessibilityRole="alert" style={[T.small, { width: '100%', textAlign: 'center', marginTop: vsp(8) }]}>{l.err}</Text> : null}
    {l.next ? <View style={{ width: '100%', alignItems: 'center', marginVertical: vsp(12) }}><Button small kind="ghost" title={l.busy ? $t('app.components.ShowMore.loading', 'Loading…') : $t('app.components.ShowMore.more', 'Show more')} disabled={l.busy} onPress={l.more} /></View> : null}</>;
}
/** One line in a page: <MoreRows path={path} first={d} row={row} />, in the same box as the first lines. `read` takes the lines out of an answer (its `items`). */
export function MoreRows<X = any>({ path, first, row, read = r => (Array.isArray(r) ? r : r?.items ?? []), id, by, button }: { path: string | null; first: any; row: (x: X, i: number) => React.ReactNode; read?: (r: any) => X[]; id?: (x: X) => unknown; by?: string; button?: React.ComponentType<any> }) {
  const l = useLater(path, first, by); const shown = first ? read(first) : [];
  return <>{onlyNew(shown, l.answers.flatMap(read), id).map((x, i) => row(x, shown.length + i))}<MoreButton of={l} button={button} /></>;
}
