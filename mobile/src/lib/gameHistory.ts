export type Match = { game: string; name: string; at: number; result: 'won' | 'lost' | 'draw' | 'played'; against: 'people' | 'computer' | 'competition' };
export type History = { games: { game: string; name: string; played: number; won: number; drawn: number }[]; last: Match[] };
const HOW = { won: 'You won', lost: 'You lost', draw: 'A draw', played: 'Played' }, WITH = { people: '', computer: ' against the computer', competition: ' in a competition' };
export const matchLine = (m: Match) => `${m.name}: ${HOW[m.result] ?? HOW.played}${WITH[m.against] ?? ''}`;
