// R44 #8 in-chat mini-games: original, lightweight, pure rules (tested). Plain RN views draw them; no canvas, no WebGL, no network.
export const GAMES = [
  { id: 'tictactoe', route: 'GameGrid', name: 'Three in a Row', players: '2 players · pass the phone', icon: 'grid' },
  { id: 'guess', route: 'GameGuess', name: 'Number Hunch', players: '1 player', icon: 'spark' },
  { id: 'memory', route: 'GameMemory', name: 'Pair Up', players: '1 player', icon: 'eye' },
  { id: 'quiz', route: 'GameQuiz', name: 'Team Quiz', players: '2 teams · pass the phone', icon: 'chat' },
] as const;
export const gamesOn = (features: Record<string, unknown>) => features.chatGames === true;   // new feature: OFF by default

// Three in a Row (3×3). Cells: '' | 'X' | 'O'.
const LINES = [[0, 1, 2], [3, 4, 5], [6, 7, 8], [0, 3, 6], [1, 4, 7], [2, 5, 8], [0, 4, 8], [2, 4, 6]];
export function gridWinner(b: string[]): 'X' | 'O' | 'draw' | null {
  for (const [a, c, d] of LINES) if (b[a] && b[a] === b[c] && b[a] === b[d]) return b[a] as 'X' | 'O';
  return b.every(Boolean) ? 'draw' : null;
}
export function gridPlay(b: string[], i: number): string[] {
  if (b[i] || gridWinner(b)) return b;
  const turn = b.filter(Boolean).length % 2 === 0 ? 'X' : 'O'; const n = [...b]; n[i] = turn; return n;
}

// Number Hunch: 1–100, say higher/lower.
export const hunch = (secret: number, g: number) => (g === secret ? 'right' : g < secret ? 'higher' : 'lower');

// Pair Up: 8 pairs, seeded shuffle so a test (and a replay) is the same board.
export function rng(seed: number) { let s = seed >>> 0 || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 2 ** 32); }
export function memoryDeck(seed: number, faces = ['music', 'camera', 'star', 'heart', 'bolt', 'gift', 'book', 'globe']): string[] {
  const d = [...faces, ...faces]; const r = rng(seed);
  for (let i = d.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [d[i], d[j]] = [d[j], d[i]]; }
  return d;
}
export const isPair = (deck: string[], a: number, b: number) => a !== b && deck[a] === deck[b];

// Team Quiz: our own questions; teams take turns; a right answer scores 1.
export const QUIZ = [
  { q: 'How many states does India have?', a: ['28', '29', '36'], ok: 0 },
  { q: 'Which river flows through Varanasi?', a: ['Ganga', 'Godavari', 'Kaveri'], ok: 0 },
  { q: 'What is 15 × 4?', a: ['45', '60', '64'], ok: 1 },
  { q: 'Which planet is called the red planet?', a: ['Venus', 'Jupiter', 'Mars'], ok: 2 },
  { q: 'How many players in a cricket team on the field?', a: ['11', '9', '12'], ok: 0 },
  { q: 'Which is a primary colour?', a: ['Green', 'Blue', 'Orange'], ok: 1 },
];
export function quizStep(st: { i: number; score: [number, number] }, pick: number) {
  const team = st.i % 2; const right = QUIZ[st.i]?.ok === pick; const score: [number, number] = [...st.score];
  if (right) score[team] += 1;
  return { i: st.i + 1, score, done: st.i + 1 >= QUIZ.length, right };
}
