import { describe, expect, it } from 'vitest';
import { BUILT, readAssistant, renamed, same } from '../../src/lib/assistant';

describe('the assistant\'s words from the admin', () => {
  it('keeps today\'s words when the server says nothing or nonsense', () => {
    for (const j of [null, {}, { assistant: null }, { assistant: { name: '', line: 7 } }]) expect(readAssistant(j)).toEqual(BUILT);
    expect(same(readAssistant({ assistant: { name: 'RAJI', version: '2.0', line: 'Your personal agent, 24/7' } }))).toBe(true);
  });
  it('cleans and cuts what the server sends', () => {
    const a = readAssistant({ assistant: { name: ' <b>Mitra</b> ', version: '2.1', line: 'x'.repeat(200) } });
    expect(a.name).toBe('bMitra/b'); expect(a.line.length).toBe(80); expect(a.version).toBe('2.1');
  });
  it('changes the name as a whole word and the line in both writings', () => {
    const a = { name: 'Mitra', version: '2.0', line: 'Always with you' };
    expect(renamed('RAJI — your personal agent, 24/7 | LoopVib', a)).toBe('Mitra — always with you | LoopVib');
    expect(renamed('Ask RAJI. Your personal agent, 24/7', a)).toBe('Ask Mitra. Always with you');
    expect(renamed('RAJIV and raji stay', a)).toBe('RAJIV and raji stay');
    expect(renamed('Ask RAJI anything', BUILT)).toBe('Ask RAJI anything');
  });
  it('gives the same text the second time, also when the new words hold the old ones', () => {
    const a = { name: 'RAJI 2', version: '2.0', line: 'Your personal agent, 24/7, in India' };
    for (const x of ['Ask RAJI. Your personal agent, 24/7', 'RAJI — your personal agent, 24/7 | RAJI']) { const once = renamed(x, a); expect(once).toContain('RAJI 2'); expect(once).toContain('in India'); expect(renamed(once, a)).toBe(once); expect(renamed(renamed(once, a), a)).toBe(once); }
  });
});
