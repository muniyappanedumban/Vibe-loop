// Speed (vibeloop7, 22 Dec): with METRO_INLINE_REQUIRES=1 at build time a module's code runs the first time it is used,
// not at start-up (the phone app imports ~270 extra pages in screens/extras). Without the variable the build is as before.
const { getDefaultConfig } = require('expo/metro-config');
const config = getDefaultConfig(__dirname);
if (process.env.METRO_INLINE_REQUIRES === '1') {
  config.transformer.getTransformOptions = async () => ({ transform: { experimentalImportSupport: true, inlineRequires: true } });
}
// Web only: drawings with the same gradient name on two pages must not share it (src/lib/svgWeb.tsx, vibeloop6, 27 Dec).
const own = require('path').join(__dirname, 'src/lib/svgWeb.tsx');
config.resolver.resolveRequest = (context, name, platform) => (platform === 'web' && name === 'react-native-svg' && context.originModulePath !== own ? { type: 'sourceFile', filePath: own } : context.resolveRequest(context, name, platform));
module.exports = config;
