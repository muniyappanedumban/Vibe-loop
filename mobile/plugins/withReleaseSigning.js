// Expo config plugin: sign release builds with a real keystore when ANDROID_KEYSTORE_PATH is set
// (CI passes it). Without it, release builds keep Expo's default debug signing (local test builds).
const { withAppBuildGradle } = require('@expo/config-plugins');

const SIGNING = `
        release {
            if (System.getenv('ANDROID_KEYSTORE_PATH')) {
                storeFile file(System.getenv('ANDROID_KEYSTORE_PATH'))
                storePassword System.getenv('ANDROID_KEYSTORE_PASSWORD')
                keyAlias System.getenv('ANDROID_KEY_ALIAS')
                keyPassword System.getenv('ANDROID_KEY_PASSWORD')
            }
        }`;

module.exports = (config) =>
  withAppBuildGradle(config, (cfg) => {
    let g = cfg.modResults.contents;
    if (!g.includes("System.getenv('ANDROID_KEYSTORE_PATH')")) {
      g = g.replace(/signingConfigs \{\n(\s+debug \{[\s\S]*?\n\s+\})/, (m) => m + SIGNING);
      g = g.replace(
        /(release \{\n(?:\s*\/\/.*\n)*\s*)signingConfig signingConfigs\.debug/,
        "$1signingConfig System.getenv('ANDROID_KEYSTORE_PATH') ? signingConfigs.release : signingConfigs.debug"
      );
    }
    cfg.modResults.contents = g;
    return cfg;
  });
