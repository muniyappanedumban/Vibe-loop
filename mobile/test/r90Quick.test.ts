// R90 quick wins: pull-to-refresh on every scrolling screen; follow requests reachable from Pings.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { untr } from './untr';
import * as __fs from 'node:fs';
const __RFS = (path: Parameters<typeof __fs.readFileSync>[0], _enc?: unknown) => untr(String(__fs.readFileSync(path, 'utf8')));   // English text whether or not extract-strings ran
test('every Screen can pull to refresh (own loader or the account sync)', () => { const s = __RFS(new URL('../src/components/UI.tsx', import.meta.url), 'utf8'); assert.match(s, /const doRefresh = onRefresh \?\? \(require\('\.\.\/lib\/api'\)\.online\(\) \? \(\) => Promise\.all\(\[require\('\.\.\/lib\/sync'\)\.pullSync\(\), pullScreen\(key\)\]\)/); });
test('follow requests open from Pings for a private account', () => { assert.match(__RFS(new URL('../src/screens/System.tsx', import.meta.url), 'utf8'), /soc\.privacy\?\.privateAccount \? <Row icon="user" title="Follow requests".*navigate\('FollowRequests'\)/); });
