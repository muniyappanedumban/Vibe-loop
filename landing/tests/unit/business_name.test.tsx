// R111a: the registered business name comes from the admin setting legal.businessName (GET /public/legal), default LoopVib.
import { cleanName } from '../../src/lib/businessName';
import { COMPANY } from '../../src/content/company';

describe('business name setting', () => {
  it('defaults to LoopVib and never to the old name', () => { expect(COMPANY.legalName).toBe('LoopVib'); });
  it('accepts a plain registered name and refuses markup, empty or overlong values', () => {
    expect(cleanName('  Example   Tech Pvt Ltd ')).toBe('Example Tech Pvt Ltd');
    for (const bad of [null, 1, '', 'x', '<b>x</b>', '{x}', 'a'.repeat(121)]) expect(cleanName(bad)).toBeNull();
  });
});
