// "Open draft" in the Outbox (features.postDidntGo, OFF): a post or story that didn't go out, turned back into the composer's own draft, so it
// opens the way the person left it. Pure (test/uxLane2.test.ts). Who sees it is never made wider: the queue keeps only the ids of chosen people,
// so such a post opens on "Chosen people" with nobody picked and can't go out until they pick again (chosenRules.chosenStop); an audience the
// composer doesn't know opens as Your circle (Studio's restore).
export type QueuedMedia = { uri: string; kind: 'image' | 'video'; mime?: string };
export type QueuedDraft = { body: Record<string, unknown>; link: string; media: QueuedMedia[] };
type Queued = { kind: string; body?: any; file?: { uri: string; mime?: string } | null };
const some = (v: unknown): boolean => Array.isArray(v) && v.length > 0;

/** A photo or video that already reached the server can't be put back in the composer: such a post is only tried again. */
export const canOpenQueued = (it: Queued): boolean => (it.kind === 'post' || it.kind === 'spark') && !(it.body?.mediaUrl || some(it.body?.media));

export function queuedDraft(it: Queued): QueuedDraft {
  const b = it.body && typeof it.body === 'object' ? it.body : {}, story = it.kind === 'spark', poll = b.poll && Array.isArray(b.poll.options) ? b.poll : null;
  const people = story ? b.audience === 'custom' || some(b.include) || some(b.hideFrom) : !!b.chosen;
  const audience = people ? 'chosen' : !story ? b.audience ?? 'public' : b.close !== true && (b.audience ?? 'everyone') === 'everyone' ? 'public' : 'circle';
  return {
    body: {
      mode: story ? 'story' : b.kind === 'thought' ? 'thought' : 'post', text: String(b.text ?? ''), lens: b.lens ?? 'none', place: b.place ?? '', collab: b.collab ?? '', audience,
      ...(typeof b.recipe?.strength === 'number' ? { power: b.recipe.strength } : {}), ...(b.hue != null ? { hue: b.hue } : {}), ...(b.bg ? { bg: b.bg } : {}),
      ...(people ? { chosen: { mode: b.chosen?.mode === 'except' || some(b.hideFrom) ? 'except' : 'only', people: [] } } : {}),
      ...(typeof b.hours === 'number' ? { hours: b.hours } : {}), ...(b.views != null || b.showSec != null ? { lim: { views: b.views, showSec: b.showSec } } : {}),
      ...(poll ? { pollQ: String(poll.q ?? ''), pollO: poll.options.join(', '), ...(typeof poll.right === 'number' ? { quizRight: poll.options[poll.right] ?? null, quizWhy: poll.why ?? '' } : {}) } : {}),
      schedAt: typeof b.publishAt === 'number' ? b.publishAt : null, ...(b.aiMade ? { ai: true } : {}),
    },
    link: typeof b.link === 'string' ? b.link : '',
    media: it.file?.uri ? [{ uri: it.file.uri, kind: b.mediaKind === 'video' || (it.file.mime ?? '').startsWith('video/') ? 'video' : 'image', mime: it.file.mime }] : [],
  };
}
