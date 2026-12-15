import AVFoundation

/// A recorded voice note, cleaned on the phone with RNNoise: any sound file in, AAC (48 kHz, one channel) out.
enum NoteCleaner {
  struct Failed: Error {}
  static func clean(from: URL, to: URL, keep: Float) throws {
    let input = try AVAudioFile(forReading: from)
    guard let pcm = AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 48000, channels: 1, interleaved: true),
          let conv = AVAudioConverter(from: input.processingFormat, to: pcm), let state = vl_clean_new() else { throw Failed() }
    defer { vl_clean_free(state) }
    let output = try AVAudioFile(forWriting: to, settings: [AVFormatIDKey: kAudioFormatMPEG4AAC, AVSampleRateKey: 48000, AVNumberOfChannelsKey: 1, AVEncoderBitRateKey: 64000],
                                 commonFormat: .pcmFormatInt16, interleaved: true)
    let room = AVAudioFrameCount(VL_FRAME) * 50
    guard let read = AVAudioPCMBuffer(pcmFormat: input.processingFormat, frameCapacity: room), let got = AVAudioPCMBuffer(pcmFormat: pcm, frameCapacity: room),
          let piece = AVAudioPCMBuffer(pcmFormat: pcm, frameCapacity: room) else { throw Failed() }
    var left: [Int16] = []; var ended = false; var readError: Error?
    func write(_ all: Bool) throws {   // whole frames only; the rest waits for the next round
      if all { left += [Int16](repeating: 0, count: Int(VL_FRAME) * 2 - left.count % Int(VL_FRAME)) }   // RNNoise answers one frame late
      var at = 0
      while left.count - at >= Int(VL_FRAME) {
        let n = min(Int(room), (left.count - at) / Int(VL_FRAME) * Int(VL_FRAME))
        let p = piece.int16ChannelData![0]
        for i in 0..<n { p[i] = left[at + i] }
        vl_clean_i16(state, p, Int32(n), keep)
        piece.frameLength = AVAudioFrameCount(n); try output.write(from: piece); at += n
      }
      left.removeFirst(at)
    }
    while !ended {
      var err: NSError?
      let status = conv.convert(to: got, error: &err) { _, st in
        do { try input.read(into: read) } catch { if input.framePosition < input.length { readError = error } ; read.frameLength = 0 }
        if read.frameLength == 0 { st.pointee = .endOfStream; return nil }
        st.pointee = .haveData; return read
      }
      if let e = err ?? readError { throw e }
      if got.frameLength > 0 { left += UnsafeBufferPointer(start: got.int16ChannelData![0], count: Int(got.frameLength)) }
      ended = status == .endOfStream || status == .error || (status == .inputRanDry && got.frameLength == 0)
      try write(ended)
    }
  }
}
