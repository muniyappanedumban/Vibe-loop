// What Live Lens may show and send. Every slow result (a capture, a magic filter, a send) belongs to one shot and one
// pick; one that arrives after Retake, after another pick or after "Original" is dropped, so a discarded photo is never sent.
export type Shot = { id: number; uri: string; magicUrl: string | null };
export type LiveShotState = { shot: Shot | null; capturing: boolean; magic: string | null; sending: boolean };
export type Ticket = { shot: number; pick: number };

export class LiveShot {
  private s: LiveShotState = { shot: null, capturing: false, magic: null, sending: false };
  private shots = 0; private pick = 0;
  private changed: (s: LiveShotState) => void;
  constructor(changed: (s: LiveShotState) => void = () => {}) { this.changed = changed; }
  get state() { return this.s; }
  private set(p: Partial<LiveShotState>) { this.s = { ...this.s, ...p }; this.changed(this.s); }
  /** One capture at a time, and none while a photo is on screen. */
  startCapture(): boolean { if (this.s.capturing || this.s.shot) return false; this.set({ capturing: true }); return true; }
  captured(uri: string | null | undefined) { this.set({ capturing: false, ...(uri && !this.s.shot ? { shot: { id: ++this.shots, uri, magicUrl: null } } : {}) }); }
  retake(): boolean { if (this.s.sending) return false; this.pick++; this.set({ shot: null, magic: null }); return true; }
  startMagic(filter: string): (Ticket & { uri: string }) | null {
    const { shot, magic, sending } = this.s; if (!shot || magic || sending) return null;
    this.set({ magic: filter }); return { shot: shot.id, pick: ++this.pick, uri: shot.uri };
  }
  isCurrent(t: Ticket) { return this.s.shot?.id === t.shot && this.pick === t.pick; }
  /** url null = it failed: what was on screen stays. False = the result is late and was dropped. */
  endMagic(t: Ticket, url: string | null): boolean {
    if (!this.isCurrent(t)) return false;
    this.set({ magic: null, ...(url ? { shot: { ...this.s.shot!, magicUrl: url } } : {}) }); return true;
  }
  /** A photo filter made a new photo on this phone (or your own one is back). It takes the place of `from` only if that is still the one on screen. */
  swap(from: string, uri: string): boolean { const { shot, magic, sending } = this.s; if (!shot || shot.uri !== from || magic || sending) return false; this.pick++; this.set({ shot: { ...shot, uri, magicUrl: null } }); return true; }
  original() { if (this.s.sending || !this.s.shot) return; this.pick++; this.set({ magic: null, shot: { ...this.s.shot, magicUrl: null } }); }
  /** `seen` = the photo drawn when Send was tapped. Null when that is no longer the current one, a filter is still being made or a send is running. */
  startSend(seen: Shot | null): Shot | null { const { shot, magic, sending } = this.s; if (!shot || seen !== shot || magic || sending) return null; this.set({ sending: true }); return shot; }
  /** After a failed send (or on coming back) it can be tried again; a sent photo stays locked until the screen closes. */
  endSend() { this.set({ sending: false }); }
}

// "Use for a Drop": the photo goes to Create through memory, once. Not through the route, where a link could name any file.
export type DropPhoto = { uri: string; magicUrl: string | null; lens: string };
let waiting: DropPhoto | null = null;
export const handOver = (p: DropPhoto) => { waiting = p; };
export const takeHandOver = (): DropPhoto | null => { const p = waiting; waiting = null; return p; };
