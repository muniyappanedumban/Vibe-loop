// The engine behind lib/rjiLocal: llama.rn (MIT, llama.cpp), owner's yes of 12 Dec for the next app build. It only runs the one file the admin named
// and the person chose to download; nothing asked leaves the phone. On the web, or in a build without the package, nothing is registered and
// rjiLocal keeps saying that this app version cannot do it.
import type { Engine } from './rjiLocal';

type Ctx = { completion(p: any): Promise<{ text?: string; content?: string }>; stopCompletion(): Promise<void>; release(): Promise<void> };
export type Init = (p: any) => Promise<Ctx>;
export const CONTEXT = 2048, LONGEST_MS = 90_000, IDLE_MS = 120_000;

/** Who said what, the way the engine wants it; empty lines are left out. */
export const toMessages = (system: string, turns: { from: 'user' | 'rji'; text: string }[]) =>
  [{ role: 'system', content: system }, ...turns.filter(t => t.text.trim()).map(t => ({ role: t.from === 'user' ? 'user' : 'assistant', content: t.text.slice(0, 2000) }))];
/** A model that "thinks aloud" never shows that to a person, also when it was cut off in the middle. */
export const clean = (t: string) => t.replace(/<think>[\s\S]*?(<\/think>|$)/gi, '').trim();

/** One model in memory at a time. It is put away after two idle minutes (it can take 1 GB of memory) and opened again by the next question. */
export function makeEngine(init: Init, idleMs = IDLE_MS, longestMs = LONGEST_MS): Engine {
  let ctx: Ctx | null = null; let file: string | null = null; let idle: any = null; let turn: Promise<unknown> = Promise.resolve();
  const away = async () => { clearTimeout(idle); const c = ctx; ctx = null; await c?.release().catch(() => undefined); };
  const open = async () => { if (!file) throw new Error('no file'); ctx ??= await init({ model: file, n_ctx: CONTEXT, use_mlock: false }); return ctx; };
  const next = <T>(f: () => Promise<T>) => { const p = turn.then(f, f); turn = p.catch(() => undefined); return p; };      // one thing after another, never two on one model
  return {
    load: path => next(async () => { if (path !== file) await away(); file = path; await open(); }),
    unload: () => next(async () => { await away(); file = null; }),
    complete: (system, turns, maxTokens) => next(async () => {
      clearTimeout(idle); const c = await open(); const t = setTimeout(() => { c.stopCompletion().catch(() => undefined); }, longestMs);
      try { const r = await c.completion({ messages: toMessages(system, turns), n_predict: Math.min(Math.max(16, maxTokens), 600), temperature: 0.4, enable_thinking: false }); return clean(r.content || r.text || ''); }
      finally { clearTimeout(t); idle = setTimeout(() => { next(away); }, idleMs); }
    }),
  };
}

/** Once, when the app starts. The package itself is first touched when a person asks the RAJI on their phone something: a fault in it can never stop the app from opening. */
export function registerEngine(): boolean {
  require('./rjiLocal').setEngine(makeEngine(async p => require('llama.rn').initLlama(p))); return true;
}
