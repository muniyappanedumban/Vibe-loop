import { Platform } from 'react-native';
/** Where the Sealed v3 engine can run (web today). Apart from machine.ts so that the chat store can ask without loading the engine. */
export const sealedSupported = () => Platform.OS === 'web' && typeof WebAssembly !== 'undefined';
