// L1101 Hook 3 (features.hookTemplates, OFF): ready 3-second opening hooks for Flicks. Pure helpers; the list comes from GET /studio/hooks.
import type { Caption } from '../components/VideoClip';

export type HookTemplate = { id: string; title: string; pattern: string; style: 'bold-caption' | 'question' | 'countdown' | 'reveal'; seconds: number };
export const HOOK_SEC = 3;
const TEXT_MAX = 80, TOPIC_MAX = 40;

const clean = (s: string, cap: number) => (s || '').replace(/[\u0000-\u001f\u007f]/g, ' ').replace(/[<>{}]/g, '').replace(/\s+/g, ' ').trim().slice(0, cap);

/** Same rule as the server: {topic} filled with plain text, other braces dropped, capped at 80 characters. */
export function fillHook(pattern: string, topic: string): string {
  const t = clean(topic, TOPIC_MAX) || 'this';
  return clean((pattern || '').split('{topic}').join(t), TEXT_MAX);
}

/** The hook as a timed caption of the composer: from the start of the trim, ending 3 s later. Replaces an earlier hook (a caption with until). */
export function withHook(captions: Caption[], text: string, trimStart: number, tpl: Pick<HookTemplate, 'style'>): Caption[] {
  const rest = captions.filter(c => typeof c.until !== 'number');
  if (!text) return rest;
  const style: Caption['style'] = tpl.style === 'bold-caption' ? 'pop' : tpl.style === 'countdown' ? 'neon' : 'clean';
  const hook: Caption = { text, align: 'center', at: trimStart, until: trimStart + HOOK_SEC, style };
  return [hook, ...rest].slice(0, 20);
}
