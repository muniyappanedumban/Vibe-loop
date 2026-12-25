// A person's own change that the server refused must be said: these four looked done and weren't.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const src = (f: string) => readFileSync(`src/${f}`, 'utf8');
test('clearing searches, rating help, the feed dial and unmuting a Mood say when they fail', () => {
  for (const [f, path] of [['screens/Connect.tsx', "call('DELETE', `/me/search-history"], ['screens/Hub.tsx', "/rate`, { stars: n }"], ['components/Signature.tsx', "call('PUT', '/me/feed-dial'"], ['chat/screens/HushSettings.tsx', "call('DELETE', `/me/mood-mutes/"]]) {
    const s = src(f), i = s.indexOf(path); assert.ok(i > 0, path);
    assert.match(s.slice(i, i + 420).split('.catch(')[1], /^\(?e(: any)?\)? => (\{ setD|setHistErr|show)/, path);
  }
});

// UX lane 6 (owner 26 Dec, smoother everywhere): these changes looked done when the server refused them.
test('muting, undo, reply in chat, pet book saves, Hush cards and quotes say when they fail', () => {
  for (const [f, path] of [
    ['screens/Social.tsx', "'/me/content-prefs', { module: 'glow', kind: 'mute'"], ['screens/Social.tsx', "chat.newConv([sp.by], undefined, 'glow')"], ['screens/Social.tsx', "`/posts/${p.id}/not-interested`"],
    ['screens/GlowProfile.tsx', "call('PUT', '/me/profile-layout'"], ['components/ProfilePostMore.tsx', "call<any>('GET', `/draft-votes/${vid}`)"],
    ['chat/ChannelThread.tsx', "call('DELETE', `${base}/${c.id}`)"], ['chat/NextParts.tsx', "call<Season>('PUT', '/me/season'"], ['chat/QuoteCard.tsx', "`/quotes/${id}/answer`"],
    ['screens/PetCare.tsx', "`/pets/fun/${id}/visits`, { at"], ['screens/PetCare.tsx', "`/pets/fun/${id}/spend`, { kind"], ['screens/PetCare.tsx', "`/pets/fun/${id}/memory`, { words }"],
  ]) {
    const s = src(f), i = s.indexOf(path); assert.ok(i > 0, path);
    assert.match(s.slice(i, i + 420).split('.catch(')[1] ?? '', /^(\(?e(: any)?\)? =>|oops\))/, path);   // the refusal is used, not dropped
  }
  assert.doesNotMatch(src('chat/cat10kCards.tsx'), /\.then\(reload\)\.catch\(\(\) => \{\}\)/);
  assert.match(src('chat/ui.tsx'), /export function CBtn[\s\S]{0,700}busy\.current > now\) return/);   // Hush buttons: one tap, one action
});
