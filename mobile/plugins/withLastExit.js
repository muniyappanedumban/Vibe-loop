// Config plugin: Android remembers why the app closed last time; plugins/lastExit/VlLastExit.kt writes it to a small file
// for lib/lastExit.ts. Android only, no package, nothing on screen.
const fs = require('fs'); const path = require('path');
const { withMainApplication, withDangerousMod } = require('expo/config-plugins');
const SRC = path.join(__dirname, 'lastExit', 'VlLastExit.kt');
const register = s => (s.includes('VlLastExit') ? s : s.replace(/super\.onCreate\(\)/, 'super.onCreate()\n    VlLastExit.begin(this)  // why the app closed last time'));
const inPackage = (kt, id) => kt.replace(/^package [^\n]+/, `package ${id}`);   // the package of this build (.staging too)
function withLastExit(config) {
  config = withMainApplication(config, c => { c.modResults.contents = register(c.modResults.contents); return c; });
  return withDangerousMod(config, ['android', async c => {
    const id = c.android?.package || 'app.loopvib.mobile';
    const dir = path.join(c.modRequest.platformProjectRoot, 'app/src/main/java', id.replace(/\./g, '/')); fs.mkdirSync(dir, { recursive: true });
    fs.writeFileSync(path.join(dir, 'VlLastExit.kt'), inPackage(fs.readFileSync(SRC, 'utf8'), id)); return c;
  }]);
}
module.exports = withLastExit;
module.exports._test = { register, inPackage };
