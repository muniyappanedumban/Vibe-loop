import { describe, expect, it } from 'vitest';
import { missingAt } from '../../src/lib/missing';

describe('a page the server answered with "not found"', () => {
  it('stays "not found" at that address only, and only when the server said so', () => {
    const page = (marked: boolean) => ({ hasAttribute: (n: string) => marked && n === 'data-missing' });
    expect(missingAt(page(true), '/features/raji')).toBe('/features/raji');
    expect(missingAt(page(false), '/features/raji')).toBe('');
    expect(missingAt(null, '/x')).toBe('');
  });
});
