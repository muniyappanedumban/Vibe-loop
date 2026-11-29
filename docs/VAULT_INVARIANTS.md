# Hush vault store: what must always hold

Code: `mobile/src/lib/vaultStore.ts` (no React, no phone; everything outside is passed in). Tests: `mobile/test/vaultStore.test.ts`, the numbers below are in the test names.

**Entries.** An entry is a PIN hash, an optional decoy hash and two lists of chat ids. Each account has its own (`own`). Before accounts were kept apart the phone had one (`old`), shared by whoever was signed in.

## Who owns an entry
1. `own` belongs to its account. If it exists, even reset and empty, `old` means nothing to that account. (If `old` can't be read at all, everything waits and can be tried again; if it is damaged, the account's own entry still works.)
2. Nobody can tell whose `old` is. Its ids stay hidden for every account without an `own`. Its PIN is asked only of an account that has once been seen to have one of its chats AND either was in the stored session when the updated app first read it (nobody is an answer too; who signs in before it was read, or while it can't be read, isn't in it), or has confirmed with the phone's unlock that the vault is its own. Both are noted and stay, whatever the chats look like later. The proof lasts for one visit and is not stored; the first right PIN, real or decoy, gives the account its own copy, and from then on no proof is needed (also offline). Every other account is never asked, so it can't test PINs; its vault page says that such a vault exists and offers the two ways (it is mine; start my own), each behind the phone's unlock. Until the stored session was read, nothing is read or written and chats stay closed. If it can't be read within ten seconds, accounts that sign in get their own entry, nobody counts as first, and `old` is left as it is; if it answers later, everything is read again. If that note is gone but an entry shows that this version has worked on it (whichever account's is read), nobody counts as first, and an account without an entry of its own is lost (12).
3. A new PIN is accepted only when `own` and `old` are proven empty, or `own` was reset. Nothing else gets past an entry but its PIN or the phone's own unlock (reset).

## What may be written, and when
4. One queue for the whole phone, and in a browser one for all its tabs (a browser that can't do that may read, but not change or check anything; what another tab stored is read again before each change and check): every read of an entry into memory and every write. A change is worked out from the state at its turn.
5. A change belongs to the account it was asked for. It also belongs to the visit. If the account or the visit changes before the save begins, it fails and writes nothing. Once the save has begun it ends, in the account it was asked for, and counts as done; nothing of it shows in another.
6. Saved first, shown after. A save that fails changes nothing that is shown. What was reported as done is hidden again after any switch, restart or kill.
7. `old` keeps its ids for ever; only its hashes are replaced, both at once. Fast hashes are replaced without waiting for a PIN.
8. Lists change only while the vault is open: the decoy adds to and removes from its own list only; the real PIN adds to the real list and may remove from both, so nothing the decoy hid is stuck.

## Counting wrong PINs
9. The count belongs to the PIN, not to the account: all accounts share the one of `old`, and an `own` made from `old` keeps using it. Only a new PIN starts a new one, after it was saved.
10. A try is counted and stored before it is checked. A right PIN, real or decoy, leaves the count as it was. Only running time lowers it; the date is never read.
11. Real and decoy take the same path, and answer the same.

## Unknown storage
12. Only a missing entry on a phone that never had one means "no vault". A note in ordinary storage says that there was one (Android's secure storage answers "nothing", and deletes the entry, when its key is gone). The note says before a first save that the entry is being made and after it that it was there, so a kill in between is neither lost nor a sign of anything. Note without entry = lost; anything that isn't an entry = damaged. A damaged note, also when its other copy is good (that one may be older; what it knows stays), or one that is gone although an entry shows it was there, makes every missing entry lost, for every account, for good. The same note tells a lost count from a new one; when it can't, a missing count is a short wait. Both, and a failed read: not ready, every chat closed, nothing written.
13. Out of lost or damaged only through the reset (phone unlock). A failed read can be tried again; no reset is offered for it.

## Visits
15. A visit to an account ends only when the account changes, or to read again what couldn't be read. Leaving the app, coming back, or a prompt on top of it lock the vault and end nothing else.

## Opening
14. Open only after the right PIN of the entry the current account uses, if neither the app was left nor the account changed since the PIN was typed.

**For the owner.** Until it has its own copy, an account with a vault from before this version can't open it offline after a start: its chat list must have loaded once; the hidden chats stay hidden, the page says why and offers to load them. After one start in which the stored session couldn't be read, or someone who signed in during it, the owner confirms once with the phone's unlock. If the list never loads again (or none of the hidden chats is in it any more), only the reset is left: it needs the phone's unlock, and shows the chats.

**Known limits.** If the note and every entry of an account are both gone, that can't be told from a phone that never had a vault. Secure storage that never answers stops every change until the app is restarted. Before an answer, chats stay closed.
