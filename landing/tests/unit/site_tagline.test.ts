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
  it('takes the first line when the server sends a list (21 Dec: a list blanked the home page)', () => {
    const t = { on: true, lines: { en: ['Everything. Everywhere. LoopVib.', 'Loop in. Vibe out.'], ta: ['', 'Loop in.'] } };
    expect(pickLine(t, 'en')).toBe('Everything. Everywhere. LoopVib.'); expect(pickLine(t, 'ta')).toBe('Loop in.'); expect(pickLine({ on: true, lines: { en: [] } }, 'en')).toBeNull();
  });
});
