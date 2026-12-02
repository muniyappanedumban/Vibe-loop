// R138/R123 privacy sections: always present (DPDP s.5 notice must exist whenever processing can happen; vibeloop5), each marked
// "Applies when this feature is available to you", never dependent on a config fetch.
import { render } from '@testing-library/react';
import { FeaturePrivacy } from '../../src/components/FeaturePrivacy';
import { LEGAL_UPDATED } from '../../src/pages/Legal';

describe('feature privacy sections', () => {
  it('always shows all three sections, each with the applies-when line, with no network at all', () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockRejectedValue(new Error('offline'));
    const t = render(<FeaturePrivacy />).container.textContent || '';
    for (const h of ['Your VibeLoop ID', 'Emergency info (optional)', 'Verification documents (optional seals)']) expect(t).toContain(h);
    expect((t.match(/Applies when this feature is available to you:/g) || []).length).toBe(3);
    expect(t).toMatch(/call 112/); expect(t).toMatch(/masked Aadhaar/); expect(t).toMatch(/tell you every time it is opened/);
    expect(fetchSpy).not.toHaveBeenCalled(); fetchSpy.mockRestore();
  });
  it('the policy date covers these sections', () => {
    expect(LEGAL_UPDATED).toBe('3 December 2026');
  });
});
