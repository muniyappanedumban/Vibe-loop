// The website's new look (features.landingRing, OFF): its rules, its demos, and that nothing shows without the switch.
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { RingDemos, RingHero } from '../../src/components/RingHome';
import { FeatureDemo } from '../../src/components/RingFeature';
import { clock, FIRST, HOURS, hourAt, LAST, nearest, place, tiles } from '../../src/lib/ring';
import { ringOn, type SiteLook } from '../../src/lib/siteLook';

const look = (live: Record<string, boolean>, off: string[] = []) => ({ live, off, hidePages: [] }) as unknown as SiteLook;

describe('rules', () => {
  it('is off without a clear yes, and with Glow or Hush closed', () => {
    expect([ringOn(null), ringOn(look({})), ringOn(look({ landingRing: true }, ['hush'])), ringOn(look({ landingRing: true }, ['glow']))]).toEqual([false, false, false, false]);
    expect(ringOn(look({ landingRing: true }))).toBe(true);
  });
  it('finds the hour under a finger and stays inside the day', () => {
    for (const x of HOURS) { const [l, t] = place(x.h); expect(hourAt(l, t)).toBeCloseTo(x.h, 5); }
    expect([hourAt(0, 100), hourAt(100, 100)]).toEqual([FIRST, LAST]); expect(HOURS[nearest(9)].who).toBe('Nila');
    expect([clock(6.5), clock(12), clock(23.999)]).toEqual(['6:30 am', '12:00 pm', '12:00 am']);
  });
  it('draws the same pattern for the same name only', () => {
    expect(tiles('Meera', 6, 4)).toEqual(tiles('meera', 6, 4)); expect(tiles('Meera', 6, 4)).toHaveLength(24); expect(tiles('Riya', 6, 4)).not.toEqual(tiles('Meera', 6, 4));
  });
});

describe('demos', () => {
  it('moves the sun with the keys and stops at both ends', () => {
    render(<RingDemos look={null} />); const sun = screen.getByRole('slider', { name: 'Hour of the day' });
    expect(sun).toHaveAttribute('aria-valuetext', '9:12 pm, Kabir'); for (let i = 0; i < 9; i++) fireEvent.keyDown(sun, { key: 'ArrowRight' });
    expect(sun).toHaveAttribute('aria-valuetext', '11:18 pm, Ayesha'); for (let i = 0; i < 12; i++) fireEvent.keyDown(sun, { key: 'ArrowLeft' });
    expect(sun).toHaveAttribute('aria-valuetext', '6:30 am, Ishaan');
  });
  it('shows a typed name as text, and one feeling at a time', () => {
    const { container } = render(<RingDemos look={null} />); fireEvent.change(screen.getByLabelText('Your name'), { target: { value: '<b>x</b>' } });
    expect(container.querySelector('.rdemo__print strong')?.textContent).toBe('<b>x</b>'); fireEvent.click(screen.getByRole('button', { name: 'Calm' }));
    expect(screen.getAllByRole('button', { pressed: true }).map(b => b.textContent)).toEqual(['Calm']);
  });
  it('says what is not on for everyone, until it is', () => {
    const { unmount } = render(<RingDemos look={null} />); expect(screen.getAllByText(/not on for everyone yet/)).toHaveLength(3); unmount();
    render(<RingDemos look={look({ dayArc: true, loopPrint: true, fiveFeels: true })} />); expect(screen.queryByText(/not on for everyone yet/)).toBeNull();
  });
  it('keeps staff words and the sign-up button in the first screen', () => {
    render(<MemoryRouter><RingHero look={{ ...look({}), texts: { 'home.heroTitle': 'Our own words' } }} /></MemoryRouter>);
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Our own words'); expect(screen.getByRole('link', { name: 'Join the loop' })).toHaveAttribute('href', '/signup');
  });
});

describe('demos of home services and the map', () => {
  const demo = (slug: string, live = {}) => render(<FeatureDemo slug={slug} look={look(live)} />), tap = (name: string) => fireEvent.click(screen.getByRole('button', { name }));
  it('books only the chosen days, in the order of the week', () => { demo('home-services'); tap('Friday'); tap('Wednesday'); expect(screen.getByText(/on Monday, Wednesday and Friday\. It is booked only when the helper says yes/)).toBeVisible(); });
  it('shows the person on the map only when asked', () => { demo('vibe-map'); expect(screen.getByText(/does not know where you are/)).toBeVisible(); tap('Fuel'); tap('Show me on the map'); expect(screen.getByText(/^Fuel: 2 on this drawn map\. You stand/)).toBeVisible(); });
  it('says it is not on for everyone until its own switch is on', () => {
    for (const [slug, key] of [['home-services', 'shopHome'], ['vibe-map', 'travelMap']]) { const a = demo(slug); expect(screen.getByText(/not on for everyone yet/)).toBeVisible(); a.unmount(); const b = demo(slug, { [key]: true }); expect(screen.queryByText(/not on for everyone yet/)).toBeNull(); b.unmount(); }
  });
});
