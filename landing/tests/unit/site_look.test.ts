import { HOME_PARTS, LANG_KEY, NAV_WORDS, homeParts, markLang, navKey, pageHidden, pageWords, questionsFor, readLook, safeLink, say, sectionOff, shownFeatures, siteOpen, withText, word } from '../../src/lib/siteLook';
import { HELP_FAQ_TEXT, HOME_FAQ_TEXT } from '../../src/content/faqText';
const EQ = (a: unknown, b: unknown) => expect(a).toEqual(b);

const D = [{ key: 'landing', look: { banner: { text: ' New  offer ', link: '/help', until: 100 }, header: [{ text: 'Docs', link: 'https://example.in/a' }, { text: 'Bad', link: 'javascript:alert(1)' }], footer: [], note: 'n', title: 't', description: '', hideFromSearch: true } }];
test('the look staff set is read; a banner ends on time; only safe links stay', () => {
  const l = readLook(D, 'landing', 99)!;
  EQ(l.banner, { text: 'New offer', link: '/help' }); EQ(readLook(D, 'landing', 100)!.banner, null); EQ(l.header, [{ text: 'Docs', link: 'https://example.in/a' }]); EQ(l.hideFromSearch, true);
  for (const bad of ['//evil.in', '/\\evil.in', 'http://x.in', 'data:x', 'https://u:p@x.in', 'https://x.in:8', ' /a', 5, null]) EQ(safeLink(bad), '');
  for (const none of [null, {}, [], [{ key: 'landing' }], 'x', D.map(x => ({ ...x, key: 'other' }))]) EQ(readLook(none, 'landing', 1), null);
  EQ(readLook([{ key: 'landing', look: {} }], 'landing', 1), { banner: null, header: [], footer: [], note: '', title: '', description: '', hideFromSearch: false, hidePages: [], off: [] });
});

test('R160: staff hide landing pages; only the pages that may be hidden count', () => {
  const l = readLook([{ key: 'landing', look: { hidePages: ['features', 'privacy', 'login', 7, 'about'] } }], 'landing', 1)!;
  EQ(l.hidePages, ['features', 'about']); EQ(pageHidden(l, 'features'), true); EQ(pageHidden(l, 'privacy'), false); EQ(pageHidden(null, 'features'), false);
});

describe('B30: landing text from admin, the built text otherwise', () => {
  const answer = [{ key: 'landing', look: { texts: { 'home.heroLead': '  Two sides,\n one app.  ', 'home.ecoTitle': '' }, features: { glow: { tagline: 'Be seen', summary: '' } }, hideFeatures: ['hoods', 3] } }];
  const look = readLook(answer, 'landing', 0);
  it('uses staff text where set, and the built text where not', () => {
    expect(say(look, 'home.heroLead', 'built')).toBe('Two sides, one app.');
    expect(say(look, 'home.ecoTitle', 'built')).toBe('built');      // empty = as built
    expect(say(null, 'home.heroLead', 'built')).toBe('built');      // no answer yet = as built
  });
  it('changes only the parts of a feature staff wrote, and hides only named slugs', () => {
    const fs = [{ slug: 'glow', tagline: 'Glow', summary: 'All of Glow' }, { slug: 'hoods', tagline: 'Hoods', summary: 'Crowds' }];
    expect(shownFeatures(look, fs)).toEqual([{ slug: 'glow', tagline: 'Be seen', summary: 'All of Glow' }]);
    expect(withText(null, fs[1])).toBe(fs[1]);
  });
});

test('parts switched off on the Switch Desk: contact, login and signup are hidden pages; tour, faq and other apps are parts; unknown names are ignored', () => {
  const l = readLook([{ key: 'landing', off: ['contact', 'faq', 'privacy', 3] }], 'landing', 1)!;
  EQ(l.off, ['contact', 'faq']); EQ(pageHidden(l, 'contact'), true); EQ(pageHidden(l, 'login'), false); EQ(pageHidden(l, 'privacy'), false);
  EQ(sectionOff(l, 'faq'), true); EQ(sectionOff(l, 'tour'), false); EQ(sectionOff(null, 'faq'), false);
  EQ(readLook([{ key: 'landing' }], 'landing', 1), null);      // nothing set and nothing off: the site as built
});

