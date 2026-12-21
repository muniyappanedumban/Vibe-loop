import { expect, it } from 'vitest';
import { appFile } from '../../src/pages/Download';
const ok = { file: 'LoopVib.apk', version: '1.1.0', date: '17 December 2026', bytes: 150000000, sha256: 'a'.repeat(64), android: 'Android 8' };
it('offers a file only with every fact, and only from our own folder', () => {
  expect(appFile(ok)).toEqual(ok);
  for (const bad of [null, {}, { ...ok, sha256: 'x' }, { ...ok, bytes: 0 }, { ...ok, version: '' }, { ...ok, file: 'https://other.example/a.apk' }, { ...ok, file: '../a.apk' }]) expect(appFile(bad)).toBeNull();
});
