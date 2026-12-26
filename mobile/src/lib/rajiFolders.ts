// RAJI folders and paper drafts: small pure helpers (tested).
import { date } from './locale';
export type PaperFacts = { kind: string | null; due: string | null; amount: number | null; text: string };
/** The start of what a message, a post or an ad says: the kind, the last day and the first words of the paper. Long numbers (accounts, phones) stay out; the person adds what is right. */
export function ideaOf(p: PaperFacts): string {
  const day = p.due ? date(new Date(p.due + 'T09:00:00+05:30'), { day: 'numeric', month: 'long', year: 'numeric' }) : '';
  const words = p.text.replace(/\S*\d[\d -]{6,}\d\S*/g, ' ').replace(/\s+/g, ' ').trim(); const cut = words.length > 400 ? words.slice(0, 400).replace(/\s\S*$/, '') + '…' : words;
  return [p.kind, day && `Last day: ${day}`, cut].filter(Boolean).join('. ').slice(0, 1200);
}
export type Thing = { kind: 'chat' | 'draft' | 'note' | 'file' | 'page'; id: string; title: string; at?: number; type?: string; size?: number; view?: string | null; brand?: boolean; version?: number };
/** Where a thing of a folder opens. Files and pages open in the folder itself. */
export function placeOf(x: Thing): { to: string; params?: any } | null {
  if (x.kind === 'chat') return { to: 'RjiAi', params: { cid: x.id } };
  if (x.kind === 'note') return { to: 'Notes' };
  if (x.kind === 'draft') return x.type === 'film' ? { to: 'StudioEditor', params: { id: x.id } } : x.type === 'studio' ? { to: 'Drafts' } : { to: 'Main', params: { screen: 'Create', params: { mode: x.type ?? 'post', draftId: x.id } } };
  return null;
}
