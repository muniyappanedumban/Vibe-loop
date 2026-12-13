// R190: the website's phone pictures in the Skyline design. Used only while the admin has the website's Skyline on;
// a picture without a Skyline version keeps the one it has (today all 16 have one).
export const SKY_SHOTS: ReadonlySet<string> = new Set(['adforge-billing', 'adforge-create', 'create-studio', 'drift', 'festcraft', 'hidden-vault', 'hush-privacy', 'new-hood', 'new-loop', 'new-mood', 'notifications', 'onboarding', 'security', 'sos-lane', 'vibemoji', 'wellbeing']);
export function skyShot(src: string, on: boolean): string {
  if (!on) return src;
  const m = /^\/screens\/([a-z0-9-]+)\.jpg$/.exec(src);
  return m && SKY_SHOTS.has(m[1]) ? `/screens/skyline/${m[1]}.jpg` : src;
}
