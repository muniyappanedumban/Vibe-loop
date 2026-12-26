// The new look's menus, phone menu, tabs and footer list (features.landingRing, OFF).
import { fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { RingTabs } from '../../src/components/RingHome';
import { MENUS, menusFor, RingNav, RingSheet } from '../../src/components/RingMenu';
import { FEATURE_SLUGS } from '../../src/pages/Features';
import app from '../../src/App.tsx?raw';
import type { SiteLook } from '../../src/lib/siteLook';

const look = (more: object = {}) => ({ live: {}, off: [], hidePages: [], header: [], footer: [], ...more }) as unknown as SiteLook;

describe('menus', () => {
  it('has every feature once, and only pages that exist', () => {
    const all = MENUS.flatMap(([, rows]) => rows.map(r => (typeof r === 'string' ? r : r[0])));
    expect(new Set(all).size).toBe(all.length); expect(all.filter(x => !x.startsWith('/')).sort()).toEqual([...FEATURE_SLUGS].sort());
    for (const p of all.filter(x => x.startsWith('/'))) expect(app).toContain(`path="${p.slice(1)}"`);
  });
  it('leaves out what staff hid and pages whose switch is off', () => {
    const to = (l: SiteLook) => menusFor(l).flatMap(g => g.links.map(x => x.to));
    expect(to(look())).not.toContain('/press'); expect(to(look())).not.toContain('/enterprise'); expect(to(look({ live: { landingPress: true }, enterprise: true }))).toEqual(expect.arrayContaining(['/press', '/enterprise']));
    expect(to(look({ hidePages: ['about'] }))).not.toContain('/about'); expect(to(look({ hidePages: ['features'] })).some(x => x.startsWith('/features'))).toBe(false);
  });
  it('opens one menu at a time; Escape closes it and gives the button back', () => {
    render(<MemoryRouter><RingNav look={look()} /></MemoryRouter>); const b = (n: string) => screen.getByRole('button', { name: n });
    fireEvent.click(b('Make')); fireEvent.click(b('Help')); expect([b('Make'), b('Help')].map(x => x.getAttribute('aria-expanded'))).toEqual(['false', 'true']);
    const link = screen.getByRole('link', { name: /Contact/ }); expect(link).toHaveAttribute('href', '/contact'); link.focus();
    fireEvent.keyDown(link, { key: 'Escape' }); expect(b('Help')).toHaveFocus(); expect(screen.queryByRole('link', { name: /Contact/ })).toBeNull();
    fireEvent.click(b('Make')); fireEvent.pointerDown(document.body); expect(b('Make')).toHaveAttribute('aria-expanded', 'false');
  });
  it('shows the same pages in the phone menu', () => {
    render(<MemoryRouter><RingSheet look={look()} onClose={() => undefined} /></MemoryRouter>);
    expect(screen.getAllByRole('link').map(a => a.getAttribute('href'))).toEqual(menusFor(look()).flatMap(g => g.links.map(l => l.to)));
  });
});

it('tabs show one part and move with the keys', () => {
  render(<RingTabs tabs={['a', 'b', 'c'].map(k => ({ key: k, name: k.toUpperCase(), show: <p>part {k}</p> }))} />);
  const list = within(screen.getByRole('tablist')); expect(screen.getByRole('tabpanel')).toHaveTextContent('part a');
  fireEvent.keyDown(list.getByRole('tab', { name: 'A' }), { key: 'ArrowLeft' }); expect(list.getByRole('tab', { name: 'C' })).toHaveFocus(); expect(screen.getByRole('tabpanel')).toHaveTextContent('part c');
  fireEvent.keyDown(list.getByRole('tab', { name: 'C' }), { key: 'Home' }); expect(screen.getByRole('tabpanel')).toHaveTextContent('part a');
});
