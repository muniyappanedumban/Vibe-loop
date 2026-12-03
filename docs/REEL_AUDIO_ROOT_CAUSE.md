# Flick ("Reel") audio — root cause and fix

Status: FIX IN REVIEW (PR task/flick-audio-vibeloop1). Not QA_PASSED until the device matrix below is run.

## Report
"I play the reel audio and it is not coming." In the app, Reels are called **Flicks** (Glow → Flicks tab, `Motion` in `mobile/src/screens/Social.tsx`).

## Root cause (repository verified, client side)
1. `mobile/src/components/VideoClip.tsx` declared `muted = true` as the default, and **no caller ever passed `muted={false}`**.
   Every Flick, feed video, post-detail video and promo video was always muted, and there was no control to unmute.
2. The Flicks pager rendered several pages at once and each `VideoClip` autoplayed. Silent only because of (1);
   unmuting alone would have caused overlapping audio.
3. Players did not pause when the app went to the background or another screen opened over Flicks.
4. A later `muted` prop change was never applied to the player (only read in the setup callback).
5. No playback audio mode was set, so on iOS the ring/silent switch would also silence video.

The server path was not the cause: uploads are stored as-is, and video metadata stripping uses
`ffmpeg -map 0 -c copy` (`backend/app/media_privacy.py`), which keeps all streams including audio.
Still to confirm with ffprobe on a staging upload (QA case A1 below).

## Fix
- `mobile/src/lib/sound.ts`: one app-wide Flick sound setting, **on by default**, remembered with AsyncStorage;
  `ensurePlaybackMode()` sets `playsInSilentMode`.
- `VideoClip`: new `sound` prop (speaker button, accessible label/state) and `active` prop. The clip plays only when
  `active`, the app is in the foreground, and autoplay is on; otherwise it pauses. Mute changes apply live. Player paused on unmount.
- Flicks: only the visible page is `active`; paused while another screen is focused on top (comments, profile, chat).
- Post detail carousel: only the visible slide plays.
- Feed cards stay muted (several are visible at once); open the post or Flicks for sound.

## QA matrix (emulator run 2026-11-27, build 84f0eaf, vibeloop2)
| ID | Case | Result |
|---|---|---|
| A1 | ffprobe a staging-uploaded video: audio stream present after upload | NOT RUN |
| A2 | 20 Flicks in a row, sound on each, no overlap | **PASS (emulator)**: 6 seeded tone clips (220-660 Hz + silent). On each tone clip exactly one app AudioTrack is unmuted and routed to the speaker, with a different piid per clip; neighbours are preloaded but client-muted; non-video Flicks have 0 unmuted. Evidence: dumpsys log below, docs/evidence/studio-2026-11-27/a2-flicks-strip.jpg. Pitch itself not heard (emulator, no audio capture). |
| A3 | Fast swipe; open/close comments; background/foreground | **PASS (emulator, build 153 / develop 0a3f3e5)**: comments open pauses the clip (0 players started); closing resumes the same clip (one unmuted player). Background/foreground and tab switch PASS as before. Evidence: docs/evidence/studio-2026-11-27/b-comments-open.jpg |
| A4 | Mute, kill app, reopen: stays muted | **PASS (emulator, build 153)**: speaker toggle now taps (#165); muted → next clip stays muted → force-stop + relaunch → still muted ('Turn sound on', 0 unmuted players). Unmuting restores one player. Evidence: b-after-restart.jpg |
| A5 | Silent-source video plays without error | **PASS (emulator)**: p_b319e9ce1205 plays its picture with no error and 0 unmuted players. |
| A6 | Speaker, wired headset, Bluetooth (Android) | NOT RUN — needs a real phone |
| A7 | Web Chrome: sound after first tap (autoplay policy) | NOT RUN |

Out of scope here (separate tasks): music overlay mixing with separate volumes, music trim/fade, waveform.

### A2 evidence (emulator-5554, dumpsys audio, app uid 10212)
```
0  silent source         unmuted=[]          started=5
1  660 Hz                unmuted=[piid:223]  started=6
7  550 Hz                unmuted=[piid:247]  started=6
8  440 Hz                unmuted=[piid:231]  started=6
9  330 Hz                unmuted=[piid:239]  started=6
10 220 Hz                unmuted=[piid:255]  started=6
11 artwork Flick         unmuted=[]          started=5
home (background)        started=0
foreground               unmuted=[piid:407]  started=6
```
Observation: 5 neighbour players keep running muted (preload). That's fine for smooth swipes, but worth a later check on battery and data use on a real phone.
