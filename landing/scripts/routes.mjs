import { readFileSync } from 'node:fs';
export const ROUTES = JSON.parse(readFileSync(new URL('../src/content/routes.json', import.meta.url), 'utf8'));
