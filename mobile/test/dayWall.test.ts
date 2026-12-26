import test from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs';
import { forPhoto, forSky, midnight, shots } from '../src/engines/dayWall.ts'; import { sun } from '../src/engines/astro.ts';
const file = (f: string) => readFileSync(new URL(`../${f}`, import.meta.url), 'utf8'), KT = 'modules/loopvib-wall/android/src/main/java/app/loopvib/wall/';
test('eight moments of one day in India, in order and with the right height of the sun, in summer and winter, north and south', () => {
  for (const at of [[13, 80.2], [33.8, 75], [27.1, 88.6]] as [number, number][]) for (const ms of [Date.UTC(2026, 11, 26, 7), Date.UTC(2026, 5, 21, 20), Date.UTC(2026, 2, 21, 1)]) { const s = shots(ms, at); assert.deepEqual(s.map(x => x.file), ['dawn.png', 'rise.png', 'morning.png', 'noon.png', 'late.png', 'set.png', 'dusk.png', 'night.png']);
    s.forEach((x, i) => { assert.ok(Math.abs(sun(x.ms, at[0], at[1]).up - x.up) < 0.05, `${x.file} ${x.up}`); assert.ok(x.ms >= midnight(ms) && x.ms <= midnight(ms) + 86_400_000); if (i) assert.ok(x.ms > s[i - 1]!.ms); }); }
});
test('the wallpaper is told no place of the person, only what it needs', () => {
  const at: [number, number] = [11, 78.4], s = forSky(shots(Date.UTC(2026, 11, 26), at), at, 12, false, 5); assert.deepEqual(Object.keys(s).sort(), ['fps', 'frames', 'lat', 'lng', 'stamp', 'still']); assert.deepEqual(Object.keys(s.frames![0]!).sort(), ['file', 'up', 'way']); assert.equal(forPhoto(at, 0, true, 5).photo, 'photo.jpg');
  const ok = new RegExp('^' + file(KT + 'WallRules.kt').match(/Regex\("(.*)"\)/)![1]!.replace(/\\\\/g, '\\') + '$'); for (const f of [...s.frames!.map(x => x.file), 'photo.jpg', 'film.mp4']) assert.match(f, ok); for (const f of ['../x.png', 'a/b.png', 'wall.json', '.png']) assert.doesNotMatch(f, ok);
});
test('the phone side: only the phone may start it, off until it is set, no internet, still when the battery is low', () => {
  const m = file('modules/loopvib-wall/android/src/main/AndroidManifest.xml'); assert.equal((m.match(/<service /g) ?? []).length, 2); assert.equal((m.match(/enabled="false"[^>]*BIND_WALLPAPER/g) ?? []).length, 2); assert.doesNotMatch(m, /uses-permission/);
  for (const f of ['SkyWall', 'FilmWall', 'WallStore', 'LoopvibWallModule', 'WallRules']) assert.doesNotMatch(file(`${KT}${f}.kt`), /java\.net|http|LocationManager/); assert.match(file(KT + 'SkyWall.kt'), /WallStore\.rest/); assert.match(file(KT + 'FilmWall.kt'), /WallStore\.rest/); assert.match(file(KT + 'FilmWall.kt'), /setVolume\(0f, 0f\)/);
  const page = file('src/engines/LiveWall.tsx'), mod = file(KT + 'LoopvibWallModule.kt'); for (const f of ['can', 'now', 'put', 'rules', 'open']) { assert.match(mod, new RegExp(`Function\\("${f}"\\)`)); assert.match(page, new RegExp(`N\\??\\.${f}\\(`)); } assert.equal(JSON.parse(file('modules/loopvib-wall/expo-module.config.json')).android.modules[0], 'app.loopvib.wall.LoopvibWallModule');
  assert.match(file('App.tsx'), /LiveWall: needs\('liveWallpaper', LiveWall\)/); assert.match(file('src/lib/meGate.ts'), /\['LiveWall', 'liveWallpaper'\]/); assert.match(file('src/screens/MeSections.tsx'), /route: 'LiveWall'[^\n]*needs: 'liveWallpaper'/);
});
