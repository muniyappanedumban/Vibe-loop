// Config plugin: a smaller Android app (17 Dec 2026: 230 MB with the engine of RAJI on the phone). Two things:
// 1. llama.rn brings seven copies of its engine, one per kind of processor, and picks one when it starts (RNLlama.java tries the best one first and goes on to the next when a copy is
//    missing). Kept: dotprod (phones since about 2018), v8 (every older 64-bit phone) and the general one it always loads. The others are only a little faster on a few new phones.
// 2. The native libraries are packed in the file, so the download is smaller; the phone unpacks them when it installs the app.
const { withAppBuildGradle, withGradleProperties } = require('expo/config-plugins');
const OUT = ['v8_2', 'v8_2_i8mm', 'v8_2_dotprod_i8mm', 'v8_2_dotprod_i8mm_hexagon_opencl'];
const libs = OUT.flatMap(v => [`**/librnllama_${v}.so`, `**/librnllama_jni_${v}.so`]);
const MARK = '// smaller app (plugins/withSmallApk.js)';
const block = `\n${MARK}\nandroid {\n    packagingOptions { jniLibs { excludes += [${libs.map(x => `'${x}'`).join(', ')}] } }\n    androidResources { ignoreAssetsPattern '!.svn:!.git:!.ds_store:!*.scc:!CVS:!thumbs.db:!picasa.ini:!*~:!ggml-hexagon' }\n}\n`;
const gradle = s => (s.includes(MARK) ? s : s + block);
const props = l => [...l.filter(x => x.key !== 'expo.useLegacyPackaging'), { type: 'property', key: 'expo.useLegacyPackaging', value: 'true' }];
module.exports = config => {
  config = withAppBuildGradle(config, c => { c.modResults.contents = gradle(c.modResults.contents); return c; });
  return withGradleProperties(config, c => { c.modResults = props(c.modResults); return c; });
};
module.exports._test = { gradle, props, OUT };
