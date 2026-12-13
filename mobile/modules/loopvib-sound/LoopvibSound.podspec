Pod::Spec.new do |s|
  s.name           = 'LoopvibSound'
  s.version        = '1.0.0'
  s.summary        = 'Clear sound: headphones, equaliser while watching, voice clean-up on the phone'
  s.license        = 'BSD-3-Clause (RNNoise) and proprietary'
  s.author         = 'Dendo'
  s.homepage       = 'https://loopvib.dendoadd.in'
  s.platforms      = { :ios => '16.4' }
  s.source         = { :git => '' }
  s.static_framework = true
  s.swift_version  = '5.9'
  s.dependency 'ExpoModulesCore'
  s.source_files   = 'ios/**/*.swift', 'cpp/**/*.{c,h}'
  s.public_header_files = 'cpp/vl_clean.h'
  s.pod_target_xcconfig = { 'DEFINES_MODULE' => 'YES', 'USE_HEADERMAP' => 'NO' }   # with a header map, <stdlib.h> is found as folly's Stdlib.h
end
