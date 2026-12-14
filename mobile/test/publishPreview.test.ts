// R187 section 18: the per-destination preview is a route behind publishRules (OFF), and its refusals use the same table.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const src = (p: string) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');

test('PublishPreview is registered as a route behind the publishRules switch', () => {
  assert.match(src('App.tsx'), /PublishPreview: needs\('publishRules', PublishPreview\)/);
});

test('the destinations are Feed, Profile grid, Story, Flicks and Drift, with Drift following the Drop rule', () => {
  const s = src('src/screens/PublishPreview.tsx');
  for (const l of ['Feed', 'Profile grid', 'Story', 'Videos', 'Drift']) assert.match(s, new RegExp(`label: '${l}'`));
  assert.match(s, /key: 'drift', label: 'Drift', kind: 'post'/);
  assert.match(s, /publishProblem\(kind, \{ photos, videos \}\)/);
});

test('Flicks refuse photos and anything but one video', () => {
  assert.match(src('src/lib/publishRules.ts'), /A video post takes one video and no photos\./);
  assert.match(src('src/screens/PublishPreview.tsx'), /publishProblem\(kind, \{ photos, videos \}\)/);
});

test('the photo card uses the real renderers: EditedMedia with CanvasText and CanvasDrawing, as the Glow post does', () => {
  const s = src('src/screens/PublishPreview.tsx');
  assert.match(s, /<EditedMedia /);
  assert.match(s, /<CanvasText stickers=/);
  assert.match(s, /<CanvasDrawing drawing=/);
  assert.match(src('src/screens/Social.tsx'), /<EditedMedia uri=\{mediaUri\(p\.mediaUrl\)!\}.*<CanvasText stickers=/);
});
