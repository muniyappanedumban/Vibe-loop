/** Voice recording rules, with the recorder injected (test/recordCtl.test.ts). Covered by the vault pad, nothing is recorded or sent. */
export type RecDeps = { allow(): Promise<boolean>; begin(): Promise<void>; end(): Promise<string | null>; drop(uri: string): void; covered(): boolean; now(): number; maxSec(): number;
  onState(on: boolean): void; onDone(f: { uri: string; durationSec: number }): void; onError(m: string): void };
export function recordCtl(d: RecDeps) {
  let st: 'idle' | 'starting' | 'on' | 'stopping' = 'idle'; let began = 0; let gen = 0;
  const start = async () => {
    if (st !== 'idle' || d.covered()) return; st = 'starting'; const g = ++gen; const off = () => g !== gen || d.covered();
    try {
      const ok = await d.allow();                     // the permission dialog itself can lock the vault
      if (off()) return;
      if (!ok) return d.onError('Microphone permission is off');
      await d.begin();
      if (off()) { const u = await d.end().catch(() => null); if (u) d.drop(u); return; }
      began = d.now(); st = 'on'; d.onState(true);
    } catch (e: any) { if (!off()) d.onError(e?.message ?? 'Could not start recording'); }
    finally { if (st === 'starting') st = 'idle'; }
  };
  const stop = async (send = true) => {
    if (st === 'starting') gen++;                     // covered, or the finger lifted, while starting: never begins
    if (st !== 'on') return; st = 'stopping'; d.onState(false); const dur = (d.now() - began) / 1000;
    try {
      const uri = await d.end();
      if (send && !d.covered() && uri && dur >= 0.7) d.onDone({ uri, durationSec: Math.min(d.maxSec(), Math.round(dur * 10) / 10) });   // asked again: the cover may have come while stopping
      else { if (uri) d.drop(uri); if (send && !d.covered()) d.onError('Hold a little longer to record'); }
    } catch (e: any) { if (!d.covered()) d.onError(e?.message ?? 'Recording failed'); }
    finally { st = 'idle'; }
  };
  return { start, stop };
}
