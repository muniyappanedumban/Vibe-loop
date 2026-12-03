// Expo's own preset (what is used without this file), plus the in-app text size (Curated 041).
module.exports = api => { api.cache(true); return { presets: ['babel-preset-expo'], plugins: ['./scripts/babel-text-size.js'] }; };
