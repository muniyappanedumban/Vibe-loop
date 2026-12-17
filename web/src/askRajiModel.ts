/** Ask RAJI in the Ads Manager (owner 16 Dec, REST_23 section S; hidden while features.rji or rjiSupport is OFF, or the person's own RAJI switch is). Pure parts. */
import { learnSections, type Home } from './learnModel.ts';
export type Source = { slug?: string; title?: string };
export type Speak = { engine: 'server' | 'device' | 'none'; url?: string; text?: string; lang?: string; rate?: number };
export type Answer = { heard?: string; say?: string; answer?: string | null; sources?: Source[]; next?: { ticket: boolean; category: string; subject: string }; contacts?: unknown; speak?: Speak; escalate?: boolean };
type F = Record<string, unknown> | null | undefined;
export const askRajiMay = (f: F) => f?.rji === true && f?.rjiSupport === true;
export const askRajiVoice = (f: F) => askRajiMay(f) && f?.rjiVoice === true;
export const problem = (q: string) => (q.trim().length < 2 ? 'Type your question first.' : q.trim().length > 500 ? 'Keep it under 500 letters.' : null);
/** Where the answer comes from, in words; nothing when RAJI found no page. */
export const fromLine = (a: Answer) => { const t = [...new Set((a.sources ?? []).map(s => s.title).filter((x): x is string => !!x))]; return a.answer && t.length ? `From the help pages: ${t.join(', ')}` : ''; };
/** Questions to start with: the titles of the Ads guides that are published now, so each one has an answer. No guides = none. */
export const starters = (h: Home) => learnSections(h).flatMap(s => s.articles).map(a => a.title).filter(Boolean).slice(0, 3);
/** What the browser can record with; '' = its own choice, null = it can't record. */
export function recorderType(R: { isTypeSupported?: (t: string) => boolean } | undefined): string | null { if (!R) return null; return ['audio/webm;codecs=opus', 'audio/mp4', 'audio/ogg;codecs=opus'].find(t => R.isTypeSupported?.(t)) ?? ''; }
export const clipName = (type: string) => `question.${/mp4/.test(type) ? 'm4a' : /ogg/.test(type) ? 'ogg' : 'webm'}`;
