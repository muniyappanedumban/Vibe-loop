// The Studio page's own sections (features.landingStudio, OFF): picture, video, voice, 3D person.
import { fireEvent, render, screen, within } from '@testing-library/react';
// @ts-expect-error: node's own types aren't in this website's settings; the test runs in node
import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { STUDIO, StudioParts } from '../../src/components/RingStudio';
import type { SiteLook } from '../../src/lib/siteLook';

const look = (live: Record<string, boolean>, texts = {}) => ({ live, texts } as unknown as SiteLook);
const pics = Object.keys(import.meta.glob('../../public/ring/*.webp')).map(x => x.split('/').pop());
describe('Studio sections', () => {
  it('names a real switch of the app behind every line', () => {
    const lines = JSON.parse(readFileSync('../backend/app/data/switch_lines.json', 'utf8')); for (const [, , l] of STUDIO) for (const [sw] of l) expect(lines[sw], sw).toBeTruthy();
  });
  it('has four sections with a link to each, and says of every closed tool that it is not on yet', () => {
    const { container, rerender } = render(<StudioParts look={null} />); const all = STUDIO.flatMap(s => s[2]);
    for (const [id, name] of STUDIO) { expect(screen.getByRole('link', { name })).toHaveAttribute('href', `#${id}`); expect(container.querySelector(`section#${id} h2`)).not.toBeNull(); }
    expect(screen.getAllByText('Not on for everyone yet.')).toHaveLength(all.length);
    rerender(<StudioParts look={look({ filmPoster: true })} />); expect(screen.getAllByText('Not on for everyone yet.')).toHaveLength(all.length - 1);
  });
  it('changes the place and the person with pictures that are there, and how the words move', () => {
    const { container } = render(<StudioParts look={null} />); const src = (id: string, n: number) => container.querySelectorAll<HTMLImageElement>(`#${id} img`)[n].getAttribute('src')!;
    for (const [id, n] of [['picture', 0], ['person', 1]] as const) for (const b of within(container.querySelector(`#${id}`)!).getAllByRole('button')) { fireEvent.click(b); expect(b).toHaveAttribute('aria-pressed', 'true'); expect(pics).toContain(src(id, n).split('/').pop()); }
    expect(src('person', 1)).toBe('/ring/p_zoya.webp'); fireEvent.click(screen.getByRole('button', { name: 'Typewriter' })); expect(container.querySelector('.rfilm__say--type')?.textContent?.trim()).toBe('The bus is early.');
  });
  it("shows staff's own words", () => { render(<StudioParts look={look({}, { 'features.studioVoiceTitle': 'Our words' })} />); expect(screen.getByRole('heading', { name: 'Our words' })).toBeInTheDocument(); });
  it('is fetched only on its page, in the new look, with its switch on', () => { expect(readFileSync('src/pages/Features.tsx', 'utf8')).toContain("ringOn(look) && slug === 'vibe-studio' && look?.live?.landingStudio === true"); });
});
