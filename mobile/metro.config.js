// Journey 1 (21 Dec): start faster. Modules run when first used instead of all at start-up (inline requires).
const { getDefaultConfig } = require('expo/metro-config');
const config = getDefaultConfig(__dirname);
const base = config.transformer.getTransformOptions;
config.transformer.getTransformOptions = async (...a) => {
  const o = base ? await base(...a) : {};
  return { ...o, transform: { ...(o.transform || {}), experimentalImportSupport: false, inlineRequires: true } };
};
module.exports = config;
