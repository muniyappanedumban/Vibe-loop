import { describe, expect, it } from 'vitest';
import { cleanPromo, cleanPromos, ownPictures } from '../../src/components/WebPromo';

describe('Campaign Mirror on the public site', () => {
  it('draws nothing without a labelled campaign', () => {
    for (const d of [null, {}, { item: null }, { item: { title: 'x' } }, { item: { title: ' ', label: 'Sponsored' } }]) expect(cleanPromo(d)).toBeNull();
  });
  it('every banner that is on, in order and once; an older server sends one', () => {
    const i = (id: string, t = id) => ({ id, label: 'Promoted · Shop', title: t });
    expect(cleanPromos({ item: i('a'), items: [i('b'), i('a'), i('b'), i('c', ' ')] }).map(p => p.id)).toEqual(['b', 'a']);
    expect(cleanPromos({ item: i('a') }).map(p => p.id)).toEqual(['a']); expect(cleanPromos({ item: null, items: [] })).toEqual([]); expect(cleanPromos(null)).toEqual([]);
  });
  it('keeps the label and only an https button', () => {
    const i = { id: 'p', label: 'Sponsored · Shop', title: 'Hi', text: 't', cta: { label: 'Go', url: 'javascript:alert(1)' } };
    expect(cleanPromo({ item: i })).toMatchObject({ label: 'Sponsored · Shop', cta: null });
    expect(ownPictures({ media: { kind: 'image', url: '/media/aa11.webp' }, frames: [{ kind: 'image', url: '/media/bb22.png', alt: 'A shop', title: 'Open now' }, { kind: 'image', url: 'https://elsewhere.example/x.png' }] })).toEqual([{ url: '/media/aa11.webp', alt: '', title: '' }, { url: '/media/bb22.png', alt: 'A shop', title: 'Open now' }]);
    expect(ownPictures({ media: { kind: 'video', url: '/media/aa11.mp4' } })).toEqual([]);
    expect(cleanPromo({ item: { ...i, cta: { label: 'Go', url: 'https://a.in' } } })?.cta?.url).toBe('https://a.in');
  });
});
