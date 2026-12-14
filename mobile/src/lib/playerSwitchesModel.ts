// R184 item 3: the player switches as a pure model (no imports), so a unit test can read it without the config store.
// Released keys (playerSpeedChip, playerAutoplay, playerSoundOn) default ON when missing: before the config loads, or from an
// older server that doesn't send them, today's behaviour stays. playerCaptions is NEW: OFF unless it is true.
export type PlayerSwitches = { speedChip: boolean; autoplay: boolean; soundOnDefault: boolean; captions: boolean };

export function switchesFrom(f: Record<string, unknown> | null | undefined): PlayerSwitches {
  const x = f ?? {};
  return {
    speedChip: x["playerSpeedChip"] !== false,
    autoplay: x["playerAutoplay"] !== false,
    soundOnDefault: x["playerSoundOn"] !== false,
    captions: x["playerCaptions"] === true,
  };
}
