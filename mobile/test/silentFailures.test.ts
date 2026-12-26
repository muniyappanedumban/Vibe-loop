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

// vibeloop4, 26 Dec: a tap that failed and said nothing.
test('comments under a channel post, notification look, rules, looks, saved lessons, series, party break, RAJI and leads say when they fail; "Thank you" only when it arrived', () => {
  for (const [f, path] of [
    ['chat/ChannelThread.tsx', "call('POST', base, { text: s"], ['components/NotifyLook.tsx', "call<Look>('PATCH', '/me/notify-look'"], ['components/RulesButton.tsx', "`/me/module-rules/${encodeURIComponent(key)}`, { off }"],
    ['learn/LearnRoute.tsx', "`/learn-route/saved/${encodeURIComponent(l.id)}`"], ['learn/LearnRoute.tsx', "call('PUT', '/learn-route/plan', { stops: inPlan"], ['screens/DropSeries.tsx', "call('DELETE', `/me/drop-series/${sid}`)"],
    ['screens/PartyParts.tsx', "`/conv/${convId}/party/break`"], ['screens/RajiAsk.tsx', "call<{ mine: boolean }>('PUT', '/raji/me'"], ['screens/RjiLeads.tsx', "call<Mine>('PUT', '/rji/leads'"],
  ]) {
    const s = src(f), i = s.indexOf(path); assert.ok(i > 0, path);
    assert.match(s.slice(i, i + 420).split('.catch(')[1] ?? '', /^\(?(e: any|e|)\)? => (flash|setErr)\((e\?\.message (\|\||\?\?) )?\$t\(/, path);
  }
  assert.match(src('components/FeedbackPrompt.tsx'), /\.then\(\(\) => \(s \? setDone\(true\) : setDue\(false\)\), \(e: any\) => \(s \? flash\(/);
});
