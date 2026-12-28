// Owner's phone, 29 Dec 2026 (.coord/PHONE_FAULTS_29DEC.md, faults 1, 2, 5, 8): the rules of the repairs, so that they stay.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = (f: string) => readFileSync(f, 'utf8');

test('faults 1 and 2: a finger on a video of the row reaches the row, and the clip in sight starts when the row has come to rest', () => {
  const vc = read('src/components/VideoClip.tsx'), pm = read('src/screens/PostMedia.tsx');
  assert.match(vc, /pointerEvents=\{paged \? 'none' : 'auto'\}/, 'the video picture takes no finger in a row: the row and the card get it, as on a photo');
  assert.match(pm, /active=\{active && i === play\} paged=\{many\}/, 'one clip plays: the one on the page the row rests on');
  assert.match(pm, /rest\.current = setTimeout\(\(\) => setPlay\(i\), CAROUSEL_REST_MS\)/, 'the timer always ends in the page in sight: the second video cannot stay silent');
  assert.match(pm, /onMomentumScrollEnd=\{onRest\}/); assert.match(pm, /Math\.max\(0, Math\.min\(items\.length - 1,/, 'a pull past the end names no page that is not there');
  assert.match(pm, /if \(i !== idx\) \{ setIdx\(i\); onIndex\?\.\(i\); \}/, 'the dots and 1\/2 follow the finger at once');
  assert.match(pm, /const many = items\.length > 1, word = items\[idx\]\?\.kind === 'video' \? 'Video' : 'Photo';/);
});

test('fault 8: the + tab hears every visit itself and hands on what it holds now', () => {
  const s = read('src/screens/MakeStart.tsx');
  assert.doesNotMatch(s, /useFocusEffect/, 'a focus effect takes a visit for the last one when the tab never heard that it lost the screen');
  assert.match(s, /useEffect\(\(\) => \{ go\(\); return navigation\.addListener\('focus', go\); \}, \[navigation, go\]\);/);
  assert.match(s, /handed\.current = route\?\.params;/); assert.match(s, /const params = \{ \.\.\.\(handed\.current \?\? \{\}\) \};/);
  assert.match(s, /if \(Date\.now\(\) - last\.current < TO_CAMERA_GAP_MS \|\| !navigation\.isFocused\(\)\) return;/, 'the first picture and its focus event are one visit');
  assert.match(s, /\(navigation\.getParent\(\) \?\? navigation\)\.navigate\('NewPost', params\)/);
});

test('fault 5 and the owner\'s yes of 29 Dec: one-tap camera, comments over the post and slim pages are on, each still a switch a person can turn off', () => {
  const s = read('../backend/app/r171_make.py');
  assert.match(s, /BASE\["features"\]\.setdefault\("snapFirst", True\);/); assert.match(s, /for _k in \("commentSheet", "slimPages"\): BASE\["features"\]\.setdefault\(_k, True\);/);
  assert.match(s, /_FC\.USER_OFF \|= \{"snapFirst"\}/); assert.match(s, /_FC\.USER_OFF \|= \{_k\}/);
});

test('fault 9: back on the picture asks, back on the question closes it; the question is the last thing drawn, over everything', () => {
  const s = read('src/components/SnapReview.tsx');
  assert.match(s, /'hardwareBackPress', \(\) => \{ if \(sure\) setSure\(false\); else if \(!p\.busy\) setSure\(true\); return true; \}\); return \(\) => b\.remove\(\); \}, \[p\.busy, sure\]\)/);
  assert.match(s, /label=\{\$t\(K \+ 'again', 'Take another one'\)\} onPress=\{\(\) => \{ if \(!p\.busy\) setSure\(true\); \}\}/);
  assert.ok(s.lastIndexOf('{sure ? <View accessibilityViewIsModal') > s.lastIndexOf('onPress={p.onShare}'), 'the question stands after the bar with Share');
  assert.match(s, /\$t\(K \+ 'drop', 'Leave it and go to the camera'\), p\.onDrop/);
});
