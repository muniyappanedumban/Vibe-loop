import AVFoundation
import MediaToolbox

/// Equaliser and volume above normal for one player: a tap on the sound of what is playing. The sound of a live playlist (HLS) can't be reached on iOS: it plays as it is.
final class Tuner {
  private weak var player: AVPlayer?
  private var watch: NSKeyValueObservation?
  private let dsp = Dsp()
  private var on = false

  init(_ player: AVPlayer) {
    self.player = player
    watch = player.observe(\.currentItem, options: []) { [weak self] _, _ in DispatchQueue.main.async { self?.attach() } }   // the next video in the same player
  }
  func set(gains: [Int], volume: Double) {
    dsp.set(gains: gains, volume: Float(max(1, min(2, volume))))
    on = !(gains.allSatisfy { $0 == 0 } && volume <= 1); attach()
  }
  func release() { watch = nil; on = false; player?.currentItem?.audioMix = nil }

  private func attach() {
    guard let item = player?.currentItem else { return }
    if !on { if item.audioMix != nil { item.audioMix = nil }; return }
    if item.audioMix != nil { return }
    item.asset.loadTracks(withMediaType: .audio) { [weak self, weak item] tracks, _ in
      DispatchQueue.main.async {
        guard let self, let item, self.on, item.audioMix == nil, let track = tracks?.first, let tap = self.dsp.tap() else { return }
        let p = AVMutableAudioMixInputParameters(track: track); p.audioTapProcessor = tap
        let mix = AVMutableAudioMix(); mix.inputParameters = [p]; item.audioMix = mix
      }
    }
  }
}

/// Five peaking filters and a gain with a soft top. Settings are written on the main thread and picked up by the sound thread, which never waits for them.
private final class Dsp {
  static let hz: [Float] = [60, 170, 1000, 3000, 9000]   // the same five bands as the server (clear_sound.BANDS)
  struct Want { var gains: [Int]; var volume: Float }
  private var lock = os_unfair_lock_s()
  private var want = Want(gains: [0, 0, 0, 0, 0], volume: 1); private var fresh = true

  func set(gains: [Int], volume: Float) { os_unfair_lock_lock(&lock); want = Want(gains: gains, volume: volume); fresh = true; os_unfair_lock_unlock(&lock) }

  // Each tap has its own state: two items can overlap for a moment.
  final class Run {
    let dsp: Dsp
    var rate: Float = 48000; var usable = false; var interleaved = false; var volume: Float = 1; var started = false
    var co = [Float](repeating: 0, count: 25); var z = [Float](repeating: 0, count: 5 * 2 * 8)   // up to 8 channels
    init(_ d: Dsp) { dsp = d }

    func pick() {
      guard os_unfair_lock_trylock(&dsp.lock) else { return }
      let go = dsp.fresh || !started; let w = dsp.want; dsp.fresh = false; os_unfair_lock_unlock(&dsp.lock)
      if !go { return }
      started = true; volume = w.volume
      for b in 0..<5 {
        let f = min(Dsp.hz[b], rate * 0.45), a = powf(10, Float(w.gains[b]) / 40), o = 2 * Float.pi * f / rate, al = sinf(o) / (2 * 0.9), c = cosf(o), a0 = 1 + al / a
        co[b * 5] = (1 + al * a) / a0; co[b * 5 + 1] = -2 * c / a0; co[b * 5 + 2] = (1 - al * a) / a0; co[b * 5 + 3] = -2 * c / a0; co[b * 5 + 4] = (1 - al / a) / a0
      }
    }
    func work(_ p: UnsafeMutablePointer<Float>, _ n: Int, _ stride: Int, _ ch: Int) {
      if ch >= 8 { return }
      co.withUnsafeBufferPointer { c in z.withUnsafeMutableBufferPointer { z in
        for i in 0..<n {
          var x = p[i * stride]
          for b in 0..<5 { let k = b * 5, s = (ch * 5 + b) * 2; let y = c[k] * x + z[s]; z[s] = c[k + 1] * x - c[k + 3] * y + z[s + 1]; z[s + 1] = c[k + 2] * x - c[k + 4] * y; x = y }
          x *= volume; let m = abs(x)
          p[i * stride] = m > 0.8 ? copysignf(0.8 + 0.2 * tanhf((m - 0.8) / 0.2), x) : x
        }
      } }
    }
  }

  func tap() -> MTAudioProcessingTap? {
    var cb = MTAudioProcessingTapCallbacks(version: kMTAudioProcessingTapCallbacksVersion_0, clientInfo: Unmanaged.passRetained(Run(self)).toOpaque(),
      init: { _, info, out in out.pointee = info },
      finalize: { Unmanaged<Run>.fromOpaque(MTAudioProcessingTapGetStorage($0)).release() },
      prepare: { tap, _, format in
        let r = Unmanaged<Run>.fromOpaque(MTAudioProcessingTapGetStorage(tap)).takeUnretainedValue(), f = format.pointee
        r.rate = Float(f.mSampleRate); r.interleaved = f.mFormatFlags & kAudioFormatFlagIsNonInterleaved == 0
        r.usable = f.mFormatID == kAudioFormatLinearPCM && f.mFormatFlags & kAudioFormatFlagIsFloat != 0 && f.mBitsPerChannel == 32 && f.mSampleRate > 0; r.started = false
      },
      unprepare: nil,
      process: { tap, frames, _, list, outFrames, outFlags in
        guard MTAudioProcessingTapGetSourceAudio(tap, frames, list, outFlags, nil, outFrames) == noErr else { return }
        let r = Unmanaged<Run>.fromOpaque(MTAudioProcessingTapGetStorage(tap)).takeUnretainedValue(); if !r.usable { return }
        r.pick(); let n = Int(outFrames.pointee)
        for (i, b) in UnsafeMutableAudioBufferListPointer(list).enumerated() {
          guard let p = b.mData?.assumingMemoryBound(to: Float.self) else { continue }
          if r.interleaved { let k = Int(b.mNumberChannels); for c in 0..<k { r.work(p + c, n, k, c) } } else { r.work(p, n, 1, i) }
        }
      })
    var t: MTAudioProcessingTap?
    let ok = MTAudioProcessingTapCreate(kCFAllocatorDefault, &cb, kMTAudioProcessingTapCreationFlag_PostEffects, &t)
    if ok != noErr { Unmanaged<Run>.fromOpaque(cb.clientInfo!).release(); return nil }
    return t
  }
}
