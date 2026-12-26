// The whole book for staff: what people see in the app (lib, the same files as in mobile/src/handy/lib) and the answers for staff only (desk.ts).
import { BOOK, SECTIONS } from './lib/index';
import './lib/desk';
import type { Handy } from './lib/base';

export { BOOK, SECTIONS };
export type { Handy };
export const byId = new Map(BOOK.map(x => [x.id, x]));
/** What the server keeps about the book: names and one line each. The test compares it with backend/app/data/handy.json. */
export const listing = () => ({ sections: SECTIONS, items: BOOK.map(x => ({ id: x.id, sec: x.sec, name: x.name, say: x.say, how: x.how, uniq: x.uniq })).sort((a, b) => SECTIONS.findIndex(s => s.id === a.sec) - SECTIONS.findIndex(s => s.id === b.sec)) });
