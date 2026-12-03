// What a colour is called, for people who listen to the screen: "#FF6B4A" says nothing (test/colourKey.test.ts).
export type ColourKey = 'white' | 'black' | 'grey' | 'red' | 'orange' | 'yellow' | 'green' | 'teal' | 'blue' | 'purple' | 'pink';
export function colourKey(hex: string): ColourKey {
  const [r, g, b] = [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16) / 255); const hi = Math.max(r, g, b), lo = Math.min(r, g, b), d = hi - lo, light = (hi + lo) / 2;
  if (light > 0.93) return 'white'; if (light < 0.12) return 'black'; if (d < 0.12) return 'grey';
  const h = (60 * (hi === r ? (g - b) / d : hi === g ? (b - r) / d + 2 : (r - g) / d + 4) + 360) % 360;
  return h < 12 ? 'red' : h < 40 ? 'orange' : h < 68 ? 'yellow' : h < 160 ? 'green' : h < 188 ? 'teal' : h < 242 ? 'blue' : h < 290 ? 'purple' : h < 345 ? 'pink' : 'red';
}
