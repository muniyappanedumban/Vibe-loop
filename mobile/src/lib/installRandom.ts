import nacl from 'tweetnacl';
import { installRandom } from './secureRandom';
/** Runs when it is imported: index.ts imports it before everything that could need a key. */
export const randomSource = installRandom(nacl, (globalThis as any).expo?.uuidv4);
