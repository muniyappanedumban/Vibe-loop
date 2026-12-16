import AVFoundation
import ExpoModulesCore

public class LoopvibSoundModule: Module {
  private var watcher: NSObjectProtocol?
  private var last = ""
  private var tuners = NSMapTable<AVPlayer, Tuner>.weakToStrongObjects()

  private func headset() -> String {
    let t = AVAudioSession.sharedInstance().currentRoute.outputs.map { $0.portType }
    if t.contains(where: { [.headphones, .usbAudio].contains($0) }) { return "wired" }
    return t.contains(where: { [.bluetoothA2DP, .bluetoothHFP, .bluetoothLE].contains($0) }) ? "bluetooth" : "none"
  }
  private func stopWatching() { if let w = watcher { NotificationCenter.default.removeObserver(w) }; watcher = nil }

  public func definition() -> ModuleDefinition {
    Name("LoopvibSound")
    Events("onHeadset")
    OnStartObserving {
      self.last = self.headset()
      self.watcher = NotificationCenter.default.addObserver(forName: AVAudioSession.routeChangeNotification, object: nil, queue: .main) { [weak self] _ in
        guard let self else { return }
        let now = self.headset()
        if now != self.last { self.last = now; self.sendEvent("onHeadset", ["headset": now]) }
      }
    }
    OnStopObserving { self.stopWatching() }
    OnDestroy { self.stopWatching() }

    // calls: iOS cleans the voice itself in a call; "Strong" is Apple's Voice Isolation, which only the person can choose (micModes)
    Function("can") { ["watch": true, "calls": false, "notes": true, "micModes": true] }
    Function("headset") { self.headset() }
    Function("setStrong") { (_: Bool) in }
    Function("openMicModes") { () -> Bool in
      DispatchQueue.main.async { AVCaptureDevice.showSystemUserInterface(.microphoneModes) }
      return true
    }
    AsyncFunction("tune") { (player: SharedRef<AVPlayer>, gains: [Int], volume: Double) in
      guard gains.count == 5 else { return }
      let p = player.ref
      let t = self.tuners.object(forKey: p) ?? Tuner(p)
      self.tuners.setObject(t, forKey: p)
      t.set(gains: gains.map { max(-8, min(8, $0)) }, volume: volume)
    }.runOnQueue(.main)
    AsyncFunction("untune") { (player: SharedRef<AVPlayer>) in
      self.tuners.object(forKey: player.ref)?.release()
      self.tuners.removeObject(forKey: player.ref)
    }.runOnQueue(.main)
    AsyncFunction("cleanNote") { (uri: URL, keep: Double) -> String in
      let out = FileManager.default.temporaryDirectory.appendingPathComponent("clean-\(UUID().uuidString).m4a")
      do { try NoteCleaner.clean(from: uri, to: out, keep: Float(max(0, min(1, keep)))) } catch { try? FileManager.default.removeItem(at: out); throw error }
      return out.absoluteString
    }
  }
}
