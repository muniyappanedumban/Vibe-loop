// RNNoise (Xiph, BSD licence in rnnoise/COPYING) for one voice at 48 kHz. `keep` = how much of the original stays (0 = none, 1 = all).
#ifndef VL_CLEAN_H
#define VL_CLEAN_H
#ifdef __cplusplus
extern "C" {
#endif
#define VL_FRAME 480
typedef struct VlClean VlClean;
VlClean *vl_clean_new(void);
void vl_clean_free(VlClean *c);
/** In place; whole 10 ms frames only, samples left over are untouched. */
void vl_clean_i16(VlClean *c, short *pcm, int samples, float keep);
#ifdef __cplusplus
}
#endif
#endif
