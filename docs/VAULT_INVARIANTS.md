# Hush vault store: what must always hold

Code: `mobile/src/lib/vaultStore.ts` (no React, no phone; everything outside is passed in). Tests: `mobile/test/vaultStore.test.ts`, the numbers below are in the test names.

**Entries.** An entry is a PIN hash, an optional decoy hash and two lists of chat ids. Each account has its own (`own`). Before accounts were kept apart the phone had one (`old`), shared by whoever was signed in.

## Who owns an entry
1. `own` belongs to its account. If it exists, even reset and empty, `old` means nothing to that account.
2. Nobody can tell whose `old` is. Its ids stay hidden for every account without an `own`. Its PIN is asked only of an account that was signed in on the phone when the app was updated AND has one of its chats. Every other account is never asked, so it can't test PINs on it.
3. A new PIN is accepted only when `own` and `old` are proven empty, or `own` was reset. Nothing else gets past an entry but its PIN or the phone's own unlock (reset).

## What may be written, and when
4. One queue for the whole phone: every read of an entry into memory and every write. A change is worked out from the state at its turn.
5. A change belongs to the account it was asked for. If that account isn't the current one when its turn comes, or at any point before it is saved, it fails and writes nothing.
6. Saved first, shown after. A save that fails changes nothing that is shown. What was reported as done is hidden again after any switch, restart or kill.
7. `old` keeps its ids for ever; only its hashes are replaced, both at once. Fast hashes are replaced without waiting for a PIN.
8. Lists change only while the vault is open: the real PIN changes the real list, the decoy only its own.

## Counting wrong PINs
9. The count belongs to the PIN, not to the account: all accounts share the one of `old`, and an `own` made from `old` keeps using it. Only a new PIN starts a new one, after it was saved.
10. A try is counted and stored before it is checked. A right PIN, real or decoy, leaves the count as it was. Only running time lowers it; the date is never read.
11. Real and decoy take the same path, and answer the same.

## Unknown storage
12. Only a missing entry on a phone that never had one means "no vault". A note in ordinary storage says that there was one (Android's secure storage answers "nothing", and deletes the entry, when its key is gone). The note is written after the entry (a note without one would close every chat) and, if missing, when the entry is next read. Note without entry = lost; anything that isn't an entry = damaged. Both, and a failed read: not ready, every chat closed, nothing written.
13. Out of lost or damaged only through the reset (phone unlock). A failed read can be tried again; no reset is offered for it.

## Opening
14. Open only after the right PIN of the entry the current account uses, if neither the app was left nor the account changed since the PIN was typed.
