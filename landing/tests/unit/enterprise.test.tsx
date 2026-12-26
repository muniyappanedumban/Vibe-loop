import { describe, expect, it } from 'vitest';
import { PRODUCTS, readLook } from '../../src/lib/siteLook';
import { ENTERPRISE_POINTS, requestFormUrl } from '../../src/pages/Enterprise';
import routes from '../../src/content/routes.json';

describe('LoopVib for Enterprise page', () => {
  it('exists only when the server says both switches are on', () => {
    expect(readLook([{ key: 'landing' }], 'landing', 0)).toBeNull();
    expect(readLook([{ key: 'landing', enterprise: 'yes' }], 'landing', 0)).toBeNull();
    expect(readLook([{ key: 'landing', enterprise: true }], 'landing', 0)?.enterprise).toBe(true);
    expect(readLook([{ key: 'web', enterprise: true }], 'landing', 0)).toBeNull();
  });
  it('is built like every page, and is one of the pages the website\'s server answers "not found" for while it is off', () => {
    expect((routes as { path: string }[]).some(r => r.path === '/enterprise')).toBe(true);
    expect(PRODUCTS.enterprise).toEqual(['/enterprise']);
  });
  it('links to the request form on the Ads Manager website, or shows no link without an address', () => {
    expect(requestFormUrl('https://ads.example/ads/')).toBe('https://ads.example/ads/#/enterprise');
    expect(requestFormUrl('')).toBe('');
  });
  it('makes no lifetime-free claims', () => {
    const all = ENTERPRISE_POINTS.flat().join(' ');
    expect(all).not.toMatch(/lifetime/i);
  });
});
