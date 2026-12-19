import { describe, expect, it } from 'vitest';
import { pickLine } from '../../src/components/SiteTagline';

describe('website tagline (19 Dec, OFF = as before)', () => {
  it('shows nothing when off, missing or unreadable', () => {
    expect(pickLine(null, 'en')).toBeNull();
    expect(pickLine({ on: false, line: 'Loop in. Vibe out.' }, 'en')).toBeNull();
    expect(pickLine({ on: true }, 'en')).toBeNull();
  });
  it('picks the language, falls back to English, refuses emojis and long text', () => {
    const t = { on: true, lines: { en: 'Loop in. Vibe out.', ta: 'லூப்பில் சேருங்கள்' } };
    expect(pickLine(t, 'ta')).toBe('லூப்பில் சேருங்கள்'); expect(pickLine(t, 'hi')).toBe('Loop in. Vibe out.');
    expect(pickLine({ on: true, line: 'Vibe check 🔥' }, 'en')).toBeNull(); expect(pickLine({ on: true, line: 'x'.repeat(81) }, 'en')).toBeNull();
  });
});
