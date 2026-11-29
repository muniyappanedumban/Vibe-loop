// One owner for the phone's audio session, with the native call injected so it can be tested (test/audioSession.test.ts).
// Why: the old code set "play through the speaker, even on silent" once per app run. Recording a voice note then switched the
// session to recording mode and nothing ever switched it back, so later videos and voice notes could play quietly or not at all.
export type AudioMode = { playsInSilentMode: boolean; allowsRecording: boolean };
export function audioSession(set: (m: AudioMode) => Promise<unknown>) {
  let mic = 0;   // recorders currently holding the microphone
  const playback = async () => { if (mic) return false; try { await set({ playsInSilentMode: true, allowsRecording: false }); return true; } catch { return false; } };
  return {
    /** Before any sound plays. Does nothing while a recorder or call holds the mic (it would cut the recording). */
    playback,
    beginRecording: async () => { mic++; try { await set({ playsInSilentMode: true, allowsRecording: true }); } catch (e) { mic--; throw e; } },
    endRecording: async () => { if (mic) mic--; await playback(); },
    holdMic: () => { mic++; let done = false; return () => { if (!done) { done = true; mic = Math.max(0, mic - 1); } }; },
  };
}
