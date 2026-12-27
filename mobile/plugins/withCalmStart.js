// Config plugin (owner, 27 Dec: "3 times blink, 3 different screens, one grey"): one start picture from the tap to the first page.
// Without expo-splash-screen nothing reads app.json's "splash", so every app so far opened on the build template's own placeholder:
// grey circles on lines, then a white window. This writes our blue ground with the ring instead; src/components/StartGround.tsx draws the same one.
const fs = require('fs'); const path = require('path');
const { withMainActivity, withDangerousMod } = require('expo/config-plugins');
const BLUE = '#2F6BFF', SUN = '#FFB21E', RING_DP = 86;      // the same three as START in src/components/StartGround.tsx
const ART = `<path android:strokeColor="#FFFFFF" android:strokeWidth="6.5" android:strokeLineCap="round" android:pathData="M48.914,25.844 A18,18 0 1,1 27.347,14.612"/>
    <path android:fillColor="${SUN}" android:pathData="M32,24.5 A7.5,7.5 0 1,1 32,39.5 A7.5,7.5 0 1,1 32,24.5 Z"/>`;
const vector = (dp, box, shift) => `<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="${dp}dp" android:height="${dp}dp" android:viewportWidth="${box}" android:viewportHeight="${box}">
  <group android:translateX="${shift}" android:translateY="${shift}">
    ${ART}
  </group>
</vector>
`;
// Android 12+ draws its own first picture: an icon 288 dp wide in the middle. The ring in it keeps its 86 dp, so nothing jumps.
const BOX = +(288 * 64 / RING_DP).toFixed(3), SHIFT = +((BOX - 64) / 2).toFixed(3);
const FILES = {
  'drawable/vl_ring.xml': vector(RING_DP, 64, 0),
  'drawable/vl_ring_icon.xml': vector(288, BOX, SHIFT),
  'drawable/vl_start.xml': `<?xml version="1.0" encoding="utf-8"?>
<layer-list xmlns:android="http://schemas.android.com/apk/res/android">
  <item><color android:color="${BLUE}"/></item>
  <item android:width="${RING_DP}dp" android:height="${RING_DP}dp" android:gravity="center" android:drawable="@drawable/vl_ring"/>
</layer-list>
`,
  'values-v31/vl_start.xml': `<?xml version="1.0" encoding="utf-8"?>
<resources>
  <style name="Theme.App.SplashScreen" parent="AppTheme">
    <item name="android:windowBackground">@drawable/vl_start</item>
    <item name="android:windowSplashScreenBackground">${BLUE}</item>
    <item name="android:windowSplashScreenAnimatedIcon">@drawable/vl_ring_icon</item>
  </style>
</resources>
`,
};
const styled = xml => {
  if (!xml.includes('name="Theme.App.SplashScreen"')) return xml.replace('</resources>', '  <style name="Theme.App.SplashScreen" parent="AppTheme">\n    <item name="android:windowBackground">@drawable/vl_start</item>\n  </style>\n</resources>');
  return xml.replace(/(<style name="Theme\.App\.SplashScreen"[^>]*>)([\s\S]*?)(<\/style>)/, (_, a, b, z) => a + b.replace(/\s*<item name="android:windowBackground">[^<]*<\/item>/, '') .trimEnd() + '\n    <item name="android:windowBackground">@drawable/vl_start</item>\n  ' + z);
};
const begins = s => (s.includes('VlCalmStart') ? s : s.replace(/super\.onCreate\((null|savedInstanceState)\)/, m => `${m}\n    VlCalmStart.begin(this)  // the start picture stays until the app has drawn`));
const inPackage = (kt, id) => kt.replace(/^package [^\n]+/, `package ${id}`);
// iOS: the same ground and ring in the launch page
const board = s => s.replace(/<color key="backgroundColor" systemColor="systemBackgroundColor"\/>/, '<color key="backgroundColor" red="0.18431" green="0.41961" blue="1" alpha="1" colorSpace="custom" customColorSpace="sRGB"/>').replace(/<image name="SplashScreenLogo"[^>]*\/>/, `<image name="SplashScreen" width="${RING_DP}" height="${RING_DP}"/>`);

function withCalmStart(config) {
  config = withMainActivity(config, c => { c.modResults.contents = begins(c.modResults.contents); return c; });
  config = withDangerousMod(config, ['android', async c => {
    const root = path.join(c.modRequest.platformProjectRoot, 'app/src/main'), id = c.android?.package || 'app.loopvib.mobile';
    for (const [f, text] of Object.entries(FILES)) { const p = path.join(root, 'res', f); fs.mkdirSync(path.dirname(p), { recursive: true }); fs.writeFileSync(p, text); }
    const styles = path.join(root, 'res/values/styles.xml'); fs.writeFileSync(styles, styled(fs.readFileSync(styles, 'utf8')));
    const dir = path.join(root, 'java', id.replace(/\./g, '/')); fs.mkdirSync(dir, { recursive: true });
    fs.writeFileSync(path.join(dir, 'VlCalmStart.kt'), inPackage(fs.readFileSync(path.join(__dirname, 'calmStart', 'VlCalmStart.kt'), 'utf8'), id)); return c;
  }]);
  return withDangerousMod(config, ['ios', async c => {
    const app = path.join(c.modRequest.platformProjectRoot, c.modRequest.projectName || ''), sb = path.join(app, 'SplashScreen.storyboard'); if (!fs.existsSync(sb)) return c;
    fs.writeFileSync(sb, board(fs.readFileSync(sb, 'utf8')));
    const set = path.join(app, 'Images.xcassets/SplashScreen.imageset'); fs.mkdirSync(set, { recursive: true });
    fs.copyFileSync(path.join(__dirname, '../assets/start-ring.png'), path.join(set, 'ring.png'));
    fs.writeFileSync(path.join(set, 'Contents.json'), JSON.stringify({ images: [{ idiom: 'universal', filename: 'ring.png', scale: '3x' }], info: { version: 1, author: 'expo' } })); return c;
  }]);
}
module.exports = withCalmStart;
module.exports._test = { styled, begins, inPackage, board, FILES, BLUE, SUN, RING_DP };
