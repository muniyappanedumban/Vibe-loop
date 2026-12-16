// R132 screens 72-73 (studio_jobs.py): one row per Studio tool. Pure; test/r132Desks.test.ts. DEFAULT mirrors the server's.
export type Tool = { on: boolean; glow: boolean; hush: boolean; maxQuality: string; perDay: number };
export const TOOL_TEXT: Record<string, string> = { export: 'Download video', convert_audio: 'Video to audio', tts: 'Text to audio', cut_video: 'Video cutter', cut_audio: 'Audio cutter', import: 'Import own videos', photos: 'Video to photos', colour: 'Video colour', shrink: 'Smaller video', gif: 'Video to moving picture', photo_change: 'Change or shrink photos', photos_pdf: 'Photos to one PDF' };
export const DEFAULT: Tool = { on: true, glow: true, hush: false, maxQuality: '4k', perDay: 20 };
export const toolRows = (saved: Record<string, Partial<Tool>> | undefined): Record<string, Tool> =>
  Object.fromEntries(Object.keys(TOOL_TEXT).map(k => [k, { ...DEFAULT, ...(saved?.[k] ?? {}) }]));
export const perDayProblem = (n: number) => (Number.isInteger(n) && n >= 0 && n <= 1000 ? null : 'Per day: a whole number from 0 to 1000');
