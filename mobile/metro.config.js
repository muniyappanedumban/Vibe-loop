// Speed (vibeloop7, 22 Dec): with METRO_INLINE_REQUIRES=1 at build time a module's code runs the first time it is used,
// not at start-up (the phone app imports ~270 extra pages in screens/extras). Without the variable the build is as before.
const { getDefaultConfig } = require('expo/metro-config');
const config = getDefaultConfig(__dirname);
if (process.env.METRO_INLINE_REQUIRES === '1') {
  config.transformer.getTransformOptions = async () => ({ transform: { experimentalImportSupport: true, inlineRequires: true } });
}
module.exports = config;
