import { StrictMode } from 'react';
import { prerender } from 'react-dom/static';
import { StaticRouter } from 'react-router-dom';
import { AppRoutes, preloadPages } from './App';
export { structuredData } from './seo/structured';
export { llmsTxt, llmsFullTxt } from './seo/llms';

/** The whole page as HTML, with every page's file already fetched (prerender waits for what suspends, renderToString would write the fallback). */
export async function render(url: string): Promise<string> {
  await preloadPages();
  // progressiveChunkSize: React writes a finished Suspense part bigger than 12.8 KB as a hidden block plus a small script that moves it into
  // place; a whole page is bigger than that, and a static file wants the words in place without a script, so no size moves a part out.
  const { prelude } = await prerender(<StrictMode><StaticRouter location={url}><AppRoutes /></StaticRouter></StrictMode>, { progressiveChunkSize: 1 << 30 });
  return new Response(prelude).text();
}
