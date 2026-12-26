// Writes backend/app/data/handy.json from the book: node --no-warnings --import ./test/resolve-ts.mjs scripts/handy-list.mjs   (after a change in src/handy)
import { writeFileSync } from 'node:fs';
import { listing } from '../src/handy/book.ts';
const l = listing(); const line = x => '  ' + JSON.stringify(x);
writeFileSync(new URL('../../backend/app/data/handy.json', import.meta.url), `{\n "sections": [\n${l.sections.map(line).join(',\n')}\n ],\n "items": [\n${l.items.map(line).join(',\n')}\n ]\n}\n`);
console.log(l.items.length, 'answers written');
