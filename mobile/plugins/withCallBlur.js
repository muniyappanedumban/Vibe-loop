// Config plugin: native 1:1 call background blur (features.callBackground1to1, OFF; owner OK 13 Dec for ML Kit).
// Android: Google ML Kit selfie segmentation + plugins/callBlur/VlBlurProcessor.kt, registered in MainApplication.
// iOS: Vision (built in) + plugins/callBlur/VlBlurProcessor.m, which registers itself when loaded.
const fs = require('fs'); const path = require('path');
const { withAppBuildGradle, withMainApplication, withDangerousMod, withXcodeProject } = require('expo/config-plugins');
const MLKIT = "implementation 'com.google.mlkit:segmentation-selfie:16.0.0-beta6'";
const SRC = path.join(__dirname, 'callBlur');

const addDep = s => (s.includes('segmentation-selfie') ? s : s.replace(/dependencies\s*{/, m => `${m}\n    ${MLKIT}  // callBlur`));
const register = s => {
  if (s.includes('VlBlurFactory')) return s;
  s = s.replace(/^(package [^\n]+\n)/, '$1\nimport com.oney.WebRTCModule.videoEffects.ProcessorProvider\n');
  return s.replace(/super\.onCreate\(\)/, 'super.onCreate()\n    ProcessorProvider.addProcessor("vlBlur", VlBlurFactory())  // callBlur (switch OFF until an admin turns it on)');
};

// Kotlin sees a class without an import only inside the same package, so the file takes the package of this build (.staging too).
const inPackage = (kt, id) => kt.replace(/^package [^\n]+/, `package ${id}`);

function withCallBlur(config) {
  config = withAppBuildGradle(config, c => { c.modResults.contents = addDep(c.modResults.contents); return c; });
  config = withMainApplication(config, c => { c.modResults.contents = register(c.modResults.contents); return c; });
  config = withDangerousMod(config, ['android', async c => {
    const id = c.android?.package || 'app.loopvib.mobile', pkg = id.replace(/\./g, '/');
    const dir = path.join(c.modRequest.platformProjectRoot, 'app/src/main/java', pkg); fs.mkdirSync(dir, { recursive: true });
    fs.writeFileSync(path.join(dir, 'VlBlurProcessor.kt'), inPackage(fs.readFileSync(path.join(SRC, 'VlBlurProcessor.kt'), 'utf8'), id)); return c;
  }]);
  config = withDangerousMod(config, ['ios', async c => {
    fs.copyFileSync(path.join(SRC, 'VlBlurProcessor.m'), path.join(c.modRequest.platformProjectRoot, c.modRequest.projectName, 'VlBlurProcessor.m')); return c;
  }]);
  config = withXcodeProject(config, c => {
    const p = c.modResults, name = c.modRequest.projectName, file = `${name}/VlBlurProcessor.m`;
    if (!p.hasFile(file)) { const g = p.findPBXGroupKey({ name }) ?? p.findPBXGroupKey({ path: name }); p.addSourceFile(file, null, g); }
    return c;
  });
  return config;
}
module.exports = withCallBlur;
module.exports._test = { addDep, register, inPackage, MLKIT };
