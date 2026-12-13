import { describe, expect, it } from 'vitest';
import { readLook } from '../../src/lib/siteLook';
import { ENTERPRISE_POINTS, requestFormUrl } from '../../src/pages/Enterprise';
import routes from '../../src/content/routes.json';

describe('LoopVib for Enterprise page', () => {
  it('exists only when the server says both switches are on', () => {
    expect(readLook([{ key: 'landing' }], 'landing', 0)).toBeNull();
    expect(readLook([{ key: 'landing', enterprise: 'yes' }], 'landing', 0)).toBeNull();
    expect(readLook([{ key: 'landing', enterprise: true }], 'landing', 0)?.enterprise).toBe(true);
    expect(readLook([{ key: 'web', enterprise: true }], 'landing', 0)).toBeNull();
  });
  it('is not listed for search engines or prerendered while it is off by default', () => {
    expect((routes as { path: string }[]).some(r => r.path === '/enterprise')).toBe(false);
  });
  it('links to the request form on the Ads Manager website, or shows no link without an address', () => {
    expect(requestFormUrl('https://ads.example/ads/')).toBe('https://ads.example/ads/#/enterprise');
    expect(requestFormUrl('')).toBe('');
  });
  it('makes no lifetime-free or old-name claims', () => {
    const all = ENTERPRISE_POINTS.flat().join(' ');
    expect(all).not.toMatch(/lifetime|VibeLoop/i);
  });
});
