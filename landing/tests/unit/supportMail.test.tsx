import { expect, it } from 'vitest';

const pages = import.meta.glob('../../src/pages/*.tsx', { query: '?raw', import: 'default', eager: true }) as Record<string, string>;
it('pages read the support address from one place', () => {
  expect(Object.keys(pages).length).toBeGreaterThan(5);
  for (const s of Object.values(pages)) expect(s).not.toMatch(/COMPANY\.email/);
});
