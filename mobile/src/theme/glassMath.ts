// R190 glass: expo-blur strength (0-100) from the token's px radius. Pure (tested), no React Native import.
export const blurIntensity = (px: number) => Math.max(0, Math.min(100, Math.round(px * 2.5)));
