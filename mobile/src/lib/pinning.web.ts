// Certificate pinning is native-only (lib/pinning.ts). On web the browser checks certificates, and the native
// module's async chunk failed there ("Requiring unknown module" on every load), so web gets this stub.
export { canonical, trusted } from './pinRule';
export async function startPinning(_apiUrl: string): Promise<void> {}
