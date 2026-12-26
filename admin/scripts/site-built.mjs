// The words the public website was built with, for the grey text in the boxes of Websites (src/pages/SiteLook.tsx, SiteParts.tsx): its questions and answers, the title and
// description of each page, and the texts staff can replace. Written from landing/src, never by hand:  npm run site:built   (test/siteParts.test.ts says when it is due)
import { readFile, readdir, writeFile } from 'node:fs/promises';
import '../test/resolve-ts.mjs';

const at = p => new URL('../../landing/src/' + p, import.meta.url);
export async function siteBuilt() {
  const { HOME_FAQ_TEXT, HELP_FAQ_TEXT } = await import(at('content/faqText.ts').href); const texts = {};
  for (const dir of ['pages/', 'components/']) for (const f of (await readdir(at(dir))).filter(x => x.endsWith('.tsx')).sort())
    for (const [, key, words] of (await readFile(at(dir + f), 'utf8')).matchAll(/say\(look, ["']([\w.]+)["'], ("(?:[^"\\]|\\.)*")\)/g)) texts[key] = JSON.parse(words);
  texts['home.heroTitle'] = 'Post loud. Talk quiet. Stay in the loop.';      // the one title that is drawn in three lines
  const short = q => ({ id: q.id, q: q.q, a: q.a });
  const pages = JSON.parse(await readFile(at('content/routes.json'), 'utf8')).filter(r => r.index && r.path !== '/').map(r => ({ path: r.path, title: r.title, description: r.description }));
  return { home: HOME_FAQ_TEXT.map(short), help: HELP_FAQ_TEXT.map(short), texts: Object.fromEntries(Object.entries(texts).sort(([a], [b]) => (a < b ? -1 : 1))), pages };
}
if (process.argv[1]?.endsWith('site-built.mjs')) {
  const built = await siteBuilt(); await writeFile(new URL('../src/siteBuilt.json', import.meta.url), JSON.stringify(built, null, 1) + '\n');
  console.log(`site words: ${built.home.length + built.help.length} questions, ${built.pages.length} pages, ${Object.keys(built.texts).length} texts`);
}
