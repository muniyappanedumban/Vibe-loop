import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { SECTION_SWITCH, OPT_IN_ROUTES } from '../src/lib/sectionSwitches';
import { autoFill } from '../src/lib/smartFilters';
// The Studio and the editors on the phone (27 Dec, with backend/tests/test_doors_studio.py): off, or not told by the server = not drawn, and nothing is asked or asked for.
const src = (f: string) => readFileSync(`src/${f}.tsx`.replace('.ts.tsx', '.ts'), 'utf8');
// switch: file, the name it is read into, and the places that wait for it
const DOORS: [string, string, string, string[]][] = [
  ['editorTimelinePinch', 'screens/Create', 'pinchOn', ['...(pinchOn ? pinch.panHandlers : {})', 'const PX = pinchOn ? px : 12']],
  ['editorClipDrag', 'screens/Create', 'dragOn', ['...(dragOn && sel === c.id ? mover.panHandlers : {})']],
  ['audioWaveform', 'screens/AudioStudio', 'waveOn', ['if (!waveOn || !state.isRecording', '{waveOn && levels.length ?']],
  ['lensGrid', 'chat/screens/Parity', 'gridOn', ['{gridOn && grid && !shot ?', '{gridOn && !shot ?']],
  ['lensTapFocus', 'chat/screens/Parity', 'focusOn', ['...(focusOn ? { autofocus: af } : {})', '{focusOn && !shot ?', '{focusOn && !shot && focusAt ?']],
  ['insightsReachBars', 'screens/Insights', 'reachOn', ['{reachOn && d.topPosts.length ?']],
  ['flicksSoundPage', 'components/FlickParts', 'on', ['if (!on) return <>{children}</>;']],
  ['addYoursWall', 'components/StoryMore', 'wall', ['{wall ? <PhotoWall', '(wall ? chain.frames.slice(0, near) : chain.frames)']],
  ['captionStyles', 'screens/Studio', 'capMoves', ['...(capMoves ? MOVING.filter(']],
  ['captionStyles', 'components/VideoClip', 'moves', ['if (moves && isMoving(c.style)']],
  ['clipFeedPlus', 'screens/Social', 'plus', ['if (plus) return love.current?.love(', 'onTouchStart={plus ?']],
  ['hypeSlider', 'components/BlinkStickers', 'hype', ["if (s.kind === 'slider' && hype) return"]],
  ['flipCountdown', 'components/BlinkStickers', 'flip', ["if (s.kind === 'countdown' && flip) return", 'if (flip) body.tint = tint', "{kind === 'countdown' && flip ?"]],
  ['storyTurns', 'screens/Social', 'turns', ['(turns ? <StoryTurn']],
  ['swipeSplit', 'screens/PhotoWork', 'on', ['if (!on) return <Closed']],
  ['swipeSplit', 'screens/StudioHub', 'splitOn', ["route: splitOn ? 'SwipeSplit' : undefined"]],
  ['studioSafeZone', 'screens/StudioEditor', 'safe', ['<StudioSafe p={p} edit={edit} open={safe} />']],
  ['newPostRecents', 'components/RecentShots', 'on', ['if (on) void load(false)']],
  ['postBackground', 'screens/Studio', 'backOn', ['sendsInBack({ on: backOn,']],
  ['makeOneTap', 'screens/Studio', 'oneTap', ['{(oneTap || (simple && !tray.items.length))']],
  ['videoTools', 'screens/Studio', 'toolsOn', ["{toolsOn && mode === 'post' && isOnline ?"]],
  ['makeSwipe', 'screens/Studio', 'swipeOn', ['if (swipeOn) navigation.setOptions']],
  ['draftsRecovery', 'lib/drafts.ts', 'on', ['if (!on || !worthSaving) return;']],
  ['creatorCalendar', 'screens/PostMedia', 'calOn', ['{calOn && items && items.length ?']],
  ['comparePosts', 'screens/CreatorGrowth', 'canCompare', ['if (canCompare && route?.params?.compare === true)', 'if (canCompare && other)', '{canCompare && d ?']],
  ['loopStagePill', 'screens/Loops', 'stagesOn', ['{stagesOn ?']],
  ['quizTimer', 'screens/Games', 'timed', ['{timed ? <QuizTimer']],
  ['creatorHubCards', 'screens/CreatorHubCards', 'on', ["'/posts/scheduled', on)", "'/me/applications', on)", "'/me/earnings', on)", 'if (!on || !online()) return null;']],
  ['videoLooks', 'lib/videoLook.ts', 'on', ['if (!on) return null;']],
  ['videoFonts', 'lib/videoLook.ts', 'on', ["const k = on ? ("]],
];
for (const key of [...new Set(DOORS.map(d => d[0]))]) test(`${key}: only a clear yes opens it, and every place waits for it`, () => {
  for (const [, file, name, places] of DOORS.filter(d => d[0] === key)) {
    const s = src(file), read = new RegExp(`\\b${name} = (?:useSwitch\\('${key}'\\)|useConfig\\(\\w+ => \\((?:\\w+\\.cfg\\.features as any)\\)\\??\\.${key} === true\\))`);
    assert.match(s, read, `${file}: ${name}`); for (const p of places) assert.ok(s.includes(p), `${file}: ${p}`);
  }
});
test('a switch the phone was not told about counts as off', () => assert.match(src('lib/config.ts'), /useSwitch = \(key: string\) => useConfig\(s => \(s\.cfg\.features as any\)\?\.\[key\] === true\)/));
test('the pages of the makers stand behind their own switch', () => {
  for (const k of ['photoBooth', 'autoCollage', 'mirrorLens']) { assert.ok(OPT_IN_ROUTES.Engines[0].split('|').includes(k), k); assert.ok(src('screens/Engines').includes(`{ key: '${k}',`), k); }
  assert.match(src('screens/Engines'), /\[e\.key, \.\.\.\(e\.needs \?\? \[\]\)\]\.every\(k => \(c\.cfg\.features as any\)\?\.\[k\] === true\)/); assert.match(src('screens/Engines'), /\{on \? <Body [^>]*\/> : <OffNote/);
  assert.equal(SECTION_SWITCH.Scheduled, 'scheduledPosts'); assert.equal(SECTION_SWITCH.Emoji, 'vibeMoji');
  const gate = src('lib/meGate.ts'); for (const [r, k] of [['CreditAsks', 'creditRepost'], ['StudioExtras', 'studioExtras']]) assert.ok(gate.includes(`['${r}', '${k}']`), r);
});
test('leaving with changes asks only while its switch is on', () => assert.match(src('lib/unsaved.ts'), /features as any\)\?\.unsavedMore !== true \|\|[^\n]*\) return;\n\s+e\.preventDefault\(\);/));
test('photo words fill the place and the weather by themselves only when allowed', () => {
  assert.deepEqual(autoFill({}), { ...autoFill({}), time: false, place: false, weather: false }); assert.equal(autoFill({ sfAutoLocation: true }).place, true); assert.equal(autoFill({ sfAutoLocation: 'yes' }).place, false);
  assert.equal(autoFill({ sfWeatherInfo: true }).weather, false); assert.equal(autoFill({ sfWeatherInfo: true, weatherInfo: true }).weather, true);
});
test('the owner chooses, plays and removes the hello video; a visitor only plays it', () => {
  const s = src('components/ProfilePostMore'); assert.match(s, /\{mine && on\.iv \? <Btn/); assert.match(s, /play\(\{ key: `intro:/); assert.match(s, /right=\{mine \? <Btn small kind="ghost" title=\{\$t\(K \+ 'remove'/); assert.doesNotMatch(s, /sub=\{d\.intro\}/);
  assert.match(src('screens/EditProfile'), /<ProfileMore handle=\{p\.handle\} mine show=\{show\} \/>/);
});
