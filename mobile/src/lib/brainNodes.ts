// What the Brain Map lists under its picture: the person's own best Loops and Drops and the fans closest to them. Pure (tested).
import { count } from './plural';
export type BrainNode = { id: string; kind: 'loop' | 'drop' | 'fan'; label: string; sub: string; route: string; params: object };
type L = { id: string; title: string }; type D = { id: string; text: string; engagement: number }; type F = { id?: string; name: string; handle: string; strength: number };
export function brainNodes(loops: { l: L; sc: number | null }[], drops: D[], fans: F[]): BrainNode[] {
  return [
    ...loops.filter(x => x.sc !== null).sort((a, b) => b.sc! - a.sc!).slice(0, 3).map(({ l, sc }): BrainNode => ({ id: l.id, kind: 'loop', label: l.title, sub: `Loop Score ${sc}`, route: 'LoopDetail', params: { id: l.id } })),
    ...drops.filter(d => d.engagement > 0).slice(0, 3).map((d): BrainNode => ({ id: d.id, kind: 'drop', label: d.text || 'Post', sub: count(d.engagement, 'response', 'responses'), route: 'PostDetail', params: { id: d.id } })),
    ...fans.filter(f => f.id).slice(0, 3).map((f): BrainNode => ({ id: f.id!, kind: 'fan', label: f.name, sub: f.handle, route: 'CreatorProfile', params: { id: f.id } })),
  ];
}
/** The server gives every new Loop the same starting values; they say nothing about it. */
export const realDna = (d?: { mood: string; energy: number; depth: number; pace: number }) => !!d && !(d.mood === 'New' && d.energy === 50 && d.depth === 50 && d.pace === 50);