test('R190: the website wears Skyline only when the server says so', async () => {
  const { applySkyline } = await import('../../src/lib/siteLook');
  const on = readLook([{ key: 'landing', skyline: true }], 'landing', 1)!; const off = readLook([{ key: 'landing', look: {} }], 'landing', 1)!;
  expect(on.skyline).toBe(true); expect(off.skyline).toBeUndefined(); expect(readLook([{ key: 'web', skyline: true }], 'landing', 1)).toBeNull();
  const root = { dataset: {} as Record<string, string | undefined> };
  applySkyline(on, root); expect(root.dataset.skyline).toBe('on'); applySkyline(off, root); expect('skyline' in root.dataset).toBe(false); applySkyline(null, root);
});

test('a link to another website shows only while the server lists that website as open', () => {
  EQ(siteOpen([{ key: 'landing' }, { key: 'adsPortal', url: 'https://x.in/ads/' }], 'adsPortal'), true);
  for (const none of [[{ key: 'landing' }], [], null, {}, 'x']) EQ(siteOpen(none, 'adsPortal'), false);
});

test('the line beside the logo and the tagline: as built, staff words, or not shown', async () => {
  const { brandLine } = await import('../../src/lib/siteLook'); const l = (v: string) => readLook([{ key: 'landing', look: { texts: { 'brand.maker': v } } }], 'landing', 1);
  EQ(brandLine(null, 'brand.maker'), 'A product of DENDO'); EQ(brandLine(l(''), 'brand.maker'), 'A product of DENDO'); EQ(brandLine(l('Made by us'), 'brand.maker'), 'Made by us'); EQ(brandLine(l('-'), 'brand.maker'), '');
  EQ(brandLine(null, 'brand.tagline').length > 0, true);
});

describe('S9.41, S9.43, S9.46: parts of the home page, questions and search words from the admin', () => {
  const look = (l: Record<string, unknown>, more = {}) => readLook([{ key: 'landing', look: l, ...more }], 'landing', 1);
  it('as built while staff set nothing; staff\'s order and hidden parts otherwise; unknown names are no parts', () => {
    EQ(homeParts(null), HOME_PARTS); EQ(homeParts(look({})), HOME_PARTS); EQ(homeParts(look({ homeOrder: ['hero', 7], homeHide: ['menu'] })), HOME_PARTS);
    const l = look({ homeOrder: ['faq', 'inside', 'main', 'who', 'safety', 'ads', 'learn', 'offers', 'how', 'values', 'lang', 'get', 'join'], homeHide: ['who', 'values'] });
    EQ(homeParts(l), ['faq', 'inside', 'main', 'safety', 'travel', 'ads', 'learn', 'offers', 'how', 'lang', 'get', 'join']);      // travel is newer than this order: it stands behind the part it was built behind
    EQ(homeParts(look({}, { off: ['faq'] })).includes('faq'), false);
  });
  it('questions: staff\'s words and own questions, without the hidden ones; a link stays inside safe addresses', () => {
    const built = [{ id: 'what', q: 'What is it?', a: 'An app.' }, { id: 'ride', q: 'A ride?', a: 'NXA Ride.' }];
    const l = look({ hideFaq: ['ride'], faqWords: { what: { q: '', a: 'Two sides.' } }, questions: [{ q: 'Free?', a: 'Yes.', link: 'javascript:alert(1)', page: 'home' }, { q: 'Bill?', a: 'In Hush.', link: '/help', linkText: '', page: 'help' }, { q: 'Half' }] });
    EQ(questionsFor(l, 'home', built), [{ id: 'what', q: 'What is it?', a: 'Two sides.' }, { q: 'Free?', a: 'Yes.' }]);
    EQ(questionsFor(l, 'help', []), [{ q: 'Bill?', a: 'In Hush.', link: { to: '/help', label: 'Read more' } }]); EQ(questionsFor(null, 'home', built), built);
  });
  it('every built-in question has its own short name, which staff use', () => {
    const ids = [...HOME_FAQ_TEXT, ...HELP_FAQ_TEXT].map(x => x.id); EQ(new Set(ids).size, ids.length); for (const id of ids) expect(id).toMatch(/^[a-z0-9][a-z0-9-]{1,40}$/);
  });
  it('search words belong to one page', () => {
    const l = look({ title: 'Home', pages: { '/features/hush': { title: 'Hush', description: '', hide: false }, '/press': { hide: true }, '/x': {} } });
    EQ(pageWords(l, '/'), { title: 'Home', description: '', hide: false }); EQ(pageWords(l, '/features/hush')?.title, 'Hush'); EQ(pageWords(l, '/press')?.hide, true); EQ(pageWords(l, '/x'), null); EQ(pageWords(null, '/'), null);
  });
});

