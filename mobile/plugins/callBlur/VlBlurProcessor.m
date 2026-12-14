// 1:1 call background blur on iPhone (features.callBackground1to1, OFF). Apple's Vision finds the person on the phone
// (iOS 15+); Core Image blurs the rest. Registered as "vlBlur" when the app loads; older iOS: the frame is sent as it is.
#import <Foundation/Foundation.h>
#import <CoreImage/CoreImage.h>
#import <Vision/Vision.h>
#import <WebRTC/WebRTC.h>
#if __has_include(<react-native-webrtc/ProcessorProvider.h>)
#import <react-native-webrtc/ProcessorProvider.h>
#else
#import "ProcessorProvider.h"
#endif

@interface VlBlurProcessor : NSObject<VideoFrameProcessorDelegate>
@end

@implementation VlBlurProcessor {
  CIContext *_ci; NSUInteger _n; CIImage *_mask;
}
+ (void)load { [ProcessorProvider addProcessor:[VlBlurProcessor new] forName:@"vlBlur"]; }
- (instancetype)init { if ((self = [super init])) { _ci = [CIContext contextWithOptions:nil]; } return self; }

- (RTCVideoFrame *)capturer:(RTCVideoCapturer *)capturer didCaptureVideoFrame:(RTCVideoFrame *)frame {
  if (@available(iOS 15.0, *)) {
    if (![frame.buffer isKindOfClass:[RTCCVPixelBuffer class]]) return frame;
    CVPixelBufferRef src = ((RTCCVPixelBuffer *)frame.buffer).pixelBuffer;
    if (_n++ % 3 == 0 || !_mask) {
      VNGeneratePersonSegmentationRequest *req = [VNGeneratePersonSegmentationRequest new];
      req.qualityLevel = VNGeneratePersonSegmentationRequestQualityLevelBalanced;
      req.outputPixelFormat = kCVPixelFormatType_OneComponent8;
      VNImageRequestHandler *h = [[VNImageRequestHandler alloc] initWithCVPixelBuffer:src options:@{}];
      if ([h performRequests:@[req] error:nil] && req.results.firstObject) _mask = [CIImage imageWithCVPixelBuffer:req.results.firstObject.pixelBuffer];
    }
    if (!_mask) return frame;
    CIImage *img = [CIImage imageWithCVPixelBuffer:src]; CGRect r = img.extent;
    CIImage *m = [_mask imageByApplyingTransform:CGAffineTransformMakeScale(r.size.width / _mask.extent.size.width, r.size.height / _mask.extent.size.height)];
    CIImage *bg = [[img imageByClampingToExtent] imageByApplyingGaussianBlurWithSigma:18]; bg = [bg imageByCroppingToRect:r];
    CIFilter *f = [CIFilter filterWithName:@"CIBlendWithMask"]; [f setValue:img forKey:kCIInputImageKey]; [f setValue:bg forKey:kCIInputBackgroundImageKey]; [f setValue:m forKey:kCIInputMaskImageKey];
    CVPixelBufferRef out = NULL;
    if (CVPixelBufferCreate(kCFAllocatorDefault, (size_t)r.size.width, (size_t)r.size.height, CVPixelBufferGetPixelFormatType(src), (__bridge CFDictionaryRef)@{(id)kCVPixelBufferIOSurfacePropertiesKey: @{}}, &out) != kCVReturnSuccess) return frame;
    [_ci render:f.outputImage toCVPixelBuffer:out];
    RTCCVPixelBuffer *b = [[RTCCVPixelBuffer alloc] initWithPixelBuffer:out]; CVPixelBufferRelease(out);
    return [[RTCVideoFrame alloc] initWithBuffer:b rotation:frame.rotation timeStampNs:frame.timeStampNs];
  }
  return frame;
}
@end
