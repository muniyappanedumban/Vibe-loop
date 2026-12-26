import { describe, expect, it } from 'vitest';
// @ts-expect-error: node's own types aren't in this website's settings; the test runs in node, in landing/
import { readdirSync, readFileSync } from 'node:fs';
import { festNow } from '../../src/components/SiteFestival';
const f = { on: true, name: 'Republic Day', line: 'Happy Republic Day', accent: '#8a5000', ink: '#ffffff', pic: 'live-engine/ab12/fest/republic-day.webp', endAt: 100 };
describe('the festival line of the website', () => {
  it('shows only a whole answer, on its own day', () => {
    expect(festNow(f, 50)?.line).toBe('Happy Republic Day'); expect(festNow(f, 100)).toBeNull(); expect(festNow({ on: false }, 50)).toBeNull(); expect(festNow(null, 50)).toBeNull();
    expect(festNow({ ...f, accent: 'red;x' }, 50)).toBeNull(); expect(festNow({ ...f, pic: 'https://other.example/x.webp' }, 50)).toBeNull(); expect(festNow({ ...f, pic: '' }, 50)?.pic).toBe('');
  });
  it('is on the home page and the pages about people and LoopVib, never on prices, law, safety, help or sign-in', () => {
    const d = 'src/pages/'; expect((readdirSync(d) as string[]).filter(n => n.endsWith('.tsx') && (readFileSync(d + n, 'utf8') as string).includes('SiteFestival'))).toEqual(['Audience.tsx', 'Home.tsx', 'More.tsx']);
    const more = readFileSync(d + 'More.tsx', 'utf8') as string; expect((more.match(/<Page fest label="[^"]+"/g) ?? []).map(x => x.slice(18, -1))).toEqual(['Why LoopVib', 'Press', 'Partners', 'Stories']); expect(more).toContain('<Page label="Status"'); expect(more).toContain('<Page label="Accessibility"');
  });
});
