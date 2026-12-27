// Owner 27 Dec: "3 times blink, 3 different screens, one grey screen", and +91 with the Indian flag in front of the number.
import { test } from 'node:test'; import assert from 'node:assert/strict'; import { readFileSync } from 'node:fs'; import { createRequire } from 'node:module';
import { keepIdent, numberLike, showsCode } from '../src/lib/signIdent.ts';
const src = (p: string) => readFileSync(new URL(`../${p}`, import.meta.url), 'utf8');
const P = createRequire(import.meta.url)('../plugins/withCalmStart.js')._test;
test('the phone and the app draw the same picture: colour, sun and size', () => {
  const g = src('src/components/StartGround.tsx');
  assert.ok(g.includes(`blue: '${P.BLUE}', ring: ${P.RING_DP}`)); assert.ok(src('src/components/BrandMark.tsx').includes(`fill="${P.SUN}"`));
  assert.ok(P.FILES['drawable/vl_start.xml'].includes(P.BLUE) && P.FILES['values-v31/vl_start.xml'].includes(`windowSplashScreenBackground">${P.BLUE}`));
  assert.equal(JSON.parse(src('app.json')).expo.splash.backgroundColor, P.BLUE); assert.ok(JSON.parse(src('app.json')).expo.plugins.includes('./plugins/withCalmStart'));
  assert.doesNotMatch(g, /from '[^']*(tokens|config)'/);      // index.ts loads it before the look is put on
});
test('the template\'s grey placeholder is gone from the start style, once, also when the build runs again', () => {
  const x = '<resources>\n  <style name="AppTheme" parent="T">\n  </style>\n  <style name="Theme.App.SplashScreen" parent="AppTheme">\n    <item name="android:windowBackground">@drawable/splashscreen_logo</item>\n  </style>\n</resources>';
  const a = P.styled(x); assert.doesNotMatch(a, /splashscreen_logo/); assert.equal(a.split('@drawable/vl_start').length, 2); assert.equal(P.styled(a), a); assert.match(P.styled('<resources>\n</resources>'), /vl_start/);
  const k = P.begins('setTheme(R.style.AppTheme);\n    super.onCreate(null)\n'); assert.match(k, /super\.onCreate\(null\)\n    VlCalmStart\.begin\(this\)/); assert.equal(P.begins(k), k);
});
test('no empty window: the start picture stands while the look is read, and one view covers the app until its first page is drawn', () => {
  assert.match(src('index.ts'), /createElement\(App \?\? StartGround\)/); const a = src('App.tsx');
  assert.match(a, /if \(!ready\) return framed\(null\)/); assert.match(a, /return framed\(\s*<SafeAreaProvider initialMetrics=/); assert.match(a, /requestAnimationFrame\(\(\) => setDrawn\(true\)\)/);
  assert.match(src('src/components/LaunchSplash.tsx'), /most = 4000/); assert.match(src('src/screens/Onboarding.tsx'), /useState\(\(\) => [^\n]*places\?\.\['both\.onboarding_splash'\] === true\)/);      // no second loading page for a signed-out person; a page that never reports does not keep a person out
});
test('+91 stands in front of a number and of nothing, not beside an email, an @ID or another country', () => {
  for (const v of ['', '98765', '98765 43210']) assert.equal(showsCode(v), true, v);
  for (const v of ['a', 'you@mail.com', '@krish', '98kri', '+1 555 010 9999']) assert.equal(showsCode(v), false, v);
  assert.equal(numberLike('1.2'), false);
});
test('a pasted number loses the code that is there already; everything else stays letter for letter', () => {
  for (const v of ['+91 98765 43210', '+919876543210', '919876543210', '098765 43210', '91-98765-43210']) assert.equal(keepIdent(v), '98765 43210', v);
  for (const v of ['9198', '9876543210', '98765 43210', 'you@mail.com', '@krish.1', '2-4@mail.com', '+1 555 010 9999']) assert.equal(keepIdent(v), v, v);
  assert.equal(keepIdent('+'), ''); assert.equal(keepIdent('+91 '), ''); assert.equal(keepIdent('+91 9'), '9');
});
test('every number field has the flag, and a pasted +91 number is not cut', () => {
  for (const f of ['screens/SignIn', 'screens/NewSignIn', 'screens/SkySignIn', 'screens/PhoneFirst', 'components/PhoneField']) assert.ok(src(`src/${f}.tsx`).includes('<CountryCode '), f);
  for (const f of ['screens/PhoneFirst', 'components/PhoneField']) assert.ok(!src(`src/${f}.tsx`).includes('maxLength={11}'), f);
});
test('the code boxes move only where motion is allowed, and never take a touch', () => {
  const b = src('src/components/CodeBox.tsx'); assert.equal(b.split("useMotion('both.sign_in_otp_boxes')").length, 3);
  for (const f of ['SignIn', 'SkySignIn', 'PhoneFirst']) assert.ok(src(`src/screens/${f}.tsx`).includes('<CodeShake wrong=') && src(`src/screens/${f}.tsx`).includes('<CodeBox key={i}'), f);
  assert.match(src('src/components/CodeEntry.tsx'), /pointerEvents="none"[^\n]*\{children\}/);
  for (const p of ['src/lib/motionCatalogue.json', '../backend/app/data/motion_catalogue.json']) assert.match(src(p), /"both\.signin_title_rise"[^}]*"default":\s*true/);
});
