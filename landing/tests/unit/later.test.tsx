import { Suspense } from 'react';
import { render, screen } from '@testing-library/react';
import { later, preloadLater } from '../../src/lib/later';

/** 27 Dec (vibeloop11): every page but the home page is in its own file. Before the file is here the nearest Suspense shows its fallback;
 *  after preloadLater() the page renders at once, as the prerender and the tests need. */
describe('later', () => {
  it('shows the fallback until the file is here, then the page at once', async () => {
    let open: (m: { Page: () => React.ReactElement }) => void = () => {};
    const Page = later(() => new Promise<{ Page: () => React.ReactElement }>(r => { open = r; }), m => m.Page);
    const { unmount } = render(<Suspense fallback={<p>waiting</p>}><Page /></Suspense>);
    expect(screen.getByText('waiting')).toBeTruthy();
    open({ Page: () => <h1>Here</h1> });
    expect(await screen.findByText('Here')).toBeTruthy();
    unmount();
    render(<Suspense fallback={<p>waiting</p>}><Page /></Suspense>);
    expect(screen.getByText('Here')).toBeTruthy();                 // no fallback the second time
  });
  it('preloadLater fetches every registered page before any render', async () => {
    let n = 0;
    const A = later(() => { n++; return Promise.resolve({ A: () => <p>A here</p> }); }, m => m.A);
    await preloadLater();
    render(<Suspense fallback={<p>waiting</p>}><A /></Suspense>);
    expect(screen.getByText('A here')).toBeTruthy();
    expect(n).toBe(1);
  });
});
