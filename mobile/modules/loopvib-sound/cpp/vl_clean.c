#include "vl_clean.h"
#include "rnnoise/rnnoise.h"
#include <stdlib.h>
#include <string.h>

struct VlClean { DenoiseState *st; float last[VL_FRAME]; };

VlClean *vl_clean_new(void) {
  VlClean *c = calloc(1, sizeof(VlClean)); if (!c) return NULL;
  c->st = rnnoise_create(NULL); if (!c->st) { free(c); return NULL; }
  return c;
}
void vl_clean_free(VlClean *c) { if (c) { rnnoise_destroy(c->st); free(c); } }
void vl_clean_i16(VlClean *c, short *pcm, int samples, float keep) {
  float in[VL_FRAME], out[VL_FRAME];
  if (!c || !pcm) return;
  for (int at = 0; at + VL_FRAME <= samples; at += VL_FRAME) {
    for (int i = 0; i < VL_FRAME; i++) in[i] = pcm[at + i];
    rnnoise_process_frame(c->st, out, in);
    for (int i = 0; i < VL_FRAME; i++) {   /* RNNoise answers one frame late: mix with the same moment of the original */
      float v = out[i] * (1 - keep) + c->last[i] * keep;
      pcm[at + i] = (short)(v > 32767 ? 32767 : v < -32768 ? -32768 : v);
    }
    memcpy(c->last, in, sizeof(in));
  }
}
