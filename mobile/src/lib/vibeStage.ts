// R167-16 VibeStage: the running order of a staged live, as the server keeps it (backend/app/vibe_stage.py). Pure (test/vibeStage.test.ts).
export type Kind = 'talk' | 'vote' | 'ask' | 'choose';
export type Scene = { id: string; kind: Kind; title: string; note: string; options: string[] };
export type Show = { id: string; title: string; scenes: Scene[] };
export const vibeStageOn = (features: unknown) => (features as Record<string, unknown> | undefined)?.vibeStage === true;
export const newId = (taken: string[]) => { for (let i = 1; ; i++) { const id = `s${i}`; if (!taken.includes(id)) return id; } };
/** Choices that no longer point at a later scene are dropped (after a move or a removal), so an order is never saved broken. */
export const tidy = (scenes: Scene[]): Scene[] => scenes.map((s, i) => (s.kind !== 'choose' ? s : { ...s, options: s.options.filter(o => scenes.slice(i + 1).some(x => x.id === o)) }));
export const move = (scenes: Scene[], i: number, by: -1 | 1): Scene[] => { const j = i + by; if (j < 0 || j >= scenes.length) return scenes; const x = [...scenes]; [x[i], x[j]] = [x[j], x[i]]; return tidy(x); };
export type Fault = 'title' | 'empty' | 'sceneTitle' | 'options' | 'choices' | null;
/** The first thing to put right before saving; the server checks the same. `at` is the scene. */
export function fault(show: Show): { what: Fault; at: number } {
  if (show.title.trim().length < 3) return { what: 'title', at: -1 }; if (!show.scenes.length) return { what: 'empty', at: -1 };
  for (const [at, s] of show.scenes.entries()) {
    if (s.title.trim().length < 3) return { what: 'sceneTitle', at };
    const o = s.options.map(x => x.trim()).filter(Boolean);
    if (s.kind === 'vote' && (o.length < 2 || new Set(o.map(x => x.toLowerCase())).size !== o.length)) return { what: 'options', at };
    if (s.kind === 'choose' && (o.length < 2 || o.some(id => !show.scenes.slice(at + 1).some(x => x.id === id)))) return { what: 'choices', at };
  }
  return { what: null, at: -1 };
}
/** What is sent: blank answers left out, words trimmed. */
export const toSave = (show: Show): Show => ({ ...show, title: show.title.trim(), scenes: show.scenes.map(s => ({ ...s, title: s.title.trim(), note: s.note.trim(), options: s.kind === 'vote' || s.kind === 'choose' ? s.options.map(x => x.trim()).filter(Boolean) : [] })) });