describe('landingLanguages: a picked language marks only its own words', () => {
  const look = { live: { landingLanguages: true }, texts: { 'languages.reviewed': 'ta', 'ta:home.heroTitle': 'ஒரே செயலி', 'home.ecoTitle': 'Staff English' } } as any;
  afterEach(() => { localStorage.removeItem(LANG_KEY); document.body.innerHTML = ''; });
  it('the page stays English; an element that is wholly in the picked language says so', () => {
    localStorage.setItem(LANG_KEY, 'ta'); const before = document.documentElement.lang;
    const ta = say(look, 'home.heroTitle', 'Built title'), en = say(look, 'home.ecoTitle', 'Built'), built = say(look, 'home.joinTitle', 'Built join');
    EQ([ta, en, built], ['ஒரே செயலி', 'Staff English', 'Built join']);
    document.body.innerHTML = `<main><h1>${ta}</h1><h2>${en}</h2><h3>${built}</h3><p id="mixed">${ta} <a href="/x">More</a></p><p id="own" lang="hi">${ta}</p><div><span>${ta}</span></div></main>`;
    markLang(document.body, look);
    const lang = (s: string) => document.querySelector(s)!.getAttribute('lang');
    EQ([lang('h1'), lang('h2'), lang('h3'), lang('#mixed'), lang('#own'), lang('span'), lang('div')], ['ta', null, null, null, 'hi', 'ta', null]);
    EQ(document.documentElement.lang, before);      // the whole page is never given the picked language: most of it is English
  });
  it('English picked, the part switched off, or a language staff did not review: nothing is marked', () => {
    for (const [code, l] of [['en', look], ['ta', { ...look, live: {} }], ['ml', look]] as const) {
      localStorage.setItem(LANG_KEY, code); const said = say(l, 'home.heroTitle', 'Built title'); EQ(said, 'Built title');
      document.body.innerHTML = `<h1>ஒரே செயலி</h1><h2>${said}</h2>`; markLang(document.body, l); EQ(document.querySelectorAll('[lang]').length, 0);
    }
  });
  it('menu and footer words: each English label has its own key; a reviewed language gives its word, English stays as built', () => {
    EQ([navKey('Safety & privacy'), navKey('Is LoopVib working?'), navKey('Our other apps')], ['nav.safety_and_privacy', 'nav.is_loopvib_working', 'nav.our_other_apps']);
    EQ(new Set(NAV_WORDS.map(navKey)).size, NAV_WORDS.length);
    const l = { ...look, texts: { ...look.texts, 'ta:nav.features': 'அம்சங்கள்', 'nav.help': 'Staff English' } };
    localStorage.setItem(LANG_KEY, 'ta'); EQ([word(l, 'Features'), word(l, 'Help'), word(l, 'Contact')], ['அம்சங்கள்', 'Staff English', 'Contact']);
    localStorage.setItem(LANG_KEY, 'en'); EQ(word(l, 'Features'), 'Features');
  });
});
