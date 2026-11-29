const disk = new Map(); let slow = 0; const tick = () => slow ? new Promise(r => setTimeout(r, slow)) : Promise.resolve();
export const __disk = disk; export const __slow = ms => { slow = ms; };
let __fail = () => false; export const __failing = f => { __fail = f ?? (() => false); }; let rd = null; export const __reading = f => { rd = f; };   // f(key): undefined = as usual, or a promise to wait for (it may reject or never end)
const AS = { getAllKeys: async () => { await rd?.('*'); return [...disk.keys()].filter(k => !k.startsWith('S:')); }, getItem: async k => { await rd?.(k); await tick(); return disk.get(k) ?? null; }, setItem: async (k, v) => { const no = __fail(k, v); if (no) { if (no === 'hang') await new Promise(() => {}); throw new Error('storage ' + no); } disk.set(k, v); }, removeItem: async k => { disk.delete(k); } };
export const getItemAsync = async k => (await tick(), disk).get('S:' + k) ?? null, setItemAsync = async (k, v) => { const no = __fail(k, v); if (no) throw new Error('storage ' + no); disk.set('S:' + k, v); }, deleteItemAsync = async k => { disk.delete('S:' + k); };
export const Platform = { OS: 'ios', Version: 17, constants: {}, select: o => o.ios ?? o.default };
export const AppState = { currentState: 'active', addEventListener: () => ({ remove() {} }) };
export const addEventListener = () => () => {};
export const useFocusEffect = () => {}, useCallback = f => f, useEffect = () => {}, useState = x => [x, () => {}], useRef = x => ({ current: x }), useSyncExternalStore = (a, b) => b(), useDebugValue = () => {};
export const getRandomBytes = n => new Uint8Array(n).fill(7), getRandomBytesAsync = async n => new Uint8Array(n).fill(7);
export const Linking = {}, NativeModules = {}, Share = {}, Alert = {}, I18nManager = {}, Dimensions = { get: () => ({ width: 1, height: 1 }) }, StyleSheet = { create: x => x }, View = null, Text = null, Pressable = null, Image = null, Modal = null, Appearance = { getColorScheme: () => 'light', addChangeListener() {} }, Vibration = {}, File = class {}, Directory = class {}, Paths = {}, AccessibilityInfo = { addEventListener() {}, isReduceMotionEnabled: async () => false };
export const createContext = () => ({}), memo = x => x, useMemo = f => f(), useContext = () => null, useReducer = () => [0, () => {}], forwardRef = x => x, Fragment = null, useLayoutEffect = () => {};
export default new Proxy({ ...AS, addEventListener, useCallback, useEffect, useState, useRef, useSyncExternalStore, useDebugValue, createContext, memo }, { get: (t, k) => k in t ? t[k] : k === 'then' ? undefined : () => {} });
