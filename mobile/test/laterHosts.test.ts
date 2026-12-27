import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const app = readFileSync(new URL('../App.tsx', import.meta.url), 'utf8');

test('the helpers that are not part of the first picture mount a moment after the first page stands (6 s at most without it)', () => {
  assert.ok(app.includes("setTimeout(() => setLater(true), drawn ? 900 : 6000)"));
  for (const h of ['TourNow', 'LocationConsentHost', 'SnapShotHost', 'AdsAboutHost', 'WellbeingNudge', 'KindNudge', 'AnnouncementHost', 'LiveShareHost', 'HelpHost', 'WalkHost', 'RingHost', 'InAppHost', 'PromoInterstitial', 'AskQuality', 'SlowNetworkPill', 'UpdateNote', 'MaintenanceSoon', 'PartyWindow'])
    assert.match(app, new RegExp(`later \\? (<>)?(<[A-Za-z]+[^\\n]*?)?<${h}[ /]`), h + ' waits for the first page');
});

test('what the first moment needs does not wait: consent, keys, calls, locks, dialogs, links, the player', () => {
  for (const h of ['ConsentGate', 'KeyHost', 'CallHost', 'GateOverlay', 'PrivacyCover', 'AppLockOverlay', 'DialogHost', 'FlashHost', 'LinkSheetHost', 'PlayerHost', 'StepUpHost', 'MenuHost'])
    assert.ok(!new RegExp(`later \\? [^\\n]*<${h}[ /]`).test(app), h + ' must not wait');
});
