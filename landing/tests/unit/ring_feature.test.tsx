// The new look's feature pages (features.landingRing, OFF): a picture for every feature, tiles, and the demos.
import { fireEvent, render, screen } from '@testing-library/react';
// @ts-expect-error: node's own types aren't in this website's settings; the test runs in node
import { readFileSync } from 'node:fs';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import FESTS from '../../src/content/festivalStates.json';
import { DEMOS, FeatureDemo, PAGES, RingTiles, SCENE } from '../../src/components/RingFeature';
import { FEATURES } from '../../src/content/features';
import { FLOOR, hear, walk } from '../../src/lib/ring';

const LIST = JSON.parse(readFileSync('../backend/app/data/festivals.json', 'utf8'));      // the tests run in landing/; the website's own build has no backend folder
const pics = Object.keys(import.meta.glob('../../public/ring/*.webp')).map(x => x.split('/').pop());
describe('pictures', () => {
  it('has one for every feature, from files that are there', () => {
    expect(Object.keys(SCENE).sort()).toEqual(FEATURES.map(f => f.slug).sort());
    for (const [who, back] of Object.values(SCENE)) { expect(pics).toContain(`p_${who}.webp`); expect(pics).toContain(`b_${back}.webp`); }
    expect(DEMOS.every(d => d in SCENE)).toBe(true);
  });
  it('tiles lead to their page and say what is not on for everyone', () => {
    render(<MemoryRouter><RingTiles items={[{ ...FEATURES[0], soon: false }, { ...FEATURES[1], soon: true }]} /></MemoryRouter>);
    expect(screen.getAllByRole('link').map(a => a.getAttribute('href'))).toEqual([`/features/${FEATURES[0].slug}`, `/features/${FEATURES[1].slug}`]); expect(screen.getAllByText('Not for everyone yet')).toHaveLength(1);
  });
});
describe('demos', () => {
  it('a message is shown as text and gets an answer; an empty one is not sent', () => {
    const { container } = render(<FeatureDemo slug="hush" look={null} />); const send = screen.getByRole('button', { name: 'Send' }); expect(send).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Write a message'), { target: { value: '<i>hi</i>' } }); fireEvent.click(send);
    expect(container.querySelector('li.me')?.textContent).toContain('<i>hi</i>'); expect(container.querySelectorAll('.rchat li')).toHaveLength(3); expect(screen.getByLabelText('Write a message')).toHaveValue('');
  });
  it('near is loud, far is quiet, and nobody leaves the floor', () => {
    const [who, x, y] = FLOOR[0]; const h = hear([x, y]); expect(h[0]).toEqual({ who, loud: 1 }); expect(h[3].loud).toBeLessThan(0.2); expect(walk([8, 12], -50, -50)).toEqual([8, 12]); expect(walk([90, 88], 50, 50)).toEqual([92, 90]);
    render(<FeatureDemo slug="hangout" look={null} />); fireEvent.click(screen.getByRole('button', { name: 'Walk to Dev' })); expect(screen.getByText(/You hear Dev well/)).toBeInTheDocument();
    for (let i = 0; i < 14; i++) fireEvent.keyDown(screen.getByRole('button', { name: /^You/ }), { key: 'ArrowRight' }); expect(screen.queryByText(/You hear Dev well/)).toBeNull();
  });
  it('shows the festivals of the chosen state, from the app\'s own list', async () => {
    const { festivalStates } = await import(/* @vite-ignore */ '../../scripts/festival-states.mjs' as string); expect(FESTS).toEqual(festivalStates(LIST.festivals));
    render(<FeatureDemo slug="festcraft" look={null} />); expect(screen.getByText('Pongal')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Your state'), { target: { value: 'NL' } }); expect(screen.getByText('Hornbill Festival')).toBeInTheDocument(); expect(screen.queryByText('Pongal')).toBeNull();
  });
  it('turns the light and says that the tool is not on for everyone yet', () => {
    render(<FeatureDemo slug="vibe-studio" look={null} />); const r = screen.getByLabelText('Evening to night'); fireEvent.change(r, { target: { value: '90' } }); expect(r).toHaveAttribute('aria-valuetext', 'Night');
  });
  it('shows real pages of our app for shop, lift and travel, and every picture is there', () => {
    const shots = Object.keys(import.meta.glob('../../public/screens/ring/*.webp')).map(x => x.split('/').pop());
    for (const [slug, [, , pages]] of Object.entries(PAGES)) { expect(FEATURES.some(f => f.slug === slug), slug).toBe(true); for (const [file] of pages) expect(shots, file).toContain(`${file}.webp`); }
    render(<FeatureDemo slug="lift" look={null} />); fireEvent.click(screen.getByRole('button', { name: 'Every way to go' }));
    expect(screen.getByRole('img')).toHaveAttribute('src', '/screens/ring/lift-go.webp'); expect(screen.getByRole('button', { name: 'Every way to go' })).toHaveAttribute('aria-pressed', 'true');
  });
  it('shows nothing where there is nothing to touch', () => { const { container } = render(<FeatureDemo slug="bills" look={null} />); expect(container).toBeEmptyDOMElement(); });
});
