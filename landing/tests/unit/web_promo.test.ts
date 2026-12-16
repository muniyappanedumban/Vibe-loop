import { describe, expect, it } from 'vitest';
import { cleanPromo, ownPictures } from '../../src/components/WebPromo';

describe('Campaign Mirror on the public site', () => {
  it('draws nothing without a labelled campaign', () => {
    for (const d of [null, {}, { item: null }, { item: { title: 'x' } }, { item: { title: ' ', label: 'Sponsored' } }]) expect(cleanPromo(d)).toBeNull();
  });
  it('keeps the label and only an https button', () => {
    const i = { id: 'p', label: 'Sponsored · Shop', title: 'Hi', text: 't', cta: { label: 'Go', url: 'javascript:alert(1)' } };
    expect(cleanPromo({ item: i })).toMatchObject({ label: 'Sponsored · Shop', cta: null });
    expect(ownPictures({ media: { kind: 'image', url: '/media/aa11.webp' }, frames: [{ kind: 'image', url: '/media/bb22.png', alt: 'A shop', title: 'Open now' }, { kind: 'image', url: 'https://elsewhere.example/x.png' }] })).toEqual([{ url: '/media/aa11.webp', alt: '', title: '' }, { url: '/media/bb22.png', alt: 'A shop', title: 'Open now' }]);
    expect(ownPictures({ media: { kind: 'video', url: '/media/aa11.mp4' } })).toEqual([]);
    expect(cleanPromo({ item: { ...i, cta: { label: 'Go', url: 'https://a.in' } } })?.cta?.url).toBe('https://a.in');
  });
});
