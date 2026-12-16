// Continuous watch: the media viewer with a feed. One Drop is drawn at a time, so one clip plays at a time.
import React, { useEffect, useRef, useState } from 'react';
import { AccessibilityInfo } from 'react-native';
import { MediaViewer } from './MediaViewer';
import { at, type WPost, neighbour, wantsPage, watchItems, withResume } from '../lib/watchFeed';
import { indexOf, keyOf, postOf } from '../lib/viewerSet';
import { flushViews, viewEnd, viewStart } from '../lib/views';

export function WatchFeed<T extends WPost>({ posts, start, more, loading, failed, loadMore, abs, who, onOpen, onClose, list, onward, resumeNow }: {
  /** the list these posts come from (boostRules.ts) */ list: string;
  posts: T[]; start: { id: string; index: number }; more: boolean; loading: boolean; failed: boolean; loadMore: () => void; abs: (u: string) => string;
  who: (p: T) => { name: string; tag?: string }; onOpen: (id: string) => void; onClose: () => void;
  /** a playlist: the next video starts by itself, the last one closes */ onward?: boolean; /** opened from Continue watching: the first video goes to the place by itself */ resumeNow?: boolean;
}) {
  const [id, setId] = useState(start.id); const before = useRef(posts); const i = at(posts, id); const p = posts[i]; if (p) before.current = posts;
  const up = neighbour(before.current, posts, id, 1), down = neighbour(before.current, posts, id, -1);
  const empty = useRef(0); const size = useRef(posts.length); const was = useRef(loading);
  if (posts.length !== size.current) { size.current = posts.length; empty.current = 0; }
  const ask = wantsPage(posts, id, { more, loading, failed, empty: empty.current });
  useEffect(() => { if (was.current && !loading) empty.current++; was.current = loading; if (wantsPage(posts, id, { more, loading, failed, empty: empty.current })) loadMore(); }, [id, posts.length, loading, ask]);
  useEffect(() => { if (!p) return; viewStart(id, 'feed', list); return () => viewEnd(id); }, [id, !p]);
  useEffect(() => () => { flushViews(); }, []);
  const move = (to: string | null) => { if (!to) return AccessibilityInfo.announceForAccessibility?.('That’s all for now'); empty.current = 0; setId(to); };
  const items = withResume(watchItems(p, id, abs), id).map(it => (resumeNow && id === start.id ? { ...it, resumeNow: true } : it)); const first = id === start.id ? keyOf(id, start.index) : keyOf(id, 0);
  return <MediaViewer onClose={onClose} source={{ items, set: id, onEnd: onward ? () => (up ? move(up) : onClose()) : undefined, currentKey: indexOf(items, first) >= 0 ? first : keyOf(id, 0), who: p ? who(p) : undefined,
    vertical: { up: () => move(up), down: () => move(down), hasUp: !!up, hasDown: !!down }, actions: p ? it => onOpen(postOf(it.key)) : undefined }} />;
}
