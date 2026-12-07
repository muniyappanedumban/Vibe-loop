import { test } from 'node:test';
import assert from 'node:assert/strict';
import { firstPicture } from '../src/firstPicture.ts';
test("a creative's picture uses the owner's signed link, else the plain one", () => {
  assert.equal(firstPicture([{ url: '/media/a.png', view: '/media/a.png?sig=x' }]), '/media/a.png?sig=x');
  assert.equal(firstPicture([{ url: '/media/a.png' }]), '/media/a.png');
  assert.equal(firstPicture([]), undefined); assert.equal(firstPicture(undefined), undefined);
});
