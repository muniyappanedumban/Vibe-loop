import { expect, test } from 'vitest';
import { ANSWERS, questionsOf } from '../../src/content/answers';
import routes from '../../src/content/routes.json';
import { llmsFullTxt, llmsTxt } from '../../src/seo/llms';
import { structuredData } from '../../src/seo/structured';

const pages = Object.keys(ANSWERS).filter(p => p !== '/');
test('each main page has a short answer and 5 to 8 different questions', () => {
  for (const p of pages) {
    expect(routes.some(r => r.path === p), p).toBe(true); const q = questionsOf(p).map(x => x.q);
    expect(q.length, p).toBeGreaterThanOrEqual(5); expect(q.length, p).toBeLessThanOrEqual(8); expect(new Set([ANSWERS[p].ask, ...q]).size, p).toBe(q.length + 1);
  }
});
test('search machines get the questions the page shows, once', () => {
  for (const p of pages) {
    const faqs = structuredData(p, 'https://example.test').filter(x => x['@type'] === 'FAQPage'); expect(faqs.length, p).toBe(1);
    expect((faqs[0].mainEntity as { name: string }[]).map(x => x.name)).toEqual([ANSWERS[p].ask, ...questionsOf(p).map(x => x.q)]);
  }
  expect(JSON.stringify(structuredData('/', 'https://example.test'))).toContain('MobileApplication');
  for (const p of pages) { expect(llmsTxt('')).toContain(ANSWERS[p].short); expect(llmsFullTxt('')).toContain(questionsOf(p)[0].a); }
});
test('no price, number of people, award, rating claim or model word; every title and description once', () => {
  expect(JSON.stringify(ANSWERS)).not.toMatch(/₹|\bRs\b|\b20\d\d\b|lifetime|million|lakh|crore|award|best app|number one|#1|\bmodel\b/i);
  expect(new Set(routes.map(r => r.title)).size).toBe(routes.length); expect(new Set(routes.map(r => r.description)).size).toBe(routes.length);
  for (const r of routes.filter(x => pages.includes(x.path))) { expect(r.title.length, r.title).toBeLessThanOrEqual(65); expect(r.description.length, r.path).toBeLessThanOrEqual(175); }
});
