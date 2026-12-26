// How far a film was watched on this phone since the app was opened, so a comment about a later moment can stay folded (play-spoiler-shield, OFF). Nothing is stored or sent.
import { partOf, tellsLater } from '../lib/core';
const reached = new Map<string, { at: number; len: number }>();
export function watchedTo(uri: string, at: number, len: number): void {
  if (!(at > 0) || !(len > 0)) return; const x = reached.get(uri); if (x && x.at >= at) return; if (!x && reached.size > 60) reached.delete(reached.keys().next().value as string); reached.set(uri, { at, len });
}
const name = (u?: string | null) => /\/media\/[^?#]+/.exec(u ?? '')?.[0] ?? u ?? '';
/** Should this comment stay folded for somebody who has not come that far? */
export function hidesLater(text: string, post: { mediaUrl?: string | null; text?: string } | undefined): boolean {
  if (!post || !text) return false; const x = [...reached.entries()].find(([u]) => name(u) === name(post.mediaUrl))?.[1]; return tellsLater(text, x?.at ?? 0, x?.len ?? 0, partOf(post.text ?? ''));
}
