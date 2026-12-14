// The assistant's name, version, line and "what is new" (server rji_label.py; owner 14 Dec). GET /app-config carries them under
// "assistant" for this viewer (read with lib/useAssistant); the admin sets them and releases them. The words below are only what is shown before the first load.

export type Assistant = { name: string; version: string; line: string; whatsNew: string[]; label: string };
export const ASSISTANT: Assistant = { name: 'RAJI', version: '1.0', line: 'Your personal agent, 24/7', whatsNew: [], label: 'RAJI 1.0' };
const words = (v: unknown, max: number): string | null => (typeof v === 'string' && v.trim() && v.length <= max && !/[<>{}]/.test(v) ? v.trim() : null);

/** What the server sent, checked again here; anything missing or odd falls back to the default word, never to an empty title. */
export function assistantOf(raw: unknown): Assistant {
  const r = (raw && typeof raw === 'object' ? raw : {}) as Record<string, unknown>;
  const name = words(r.name, 20) ?? ASSISTANT.name; const version = words(r.version, 12) ?? ASSISTANT.version;
  const whatsNew = Array.isArray(r.whatsNew) ? r.whatsNew.map(x => words(x, 140)).filter((x): x is string => !!x).slice(0, 8) : [];
  return { name, version, line: words(r.line, 80) ?? ASSISTANT.line, whatsNew, label: `${name} ${version}` };
}
/** The admin's own words are shown as typed; only the untouched default goes through the language packs. */
export const isDefault = (a: Assistant, k: 'name' | 'line') => a[k] === ASSISTANT[k];
