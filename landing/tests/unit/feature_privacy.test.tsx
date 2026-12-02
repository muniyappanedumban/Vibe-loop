// R138/R123: privacy sections show only while their feature is on (features.short_id / emergency_info / trust === true).
import { render } from '@testing-library/react';
import { FeaturePrivacy } from '../../src/components/FeaturePrivacy';
import { isOn } from '../../src/lib/publicFeatures';

describe('feature privacy sections', () => {
  it('shows nothing while every feature is off or not exactly true', () => {
    for (const f of [{}, { short_id: 'true', emergency_info: 1, trust: false }]) expect(render(<FeaturePrivacy features={f} />).container.innerHTML).toBe('');
  });
  it('shows each section only for its own feature', () => {
    const t = (f: Record<string, unknown>) => render(<FeaturePrivacy features={f} />).container.textContent || '';
    expect(t({ short_id: true })).toMatch(/Your VibeLoop ID/); expect(t({ short_id: true })).not.toMatch(/Emergency info|Trust Vault/);
    expect(t({ emergency_info: true })).toMatch(/call 112/); expect(t({ emergency_info: true })).toMatch(/tell you every time it is opened/);
    expect(t({ trust: true })).toMatch(/masked Aadhaar/);
  });
  it('is strict about true', () => { expect(isOn({ a: true }, 'a')).toBe(true); expect(isOn({ a: 'true' }, 'a')).toBe(false); });
});
