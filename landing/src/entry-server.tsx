import { StrictMode } from 'react';
import { renderToString } from 'react-dom/server';
import { StaticRouter } from 'react-router-dom';
import { AppRoutes } from './App';
export { structuredData } from './seo/structured';
export { llmsTxt, llmsFullTxt } from './seo/llms';

export function render(url: string) {
  return renderToString(<StrictMode><StaticRouter location={url}><AppRoutes /></StaticRouter></StrictMode>);
}
