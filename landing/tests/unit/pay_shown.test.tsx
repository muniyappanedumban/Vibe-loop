import { expect, it } from 'vitest';
import { payShown, readLook } from '../../src/lib/siteLook';
it('words about paying are seen only once the admin switched that kind on', () => {
  const l = (pay: unknown) => readLook([{ key: 'landing', pay }], 'landing', 1);
  for (const x of [null, l(undefined), l('ad_topup'), l([]), l(['subscription'])]) expect(payShown(x, 'ad_topup')).toBe(false);
  expect(payShown(l(['ad_topup']), 'ad_topup')).toBe(true);
});
