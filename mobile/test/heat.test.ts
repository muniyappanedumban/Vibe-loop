jest.mock('expo', () => ({ requireOptionalNativeModule: () => ({ state: () => (globalThis as any).__heat }) }));
jest.mock('react-native', () => ({ Platform: { OS: 'android' } }));
jest.mock('../src/lib/config', () => ({ useConfig: { getState: () => ({ cfg: { features: {} } }) } }));
import { tooHot } from '../src/lib/heat';

test('off: never hot', () => { (globalThis as any).__heat = { level: 6, batteryC: 60 }; expect(tooHot()).toBe(false); expect(tooHot(false)).toBe(false); });
test('on: hot by level or battery, cool otherwise', () => {
  (globalThis as any).__heat = { level: 3, batteryC: 30 }; expect(tooHot(true)).toBe(true);
  (globalThis as any).__heat = { level: 0, batteryC: 46 }; expect(tooHot(true)).toBe(true);
  (globalThis as any).__heat = { level: 1, batteryC: 38 }; expect(tooHot(true)).toBe(false);
});
