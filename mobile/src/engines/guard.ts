// Private number check (features.privateGuard, OFF; owner yes 26 Dec 2026): before words go out, the phone looks for a card, Aadhaar or PAN number or a one-time code (core.ts) and asks. Nothing is sent to LoopVib to check, and nothing is kept.
import { feature, t as $t } from '../lib/config';
import { showDialog } from '../lib/dialog';
import { findPrivate, hidePrivate, type PrivateKind } from './core';

const K = 'app.engines.guard.';
const NAME = (k: PrivateKind) => ({ card: $t(K + 'card', 'a payment card number'), aadhaar: $t(K + 'aadhaar', 'an Aadhaar number'), pan: $t(K + 'pan', 'a PAN number'), code: $t(K + 'code', 'a one-time code or PIN') })[k];
/** The words to send, or null when the person goes back to them. `open`: more people than one chat can read them; `post`: they are shown once more before they go. */
export async function guardWords(words: string, { open = false, post = false } = {}): Promise<string | null> {
  if (!feature('privateGuard')) return words; const kinds = [...new Set(findPrivate(words).map(f => f.kind))]; if (!kinds.length) return words;
  const list = kinds.map(NAME).join(', '); const why = [open ? $t(K + 'open', 'Many people can read this.') : '', kinds.includes('code') ? $t(K + 'never', 'Never give a code to anyone, even if they say they are from a bank.') : '', $t(K + 'here', 'Your phone checked this. LoopVib has not seen it.')].filter(Boolean).join(' ');
  const said = await showDialog<'hide' | 'send' | null>({ title: $t(K + 'title', 'This looks like {what}').replace('{what}', list), message: why, cancelValue: null,
    buttons: [{ text: post ? $t(K + 'hide_only', 'Hide it') : $t(K + 'hide', 'Hide it and send'), kind: 'primary', value: 'hide' }, { text: post ? $t(K + 'post', 'Post as it is') : $t(K + 'send', 'Send as it is'), kind: 'secondary', value: 'send' }, { text: $t(K + 'back', 'Go back'), kind: 'secondary', value: null }] });
  return said === 'hide' ? hidePrivate(words) : said === 'send' ? words : null;
}
