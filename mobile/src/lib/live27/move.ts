// Live engines: people who move. The lists its page shows and what goes to the drawing page (pure; see lib/liveEngines.ts). No imports from the app here.
// The movements themselves are numbers in backend/app/assets/eye/body_fit.mjs; test/avatarBody.test.ts holds the names together.
import type { LivePart } from './part';
export const MOVE: LivePart = { wordsOnly: [], mayPhoto: [], album: {}, typed: {}, noCut: ['avatarMove'] };
export const GROUPS = { Calm: ['Stand', 'Sit', 'Think', 'Smile', 'Laugh', 'Nod', 'Listen'], Hello: ['Wave', 'Joined hands', 'Hand on heart', 'Thumbs up', 'High five'], Talk: ['Talk', 'Talk lively', 'Count on fingers', 'Point here'], Work: ['Type', 'Work at a table', 'Present', 'Teach'], 'On the move': ['Walk', 'Run', 'Turn around'], Party: ['Cheer', 'Clap'], Dance: ['Easy dance', 'Bounce dance', 'Circle dance', 'Stick dance', 'Shoulder dance'] } as const;
export const SCENES = { 'Say hello': ['Stand', 'Wave', 'Smile', 'Joined hands'], 'Small talk': ['Talk', 'Listen', 'Nod', 'Laugh'], 'Business talk': ['Hand on heart', 'Talk', 'Count on fingers', 'Thumbs up'], Lesson: ['Teach', 'Point here', 'Present', 'Nod'], 'At work': ['Type', 'Think', 'Work at a table'], Party: ['Cheer', 'Clap', 'High five', 'Laugh'], 'Festival dance': ['Circle dance', 'Stick dance', 'Shoulder dance', 'Clap'], Reel: ['Walk', 'Turn around', 'Easy dance', 'Bounce dance'] } as const;
export type Scene = keyof typeof SCENES;
/** The most movements in a row, the most letters, the longest recording in seconds. */
export const MOST = 8, LETTERS = 160, VOICE = 20;
/** Only what the admin offers now: a group or a small scene without any movement goes away. */
export const groupsOf = (on: string[]): [keyof typeof GROUPS, string[]][] => (Object.keys(GROUPS) as (keyof typeof GROUPS)[]).map(g => [g, GROUPS[g].filter(m => on.includes(m))] as [keyof typeof GROUPS, string[]]).filter(([, l]) => l.length > 0);
export const scenesOf = (on: string[]): Scene[] => (Object.keys(SCENES) as Scene[]).filter(s => SCENES[s].filter(m => on.includes(m)).length > 1);
export const sceneMoves = (s: Scene, on: string[]): string[] => SCENES[s].filter(m => on.includes(m));
/** What stands there when the page opens. */
export const firstMoves = (on: string[]): string[] => { const s = scenesOf(on)[0]; return s ? sceneMoves(s, on) : on.slice(0, 1); };
export const withMove = (l: string[], m: string): string[] => (l.length >= MOST ? l : [...l, m]);
/** One goes, but one always stays. */
export const without = (l: string[], i: number): string[] => (l.length < 2 ? l : l.filter((_, k) => k !== i));
/** Loudness of a recording, decibels every `gap` milliseconds, as 60 values a second from 0 to 1: the quiet of the room counts as nothing. Worked out here, sent nowhere. */
export function lipsOf(db: number[], gap = 60): number[] | null {
  const v = db.map(x => (Number.isFinite(x) ? Math.pow(10, Math.max(-70, Math.min(0, x)) / 20) : 0)); if (v.length < 4) return null; const s = [...v].sort((a, b) => a - b), at = (k: number) => s[Math.min(s.length - 1, Math.floor(s.length * k))]!, room = Math.max(0.002, at(0.1) * 1.6), top = at(0.95); if (top < room * 1.5 || top < 0.004) return null;
  const n = Math.min(VOICE * 60, Math.round(v.length * gap * 60 / 1000)); return Array.from({ length: n }, (_, i) => { const u = Math.min(v.length - 1, i * 1000 / 60 / gap), a = Math.floor(u), b = Math.min(v.length - 1, a + 1), x = v[a]! + (v[b]! - v[a]!) * (u - a); return Math.round(Math.pow(Math.max(0, Math.min(1, (x - room) / (top - room))), 0.7) * 1000) / 1000; });
}
export type Play = { who: string; moves: string[]; line: string; lv?: number[] };
/** What the drawing page gets: nothing about the account. */
export const toPage = (p: Play): Play => ({ who: p.who, moves: p.moves.slice(0, MOST), line: p.line.replace(/\s+/g, ' ').trim().slice(0, LETTERS), ...(p.lv ? { lv: p.lv } : {}) });
