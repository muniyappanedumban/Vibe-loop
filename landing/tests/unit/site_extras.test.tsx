// Owner 22 Dec: people count (landingCounter), language picker (landingLanguages), creator stories (landingStories). All OFF; each keeps its safeguard.
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

vi.mock('../../src/config', () => ({ config: { apiBaseUrl: 'https://api.test', siteUrl: '', supportEmail: '' } }));
const state: { look: unknown } = { look: null };
vi.mock('../../src/lib/siteLook', async real => ({ ...(await real<typeof import('../../src/lib/siteLook')>()), useSiteLook: () => state.look }));
import { LangPicker, PeopleCount } from '../../src/components/SiteExtras';
import { say, siteLang, LANG_KEY, type SiteLook } from '../../src/lib/siteLook';

const look = (live: Record<string, boolean>, texts: Record<string, string> = {}) => ({ live, texts, off: [], hidePages: [] } as unknown as SiteLook);
const answer = (j: unknown, ok = true) => vi.stubGlobal('fetch', vi.fn(async () => ({ ok, json: async () => j })));
afterEach(() => { vi.unstubAllGlobals(); localStorage.clear(); state.look = null; });

describe('people count', () => {
  it('asks nothing and shows nothing while its switch is off', () => { answer({ members: 5000 }); const { container } = render(<PeopleCount look={look({})} />); expect(fetch).not.toHaveBeenCalled(); expect(container).toBeEmptyDOMElement(); });
  it('shows the number the server gives, written the Indian way', async () => { answer({ members: 125000 }); render(<PeopleCount look={look({ landingCounter: true })} />); expect(await screen.findByText('1,25,000+ people on LoopVib')).toBeInTheDocument(); });
  it('shows nothing below a thousand, on a wrong answer or when the server says no', async () => {
    for (const [j, ok] of [[{ members: null }, true], [{ members: '5000' }, true], [{ detail: 'Not found' }, false]] as const) { answer(j, ok); const { container, unmount } = render(<PeopleCount look={look({ landingCounter: true })} />); await waitFor(() => expect(fetch).toHaveBeenCalled()); await Promise.resolve(); expect(container).toBeEmptyDOMElement(); unmount(); }
  });
});
describe('language picker', () => {
  it('is not there while the switch is off or no language is marked as read', () => {
    for (const l of [look({}, { 'languages.reviewed': 'ta' }), look({ landingLanguages: true }), null]) { const { container, unmount } = render(<LangPicker look={l} />); expect(container).toBeEmptyDOMElement(); unmount(); }
  });
  it('lists English and only the languages staff marked; a picked language that is no longer marked falls back to English', () => {
    const l = look({ landingLanguages: true }, { 'languages.reviewed': 'ta, hi, <b>', 'ta:home.joinTitle': 'தமிழ்', 'te:home.joinTitle': 'తెలుగు' }); render(<LangPicker look={l} />);
    expect(screen.getAllByRole('option').map(o => (o as HTMLOptionElement).value)).toEqual(['en', 'ta', 'hi']);
    localStorage.setItem(LANG_KEY, 'ta'); expect(siteLang(l)).toBe('ta'); expect(say(l, 'home.joinTitle', 'Built')).toBe('தமிழ்'); expect(say(l, 'home.joinLead', 'Built')).toBe('Built');
    localStorage.setItem(LANG_KEY, 'te'); expect(siteLang(l)).toBe('en'); expect(say(l, 'home.joinTitle', 'Built')).toBe('Built');
  });
});
describe('creator stories', () => {
  it('is "not found" while off or empty, and shows only what staff typed, as text', async () => {
    const { Stories } = await import('../../src/pages/More'); const page = () => render(<MemoryRouter><Stories /></MemoryRouter>);
    state.look = look({}, { stories: 'Meena | I sell more.' }); let v = page(); expect(screen.queryByText('I sell more.')).toBeNull(); v.unmount();
    state.look = look({ landingStories: true }); v = page(); expect(screen.queryByText('In their own words.')).toBeNull(); v.unmount();
    state.look = look({ landingStories: true }, { stories: 'Meena | I sell <b>more</b>.\nno name here\n | no name' }); v = page();
    expect(screen.getByText('I sell <b>more</b>.')).toBeInTheDocument(); expect(screen.getByText('Meena')).toBeInTheDocument(); expect(v.container.querySelectorAll('blockquote')).toHaveLength(1);
  });
});
