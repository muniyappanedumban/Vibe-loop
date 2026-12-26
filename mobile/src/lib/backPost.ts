// A post or story that goes on being sent while the person uses the app (features.postBackground, OFF). The outbox does the work: it carries one file and one
// request, goes on after a lost connection or a restart, and offers Pause, Retry and Discard. Without React, so that the rules can be tested.
import type { OutKind } from './outbox';

/** May the Create page close at once? Only when the outbox can send the whole of it. `lossy`: there is more than one file and one request, so it stays open until all is done, as today. */
export const sendsInBack = (x: { on: boolean; online: boolean; /** a photo or video that is not on the server yet */ file: boolean; lossy: boolean; /** goes to a chat afterwards */ toChat: boolean; /** somebody's very first post: they see it go live */ first: boolean; /** a voice effect is checked before it goes out */ voice: boolean }): boolean =>
  x.on && x.online && x.file && !x.lossy && !x.toChat && !x.first && !x.voice;

type Waiting = { kind: OutKind; status: 'queued' | 'sending' | 'failed' | 'paused'; progress?: number; file?: unknown };
export type BannerSays = { is: 'offline' | 'sending' | 'failed' | 'paused'; n: number; /** all of one kind */ kind: OutKind | null; /** how far the one file is, 0 to 100 */ pct: number | null } | null;
/** What the line at the top of Home says about things that are still on the phone. Something that failed is never called "sending". */
export function bannerOf(items: readonly Waiting[], online: boolean): BannerSays {
  const say = (is: 'offline' | 'sending' | 'failed' | 'paused', xs: readonly Waiting[]) => ({ is, n: xs.length, kind: xs.length && xs.every(x => x.kind === xs[0].kind) ? xs[0].kind : null,
    pct: is === 'sending' && xs.length === 1 && xs[0].file && typeof xs[0].progress === 'number' ? Math.max(0, Math.min(100, Math.round(xs[0].progress * 100))) : null });
  if (!online) return say('offline', items);
  const of = (s: string) => items.filter(x => x.status === s), going = items.filter(x => x.status === 'queued' || x.status === 'sending');
  return going.length ? say('sending', going) : of('failed').length ? say('failed', of('failed')) : of('paused').length ? say('paused', of('paused')) : null;
}
