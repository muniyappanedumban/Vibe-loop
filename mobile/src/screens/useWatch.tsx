// Continuous watch on screens other than Home: Nearby (its own list) and the Drop page (that Drop, then the existing Flicks feed).
import React, { useEffect, useRef, useState } from 'react';
import { creator, useSocial, type Post } from '../store/useSocial';
import { useViewerOn } from '../components/MediaViewer';
import { videoPost } from '../lib/viewerSet';
import { WatchFeed } from '../components/WatchFeed';
import { forgetBoosts, rememberBoosts } from '../lib/boostSeen';
import { call, online } from '../lib/api';
import { uid } from '../lib/util';
import { mediaUri } from '../lib/mediaUri';
import { feedList } from '../lib/postActions';
import { useRemoved } from '../lib/flash';
import { hide, watchList, type Hidden } from '../lib/watchFeed';

export function useWatch(navigation: any, o: { list: Post[]; more: boolean; loading: boolean; failed: boolean; loadMore: () => void; keep?: string; name?: string }) {
  const on = useViewerOn(); const blocked = useSocial(s => s.blocked); const posts = useSocial(s => s.posts); const removed = useRemoved(x => x.map);
  const [at, setAt] = useState<{ id: string; index: number; video?: boolean } | null>(null); const [hidden, setHidden] = useState<Hidden>({ posts: [], authors: [] });
  useEffect(() => navigation?.addListener?.('blur', () => setAt(null)), [navigation]);   // never above another screen
  const stream = at ? watchList(feedList(o.list, posts, removed, blocked), hidden, x => mediaUri(x)!) : [];
  return {
    open: !!at, onWatch: (p: Post, index: number) => { if (on || videoPost(p)) setAt({ id: p.id, index, video: videoPost(p) }); else navigation.navigate('PostDetail', { id: p.id }); }, /* a video opens the player at once (owner 29 Dec); a photo follows the viewer switch as before */ onHide: (p: Post, r: string | null) => setHidden(h => hide(h, p, r)),
    view: at && (on || at.video) ? <WatchFeed list={o.name ?? 'other'} posts={stream} start={at} more={o.more} loading={o.loading} failed={o.failed} loadMore={o.loadMore} abs={x => mediaUri(x)!}
      who={p => ({ name: creator(p.by, p.authors).name, tag: (p as any).boosted ? (p as any).boostLabel ?? 'Boosted' : undefined })} onClose={() => setAt(null)} onOpen={id => { setAt(null); if (id !== o.keep) navigation.navigate('PostDetail', { id }); }} /> : null,
  };
}
/** The Drop page's stream: this Drop first, then the Flicks feed as the server ranks and filters it. Nothing is asked for until it is opened. */
export function useDropWatch(navigation: any, p: Post | null) {
  const [f, setF] = useState<{ items: Post[]; next: string | null; loading: boolean; failed: boolean; started: boolean }>({ items: [], next: null, loading: false, failed: false, started: false });
  const mine = useRef(uid('drop')).current;   // each Drop page is its own list for boosts
  const gen = useRef(0); useEffect(() => () => { gen.current++; forgetBoosts(mine); }, []);   // also drops a page still on its way
  useEffect(() => { gen.current++; rememberBoosts(mine, [], true); setF({ items: [], next: null, loading: false, failed: false, started: false }); }, [p?.id]);
  const load = () => {
    if (!online()) return; const g = gen.current, cursor = f.next; setF(x => ({ ...x, loading: true, failed: false, started: true }));
    call<any>('GET', `/feed/v2?mode=foryou&kind=video${cursor ? `&cursor=${encodeURIComponent(cursor)}` : ''}`)
      .then(r => { if (g === gen.current) { rememberBoosts(mine, r.items.filter((q: any) => q.id !== p?.id), !cursor); setF(x => ({ ...x, items: [...x.items, ...r.items.filter((q: any) => !x.items.some(y => y.id === q.id))], next: r.next ?? null, loading: false })); } })
      .catch(() => { if (g === gen.current) setF(x => ({ ...x, loading: false, failed: true })); });
  };
  const alone = !p || p.scheduled || p.audience !== 'public';   // a scheduled, Circle or Quiet Drop opens by itself
  return useWatch(navigation, { list: p ? (alone ? [p] : [p, ...f.items.filter(q => q.id !== p.id)]) : [], more: !alone && (!f.started || f.next !== null), loading: f.loading, failed: f.failed, loadMore: load, keep: p?.id, name: mine });
}
