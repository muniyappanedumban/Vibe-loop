#include <jni.h>
#include "vl_clean.h"
#define FN(n) JNIEXPORT JNICALL Java_app_loopvib_sound_VoiceCleaner_##n
jlong FN(make)(JNIEnv *e, jobject o) { return (jlong)(intptr_t)vl_clean_new(); }
void FN(drop)(JNIEnv *e, jobject o, jlong p) { vl_clean_free((VlClean *)(intptr_t)p); }
void FN(direct)(JNIEnv *e, jobject o, jlong p, jobject buf, jint bytes, jfloat keep) {
  short *pcm = (*e)->GetDirectBufferAddress(e, buf);
  if (pcm && bytes <= (*e)->GetDirectBufferCapacity(e, buf)) vl_clean_i16((VlClean *)(intptr_t)p, pcm, bytes / 2, keep);
}
void FN(array)(JNIEnv *e, jobject o, jlong p, jshortArray a, jint n, jfloat keep) {
  if (n > (*e)->GetArrayLength(e, a)) return;
  jshort *pcm = (*e)->GetShortArrayElements(e, a, NULL); if (!pcm) return;
  vl_clean_i16((VlClean *)(intptr_t)p, pcm, n, keep); (*e)->ReleaseShortArrayElements(e, a, pcm, 0);
}
